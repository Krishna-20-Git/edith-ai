"""Bounded, deterministic retrieval for manually supplied text.

The hash-vector representation is lexical feature hashing, NOT semantic embeddings.
Nothing in this module makes a network request or asserts factual entailment.
"""
from __future__ import annotations
import hashlib, math, re, unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Literal, Mapping
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

Method = Literal["lexical","hash","hybrid"]
STOP = frozenset("a an and are as at be been but by can could did do does for from had has have how i in is it its may of on or our should that the their them there these they this to too us was were what when where which who will with would you your example fictional".split())
WORD=re.compile(r"[^\W_]+",re.UNICODE)
DIM=384
MAX_SOURCES=100
MAX_CHARS=4000
CHUNK_WORDS=110
OVERLAP=20
VERSION="hash-bm25-rrf-v1"

def normalize_excerpt(text: str)->str:
    # Preserve the stored exact excerpt; only line endings and outer whitespace change.
    return text.replace("\r\n","\n").replace("\r","\n").strip()

def normalize_url(value: str)->str:
    if not value: return ""
    parsed=urlsplit(value)
    if parsed.scheme.lower() not in ("http","https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a public HTTP(S) source URL without credentials")
    # Reject invalid port syntax; keep substantive parameters, order and fragments.
    _=parsed.port
    # Preserve path/query/fragment byte-for-byte: normalization must not break signed or anchored URLs.
    return urlunsplit((parsed.scheme.lower(),parsed.netloc.lower(),parsed.path,parsed.query,parsed.fragment))

def tokenize(text: str)->list[str]:
    words=WORD.findall(unicodedata.normalize("NFKC",text).casefold())
    return [w for w in words if w not in STOP and len(w)>1]

def hash_text(text:str)->str: return hashlib.sha256(text.encode()).hexdigest()

@dataclass(frozen=True)
class Chunk:
    id:str
    source_id:str
    source_title:str
    source_url:str
    recorded_at:str
    source_hash:str
    start:int
    end:int
    quote:str
    terms:tuple[str,...]

def chunks_for_source(source: Mapping)->list[Chunk]:
    text=str(source.get("excerpt",""))
    if len(text)>MAX_CHARS: text=text[:MAX_CHARS] # defensive for direct database data
    spans=list(re.finditer(r"\S+",text))
    source_hash=hash_text(text)
    result=[]
    for i in range(0,len(spans),CHUNK_WORDS-OVERLAP):
        window=spans[i:i+CHUNK_WORDS]
        if not window: continue
        start=window[0].start();end=window[-1].end()
        quote=text[start:end]
        cid="c_"+hash_text(f"{VERSION}:{source['id']}:{source_hash}:{start}:{end}")
        result.append(Chunk(cid,str(source["id"]),str(source.get("title","Untitled source")),
             str(source.get("url","")),str(source.get("retrieved_at","")),source_hash,start,end,quote,tuple(tokenize(quote))))
        if i+CHUNK_WORDS>=len(spans): break
    return result

def feature_vector(tokens:Iterable[str])->dict[int,float]:
    features=Counter()
    for word in tokens:
        # Word features plus character trigrams help surface related spellings, not meaning.
        features["w:"+word]+=2
        padded="^"+word+"$"
        for i in range(len(padded)-2): features["t:"+padded[i:i+3]]+=1
    vector:dict[int,float]={}
    for feature,count in features.items():
        raw=hashlib.blake2b(feature.encode(),digest_size=8).digest()
        idx=int.from_bytes(raw[:4],"little")%DIM
        sign=1 if raw[4]&1 else -1
        vector[idx]=vector.get(idx,0)+sign*math.log1p(count)
    norm=math.sqrt(sum(v*v for v in vector.values()))
    return {k:v/norm for k,v in vector.items()} if norm else {}

def dot(a:Mapping[int,float],b:Mapping[int,float])->float:
    return sum(v*b.get(i,0) for i,v in a.items())

def retrieve(sources:Iterable[Mapping],query:str,k:int=5,method:Method="hybrid")->dict:
    if not 1<=k<=10 or method not in ("lexical","hash","hybrid") or not 1<=len(query.strip())<=240:
        raise ValueError("Invalid retrieval parameters")
    # All rows provided by owner-scoped repository; the function has no DB access.
    notes=list(sources)[:MAX_SOURCES]
    chunks=[c for s in notes for c in chunks_for_source(s)]
    q=tokenize(query); unique=set(q)
    lengths=[len(c.terms) for c in chunks]; avg=sum(lengths)/max(1,len(lengths)) or 1
    frequencies=[Counter(c.terms) for c in chunks]; n=len(chunks)
    df={t:sum(t in f for f in frequencies) for t in unique}
    qvector=feature_vector(q)
    lexical={}; hashed={}; overlaps={}
    minimum=2 if len(unique)>=3 else 1
    for c,f,length in zip(chunks,frequencies,lengths):
        overlap=unique.intersection(f)
        # Lexical gate: hash collisions alone cannot produce citations.
        if len(overlap)<minimum:continue
        overlaps[c.id]=sorted(overlap)
        lexical[c.id]=sum(math.log(1+(n-df[t]+.5)/(df[t]+.5))*(f[t]*2.2)/(f[t]+1.2*(.25+.75*length/avg)) for t in overlap)
        hashed[c.id]=dot(qvector,feature_vector(c.terms))
    lex_order=sorted(lexical,key=lambda i:(-lexical[i],i))
    hash_order=sorted(hashed,key=lambda i:(-hashed[i],i))
    lex_rank={cid:i+1 for i,cid in enumerate(lex_order)}
    hash_rank={cid:i+1 for i,cid in enumerate(hash_order)}
    fused={i:1/(60+lex_rank[i])+1/(60+hash_rank[i]) for i in lex_order}
    order=lex_order if method=="lexical" else hash_order if method=="hash" else sorted(fused,key=lambda i:(-fused[i],-lexical[i],i))
    mapping={c.id:c for c in chunks}; per_source=Counter(); results=[]
    for cid in order:
        c=mapping[cid]
        if per_source[c.source_id]>=2:continue
        per_source[c.source_id]+=1
        results.append({"citation_id":c.id,"source_id":c.source_id,"source_title":c.source_title,
            "source_url":c.source_url,"recorded_at":c.recorded_at,"source_sha256":c.source_hash,
            "start_offset":c.start,"end_offset":c.end,"quote":c.quote,"matched_terms":overlaps[cid],
            "lexical_score":round(lexical[cid],6),"hash_cosine":round(hashed[cid],6),
            "rrf_score":round(fused[cid],8),"rank":len(results)+1,"verification":"user_provided_unverified"})
        if len(results)>=k:break
    return {"query":query,"method":method,"retrieval_version":VERSION,"candidate_count":len(order),
            "source_count":len(notes),"chunk_count":len(chunks),"results":results,
            "status":"candidates_found" if results else "no_candidate",
            "note":"Candidate excerpts only; ranking is not factual verification or a probability of relevance."}
