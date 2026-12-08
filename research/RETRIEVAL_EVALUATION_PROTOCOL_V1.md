# AUREN Retrieval Evaluation Protocol v1

## Why this exists
A search system cannot claim completeness from result count or successful API calls. PRISMA-S requires transparent, reproducible reporting of search sources, exact strategies, and dates. PRESS recommends peer review of question translation, Boolean/proximity logic, subject headings, text words, syntax, and limits. AUREN's query-role ledger supplies the operational history; this protocol adds measurable retrieval evaluation.

## Required benchmark case format
One JSON object per line:
```json
{"query_id":"q-001","gold_relevant":["doi:10.x/a","doi:10.x/b"],"retrieved":["doi:10.x/b","doi:10.x/c"],"gold_contradictions":["doi:10.x/b"],"retrieved_contradictions":["doi:10.x/b"]}
```
Gold labels must be human judged, versioned, and accompanied by scope, inclusion/exclusion criteria, search cutoff date, and reviewer notes. Keep unjudged items distinct from irrelevant items.

## Metrics
- Precision@k, Recall@k, F1@k
- MRR and nDCG@k for ranking quality
- Contradiction Recall for known counter-evidence
- Separately assess source independence, citation coverage/entailment, and factual correctness; the current script does not calculate these.
- Report per-query scores and macro averages; never report a single aggregate without sample size and benchmark version.

## Search protocol quality gate
Before execution, peer-review each search plan against PRESS:
1. Translate question into concepts and scope.
2. Review Boolean logic and proximity operators where supported.
3. Include controlled vocabulary where the database provides it.
4. Include synonyms, variants, and text-word terms.
5. Check spelling, syntax, fields, and query translation.
6. Justify every date, language, type, and other filter.

For reproducibility, store exact query text, provider/platform, UTC execution timestamp, result count, provider response status, and a stable benchmark version. PRISMA-S has 16 reporting items; AUREN should retain the full search strategy and date for each provider rather than only a natural-language topic.

## Run
```bash
python tools/auren_eval.py --input benchmark.jsonl --k 10 --output evaluation.json
python -m unittest discover -s tests -v
```

## Interpretation boundary
- Metrics are valid only for the supplied human-judged gold set.
- A result not judged is not a negative result.
- Search recall is not the same as factual accuracy.
- High retrieval recall does not prove source independence or citation entailment.
- Do not promote claims automatically from benchmark scores.
