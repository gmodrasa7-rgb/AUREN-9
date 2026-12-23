# Korean FTS5 Benchmark Baseline v0.1

Status: RESEARCH_ONLY / NOT_CANONICAL / NOT_PRODUCTION_CHANGE

## Purpose

Characterize the current SQLite FTS5 `unicode61` behavior against the
built-in `trigram` tokenizer on representative Korean text before changing
the production index or query pipeline.

## Scope

- Uses only Python standard library `sqlite3` and SQLite FTS5.
- Adds a behavioral test; does not modify `database/schema.sql`,
  production search code, stored data, or the existing FTS index.
- The test corpus is a tiny diagnostic fixture, not a representative
  relevance benchmark and not evidence of improved search quality.

## Reproducible observations

On the local SQLite runtime used to prepare this baseline, the text

`인공지능 지능체의 자발적 공존 연구`

produced:

| Query | unicode61 | trigram | Interpretation |
|---|---:|---:|---|
| 인공지능 | 1 | 1 | Both retrieve the complete term |
| 지능체 | 0 | 1 | Trigram retrieves a substring within a token |
| 자발적 | 1 | 1 | Both retrieve this complete term |
| 공존 | 1 | 0 | Two-character query is not supported by trigram |
| 지능 | 0 | 0 | Two-character substring is not retrieved |

These are tokenizer behavior observations for one fixture, not general
precision/recall measurements.

## Interpretation

- `unicode61` supports token-oriented matching but does not provide Korean
  morphological analysis. Inflections, particles, compounds, and partial
  terms can therefore require separate evaluation.
- `trigram` supports substring retrieval for queries of sufficient length,
  but short Korean queries (especially two-character terms) are a known gap.
- Neither tokenizer should be declared globally superior from this test.
- A production hybrid may eventually combine exact/token retrieval with
  substring retrieval, but query routing, ranking, deduplication, and
  precision/recall must be benchmarked first.

## Next evaluation required

Build a manually judged corpus with at least:
- exact terms and phrase queries;
- particle/inflection variants;
- compound-word and substring queries;
- two-character and three-character queries;
- spelling/spacing variants;
- relevant and hard-negative documents.

For every query, record relevant document IDs before running either method.
Measure Precision@10, Recall@10, and zero-result rate. Keep the query set and
relevance judgments versioned so results are reproducible.

## Decision

KEEP the existing production `unicode61` index.
KEEP the new tokenizer behavior tests as a diagnostic baseline.
HOLD any production tokenizer migration or hybrid search until a judged
Korean corpus demonstrates a measurable improvement without unacceptable
false positives.
