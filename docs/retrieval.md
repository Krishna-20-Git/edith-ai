# v0.3 — Evidence retrieval

## Implemented
- Manual pasted excerpts only (up to 4,000 characters per evidence note). Normalize outer whitespace and line endings; optional HTTP(S) URL is stored, never fetched. Credential-bearing URLs are rejected. Source note date is recorded-at, not publication date.
- Split source into 110 whitespace-delimited token spans with 20-token overlap. Exact quotes are offsets into stored text (Unicode character offsets, end-exclusive). Citation ID hashes source ID, exact current excerpt hash, offsets and algorithm version; changing text/version creates new IDs.
- BM25 lexical score, signed 384-dimensional hashed word/character-trigram vectors, cosine similarity, and reciprocal rank fusion (k=60). Hash-vector retrieval is not semantic embeddings or an LLM. All ranking modes use the same lexical overlap eligibility gate (2 distinct query tokens for queries with >=3 non-stopword terms; one otherwise). Up to two chunks per source.
- Owner API: POST /api/v1/projects/{p}/retrieve with {"query":"company-specific preparation","method":"hybrid","k":5}. Reject missing auth, foreign project, invalid fields/limits before retrieval. Search latest 100 owner-scoped notes, not across projects. No embeddings service, external web access, AI calls, quota or added database migration.
- Results include quote, location, source title/URL, content hash, matched terms and ranking scores. Every result labeled user-provided/unverified. Empty result is "no_candidate", not a conclusion about the claim. Do not equate high score with factual confidence. In-memory chunks recomputed per request; no persistent vector index yet.
- Frontend Evidence tab supports search and mode comparison, exact citation detail, and precomputed offline fictional examples (no second retrieval implementation).

## Evaluation
Run from repo root: `python eval/evaluate_retrieval.py`. Corpus: 12 fictional source notes/12 chunks, 20 answerable and 10 unanswerable queries. Questions authored with corpus access; easy smoke fixture, not an independent dataset.

Recall@5 = relevant source IDs in first five returned chunks / labeled relevant source IDs, averaged over 20 answerable questions only. MRR@10 computed over the same 20. No-candidate count on 10 unanswerable questions separately. Ranking modes share gate and compute both scores, so timings are only local script observations, not isolated ranking performance benchmarks.

Observed 20 Dec 2026: all methods 1.0 Recall@5, 1.0 MRR@10 on answerable synthetic queries; 7/10 no candidate on unanswerables. Three unanswerable queries still returned related candidate excerpts. This is not proof of semantic retrieval or factual entailment; the forthcoming critic must mark unsupported claims. No evidence hybrid beats lexical on this tiny fixture. Next eval: larger held-out corpus, multi-chunk docs, ambiguous/overlapping queries, human claim audit.

## Known limits
Hash vectors may collide; lexical gate controls hash-only hits but prevents semantic paraphrase retrieval. Evidence is untrusted user-provided material; no automated factual verification. Do not paste confidential/PII or copyrighted full documents. No URL/PDF fetch. When cloud providers are enabled, require explicit confirmation of public/redacted inputs and enforce free quotas. No provider key now.

## Reproducible demo
Fixture data generated with the same Python retrieval engine for three known queries; no API call is made in demo mode.
