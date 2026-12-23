# AUREN event-driven research worker v1

## Implemented in this branch

- GitHub event wake-ups for issue changes, pull-request changes, push events, explicit `!auren research ...` issue comments, failed CI runs, manual dispatch, and a six-hour recovery sweep.
- Deterministic event IDs and duplicate suppression.
- A durable JSON event ledger stored on the dedicated `auren-event-ledger` branch, separate from source code.
- A cumulative SQLite research database on the same dedicated state branch. Source candidates and ingestion-run history survive ephemeral runner shutdowns; provider IDs are deduplicated by the database. The workflow initializes the database before processing, checks SQLite integrity/foreign keys, and commits both the ledger and database together.
- Bounded worker execution (at most three due tasks per wake-up), three attempts, exponential retry delay, terminal failure records, and artifact receipts.
- Event text is treated as untrusted input. URLs, markup, control characters, and command punctuation are stripped; event content is used only as a public metadata search query. No event-supplied code or shell command is executed.
- Research actions currently call the existing bounded community-discovery CLI across arXiv, GitHub issues, GitHub repositories, Hacker News, and Stack Overflow.
- Each event is also mapped idempotently into the existing SQLite `execution_tasks` ledger via `auren_tasks.py`. The JSON event ledger is limited to trigger deduplication/retry state; the SQLite execution ledger is the canonical research-task lifecycle and evidence record.
- The workflow exports `auren_tasks.py next` as an execution-queue artifact. A completed metadata-discovery run does **not** advance a task to INVESTIGATED: prior-work recovery, context provenance, primary-source review, competing hypotheses, falsification, implementation, testing, and IVS-0R verification remain separate evidence-gated stages.
- Scheduled wake-ups share one daily idempotency key for the same query, preventing six-hour sweeps from creating duplicate canonical tasks.

## Wake-up and persistence model

The GitHub Actions runner is ephemeral. It checks out trusted default-branch code and the dedicated state branch, ingests one event, processes due work, and pushes the updated ledger to the state branch. A concurrency group serializes ledger writers. The periodic schedule is a recovery sweep, not the primary trigger.

The workflow must exist on the repository's default branch before repository events can wake it. This feature branch's PR CI can test the Python worker, but cannot make the event workflow operational before merge.

## Failure semantics

- Duplicate event: ignored.
- Transient worker failure: RETRY with exponential delay (60s, 120s); the third failed attempt becomes FAILED.
- Permanent or malformed state: fail closed; do not overwrite an invalid ledger.
- No eligible event: no-op.
- A six-hour schedule or any later event rechecks due retries.

## Current capability boundary

This is an event-driven autonomous *research-discovery worker*, not a continuously conscious process and not AGI. It does not yet call an LLM to synthesize hypotheses, autonomously edit its own code, or promote a new generation. It creates durable, event-triggered research work and gathers public metadata. The next measured extension is to turn discoveries into evidence-linked hypotheses and experiments, then compare parent and child research policies on sealed task families using the attested editor evaluator.

## Security boundary

Pull-request metadata events use `pull_request_target`, so GitHub loads the workflow definition from the trusted base branch. The worker checks out only the trusted default branch, never pull-request head code, and does not execute code from issue/PR text. The event loop handles both `pull_request` and `pull_request_target` payload names for compatibility, but the privileged workflow subscribes only to `pull_request_target`. The write-capable token is used only to persist the dedicated state branch. No secret is passed to discovery providers. The worker's query sanitization is defense in depth, not a substitute for source review. Any future step that checks out or executes contributor code must run in a separate unprivileged job with no write token or secrets.
