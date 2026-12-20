"""Run from repository root; no external APIs. Emits explicit denominators."""
import json, pathlib, sys, time
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"apps/api"))
from edith.retrieval import retrieve
fixture=json.loads((root/"eval/retrieval_cases.json").read_text())
sources,questions=fixture["sources"],fixture["questions"]
answerable=[q for q in questions if q["relevant"]]
unanswerable=[q for q in questions if not q["relevant"]]
out={"corpus_sources":len(sources),"corpus_chunks":retrieve(sources,"test")["chunk_count"],"answerable_questions":len(answerable),"unanswerable_questions":len(unanswerable),"methods":{}}
for method in ["lexical","hash","hybrid"]:
    t=time.perf_counter();recall=0;mrr=0;abstained=0;false_candidates=[]
    for q in questions:
        r=retrieve(sources,q["query"],10,method);ids=[x["source_id"] for x in r["results"]]
        if q["relevant"]:
            relevant=set(q["relevant"]);recall+=len(relevant.intersection(ids[:5]))/len(relevant)
            mrr+=next((1/(i+1) for i,s in enumerate(ids) if s in relevant),0)
        elif not ids: abstained+=1
        else: false_candidates.append(q["query"])
    out["methods"][method]={"recall_at_5_answerable":round(recall/len(answerable),4),"mrr_at_10_answerable":round(mrr/len(answerable),4),"unanswerable_no_candidate":abstained,"unanswerable_candidates":false_candidates,"elapsed_ms":round((time.perf_counter()-t)*1000,2)}
print(json.dumps(out,indent=2))
