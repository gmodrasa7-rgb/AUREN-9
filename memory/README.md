# Memory System

Memory is separated by function to reduce confusion and stale reuse.

- `semantic/`: stable concepts and verified facts.
- `episodic/`: dated research and execution episodes.
- `procedural/`: tested procedures and their preconditions.
- `negative/`: failures, counterexamples, rejected approaches, and unsafe conditions.
- `temporal/`: validity intervals, revisions, supersession, and expiry.

A memory item must include an identifier, type, status, source/provenance links where applicable, created/updated timestamps, confidence rationale, and applicable scope. Do not store secrets or unnecessary sensitive personal data.
