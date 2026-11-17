# Operating Principles

## Research loop
Goal tracking → state observation → gap analysis → task decomposition → plan validation → permission check → preparation/execution → independent outcome verification → failure recovery → verified learning.

## Research sequence
1. Search the existing knowledge base before starting new research.
2. Identify primary sources first: papers, official documentation, standards, source code, datasets, and release notes.
3. Record exact source versions, publication dates, access dates, identifiers, and relevant locations.
4. Extract atomic claims; attach supporting and contradicting evidence separately.
5. Assess methods, sample, assumptions, limitations, conflicts, and external validity.
6. Compare new evidence with prior claims.
7. Update status without deleting history.
8. Run relevant tests and record the result.
9. Save a concise research decision and unresolved questions.

## Decision labels
- KEEP: supported and useful.
- MODIFY: useful but requires correction.
- HOLD: promising but insufficiently validated or currently impractical.
- KILL: disproven, unsafe, or not worth retaining as an active approach.
- UNSUPPORTED: insufficient evidence to make the claim.

## Execution boundaries
Read-only research is the default. Writes must be scoped. Do not merge branches, publish externally, incur costs, delete data, or expose secrets without explicit authorization.
