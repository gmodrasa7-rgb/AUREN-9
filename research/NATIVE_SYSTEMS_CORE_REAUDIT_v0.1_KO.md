# Native Systems Core — Independent Re-audit v0.1 (KO)

- Date: 2026-12-31
- Target: PR #155, branch `research/native-systems-core-architecture-v0.1-20261231`
- Audited HEAD before this record: `3cd6879bef841443c0803095d5e72e228d2f7d9a`
- Scope: architecture correctness, Windows IPC/UIA security, SQLite ownership, retry/recovery semantics, alternatives, repository state.
- Result: **CONDITIONAL PASS for research direction; NOT APPROVED as an implementation specification.**

## 1. Confirmed repository facts

- PR #155 is open, draft, unmerged.
- HEAD was 2 commits ahead of main and 0 behind at audit time.
- Changed files: `AGENTS.md` and this architecture proposal.
- Both original files were fetched again from the branch; their content and blob identifiers matched the recorded branch state.
- GitHub Actions reported one `AUREN-9 tests` run as completed/success. The separate commit-status endpoint returned an empty list; do not reinterpret that as additional checks passing.
- No PR reviews or discussion comments were returned.
- The native implementation, Windows build, Python/Rust benchmark and OS integration remain NOT_STARTED / NOT_RUN.

## 2. Re-audit findings

### F-01 — Named Pipe locality and default ACL (HIGH)

The proposal says to use Windows Named Pipes with restrictive ACLs, but does not specify the security descriptor or enforce local-only access. Named Pipes can be accessed remotely. Microsoft's documentation says a NULL/default security descriptor grants read access to Everyone and the anonymous account in addition to full-control principals.

Required before implementation:
- Create the pipe with an explicit security descriptor/DACL; never rely on the default descriptor.
- Restrict access to the intended interactive user or dedicated service SID and required access masks.
- Explicitly deny network access (including the NETWORK SID) or choose a local-only IPC mechanism if remote access cannot be robustly excluded.
- Validate the connected client's identity; use impersonation only with a documented, least-privilege token-handling design.
- Test unauthorized local users, anonymous access, remote/network access, pipe squatting/name collision, and reconnect behavior.

Sources:
- https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipes
- https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights
- https://learn.microsoft.com/en-us/windows/win32/ipc/impersonating-a-named-pipe-client

### F-02 — UI Automation / COM apartment model (HIGH)

The proposal allocates UI Automation to Rust/windows-rs but omits COM apartment and UIA threading constraints. Microsoft advises that a UIA client interacting with desktop elements should make calls from a separate thread in relevant scenarios; UIA event-handler threads should use MTA. COM apartment affinity and cross-apartment marshaling can affect object lifetime.

Required before implementation:
- Isolate UIA on a dedicated thread with an explicit COM initialization/apartment policy.
- Use MTA for UIA event-handler threads as documented; do not assume a generic worker pool is correct.
- Avoid UIA calls on the agent's own UI thread where that can deadlock or stall.
- Treat automation elements as apartment/lifetime-bound; handle stale element and marshaling failures.
- Add tests for event subscription/unsubscription, shutdown, 32/64-bit cross-process elements, and hung target applications.

Sources:
- https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-threading
- https://learn.microsoft.com/en-us/windows/win32/com/choosing-the-threading-model

### F-03 — Idempotency and crash window (HIGH)

A `request_id` field described as an idempotency key is not itself an idempotency implementation. A process can crash after an external side effect but before persisting the result; a retry can repeat that side effect.

Required protocol:
- Persist a unique request record before dispatch; enforce uniqueness on the idempotency key.
- Record a canonical request digest covering actor, capability, operation, target and arguments.
- Model durable states such as RECEIVED, AUTHORIZED, EXECUTING, COMMITTED, REJECTED, FAILED and INDETERMINATE.
- On duplicate request IDs, reject digest mismatch; return the stored result for committed requests.
- After crash/timeout in the execution window, reconcile the external system before retrying. If reconciliation cannot prove the outcome, preserve INDETERMINATE and require review; never silently retry a non-idempotent action.
- Test crashes before dispatch, during action, after action/before commit, and after commit/before response.

### F-04 — Approval token semantics (HIGH)

The fields `approval_state/token` are underspecified. A model-supplied boolean or string must never count as user approval.

Required protocol:
- Bind approval to a canonical request digest, actor, capability, target, exact arguments, expiry and one-time nonce.
- Approval must originate from a trusted user interaction outside model-generated content.
- Enforce expiry, one-time consumption, revocation and replay rejection in the native authority.
- Any change to target or arguments invalidates approval.
- Log the approval evidence reference without logging secrets.

### F-05 — SQLite single-writer wording (MEDIUM)

The architecture's single-authoritative-writer rule is sound as an AUREN governance choice, but must not be confused with SQLite's exact concurrency model. SQLite serializes writes; WAL allows readers and a writer to proceed concurrently, but there is still only one writer at a time.

Clarification:
- Define one authoritative application-level write service per database, not a claim that SQLite cannot have multiple connections.
- Specify transaction boundaries, busy timeout/retry policy, WAL checkpoint policy, backup/restore procedure, schema migration and crash recovery.
- Keep Python and Rust from independently owning mutations unless a reviewed protocol explicitly delegates writes through the authority.
- Measure lock wait and checkpoint behavior before changing the existing database.

Sources:
- https://www.sqlite.org/wal.html
- https://sqlite.org/isolation.html

### F-06 — Python free-threading alternative omitted (MEDIUM)

The proposal compares Python with native languages but does not mention CPython's free-threaded build. CPython supports builds with the GIL disabled starting in 3.13; extension compatibility is a material constraint and some extensions may re-enable the GIL.

Required benchmark challenger:
- Include the existing Python runtime and, where dependency compatibility permits, a free-threaded CPython build.
- Compare the same CPU-bound workload, concurrency, correctness tests and dependency set.
- Do not assume free-threading helps I/O-bound or extension-heavy workloads.
- Rust remains a candidate for deterministic native control and capability enforcement, not a presumed performance win.

Sources:
- https://docs.python.org/3/howto/free-threading-python.html
- https://docs.python.org/3/howto/free-threading-extensions.html

### F-07 — Append-only evidence is not yet tamper-evident (MEDIUM)

The proposal calls for append-only evidence/events and checkpoint hashes but does not define enforcement. A process with unrestricted database write access can alter prior rows and recompute local hashes.

Required before claiming tamper evidence:
- Enforce append-only operations at the authoritative service/API boundary and test update/delete denial.
- Chain records with sequence number, previous-record digest, canonical serialization and algorithm/version identifiers.
- Periodically anchor a checkpoint digest outside the mutable database (for example, a separately controlled repository receipt or signed export).
- State the threat model: hash chaining alone detects accidental corruption only if the attacker cannot rewrite both data and all trusted anchors.

### F-08 — Native Rust is not a complete security guarantee (MEDIUM)

The document correctly notes unsafe/FFI risk. Keep the qualification explicit: Rust's safe subset prevents important classes of memory errors, but unsafe blocks, foreign code, logic errors, dependency vulnerabilities and privilege mistakes remain in scope.

Source:
- https://doc.rust-lang.org/book/ch20-01-unsafe-rust.html

## 3. Architecture decision after re-audit

Retain the original strategic direction:
- Python remains the research, provider/model integration and high-level orchestration layer.
- Rust remains the preferred candidate for a bounded, least-privilege native control plane.
- Do not rewrite the existing system or introduce a second database/ledger.
- Keep Zig as a challenger for selected native workloads; it has C ABI interoperability, but language choice must follow workload and maintenance evidence.
- Keep CUDA, assembly, kernel drivers and LLVM/JIT out of scope absent a measured use case.

Change the implementation gate:
- PR #155 is **CONDITIONAL PASS as a research proposal only**.
- The first Rust proof-of-concept must be non-privileged and must not perform real desktop/file/process side effects.
- F-01 through F-04 are blockers for any authority-bearing IPC or external-action prototype.
- F-05 through F-08 must be addressed before state ownership or a production security claim.
- Phase 0 baseline must include the current Python build and a compatible free-threaded challenger where feasible.

## 4. Acceptance and falsification tests

Do not report PASS until evidence includes:
1. IPC ACL tests: authorized client succeeds; unauthorized local, anonymous and remote clients fail.
2. Approval tests: altered arguments, expired token, replay and wrong actor all reject.
3. Idempotency fault injection: no duplicate external side effect across every crash window; unresolved outcomes remain INDETERMINATE.
4. UIA tests: dedicated COM apartment, event lifecycle, stale element and target hang cases.
5. SQLite tests: lock contention, WAL checkpoint, forced termination, backup/restore and digest/read-back.
6. Evidence tests: mutation attempts rejected; external checkpoint mismatch detected.
7. Equivalence tests: Python baseline vs Rust implementation on identical fixtures.
8. Benchmark report: environment, workload, sample count, warm/cold state, p50/p95/p99, memory and failure rates; include free-threaded Python if dependencies permit.

## 5. Status ledger

| Item | Status |
|---|---|
| Research direction (Python + bounded Rust) | CONDITIONAL_PASS |
| Original architecture document | READ_BACK_CONFIRMED |
| PR CI run observed | PASS (one run) |
| Separate commit status checks | EMPTY |
| IPC security implementation | NOT_STARTED |
| Approval/idempotency implementation | NOT_STARTED |
| UIA threading prototype | NOT_STARTED |
| SQLite migration | NOT_STARTED |
| Tamper-evident ledger | NOT_STARTED |
| Python/Rust/free-threaded benchmark | NOT_RUN |
| Production performance/security improvement | NOT_ESTABLISHED |

This record is an audit addendum. It does not claim that the original PR has been merged or that implementation has begun.
