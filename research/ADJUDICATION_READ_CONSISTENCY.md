# Adjudication read consistency

## Finding
The adjudicator previously read the claim, evidence rows, source states, and candidate-promotion state in separate SELECT statements without an explicit read transaction. A concurrent ingestion or review write could therefore occur between those reads. The proposal could combine evidence from one database state with eligibility metadata from another.

This is a read-skew / inconsistent-snapshot risk, not a demonstrated production incident.

## External prior art
- Qiu and Chen, *Read Boundaries in Agent Memory: Consistency, Completeness, and Repair*, arXiv:2611.19264v1 (2026-11-14): reports that multi-read recall can pair an assertion with source content from another revision when writes occur between reads; evaluates read/write locking and optimistic epoch validation. https://arxiv.org/abs/2611.19264
- Harvard CS249R long-term-memory chapter, section 6.9.2: describes the race between publishing a source revision and asynchronous index invalidation, and the need for a shared coordination boundary. https://harvard-edge.github.io/cs249r_book_dev/vol3/06_long_term_memory/06_long_term_memory.html
- agent-primitives/sessions describes append-only event history, compare-and-swap append, fencing tokens, and idempotent effect replay. This is a stronger runtime design than the present local SQLite KB and is treated as a comparator, not as a dependency. https://github.com/agent-primitives/sessions/blob/main/docs/concepts.md

## Change
The adjudicate operation now starts BEGIN IMMEDIATE before its first read and writes the resulting proposal and audit event in the same SQLite transaction. This gives the claim, evidence, sources, candidate reviews, and promotion mappings one coherent database snapshot and prevents concurrent SQLite writers from changing those records between validation and proposal persistence.

The transaction is intentionally short and local. It does not make external source content immutable and does not replace content hashes, source review, or independent evidence evaluation.

## Trade-offs and limitations
- BEGIN IMMEDIATE reserves the SQLite write slot earlier than a deferred transaction. Concurrent writers may wait or fail under lock contention; this is acceptable for a small local knowledge base but must be measured before multi-process/high-throughput deployment.
- This does not protect against edits to remote source pages after the last ingestion. The next ingestion must still detect revision changes and invalidate prior review.
- This does not establish that a source or claim is true.
- No production database race was observed; the issue was identified by code-path inspection and matched to published consistency research.

## Regression test
 tests/test_adjudication.py::test_adjudication_reads_and_writes_with_one_immediate_transaction checks that the operation uses one database connection, begins an immediate transaction before its first SELECT, and persists both the adjudication proposal and audit event through that same connection.

## Status
Implemented on the draft candidate-review branch. Await exact-head CI. No merge or deployment.
