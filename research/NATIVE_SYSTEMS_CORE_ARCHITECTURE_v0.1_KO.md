# AUREN Native Systems Core Architecture v0.1 (KO)

- Date: 2026-12-31
- Status: RESEARCH / PROPOSAL; no production code migration performed
- Target: AUREN-9 on Windows 11, SQLite, Python integrations, local inference, approval-gated OS control
- Required sequence: 조사 → 검증 → 정제 → 누적 → 연산

## 1. Decision

Adopt a **small Rust native control plane**, retain Python as the high-level research/orchestration/model-integration layer. Do not rewrite the whole system.

"Lower-level" has multiple meanings: compiled native machine code, explicit memory/thread/OS control, CPU instructions/SIMD, or kernel/driver access. These are not interchangeable. More control also means more memory-safety, concurrency, privilege and maintenance risk.

The goal is not assembly-first or kernel-mode execution. It is a small, auditable native layer for deterministic state, permissions, recovery and Windows integration.

## 2. Primary-source research

### Rust
- https://rust-lang.org/
- https://doc.rust-lang.org/book/ch04-01-what-is-ownership.html
- https://doc.rust-lang.org/nomicon/ffi.html
- https://rust-lang.org/what/embedded/
Rust compiles to native code, has no mandatory garbage collector, and checks many memory/thread-safety properties at compile time. Unsafe code and FFI still need explicit review.

### C / Python native interface
- https://docs.python.org/3/extending/
- https://docs.python.org/3/extending/embedding.html
C/C++ extensions can avoid interpreter overhead for selected operations. Python can also be embedded in a native host. This supports hybrid architecture rather than all-or-nothing replacement.

### Zig
- https://ziglang.org/
- https://ziglang.org/learn/overview/
Zig provides explicit control, C interoperability, compile-time execution and cross-compilation. It is a credible challenger for small native utilities. Rust is preferred for the first Windows control plane due to ownership guarantees, ecosystem and Windows bindings. Benchmark Zig later; do not assume Rust wins every workload.

### LLVM
- https://llvm.org/
- https://llvm.org/docs/GettingStarted.html
LLVM is compiler infrastructure and an intermediate representation/optimization/code-generation ecosystem, not an application language. Consider it only for a future custom DSL/JIT or compiler-level optimization.

### WebAssembly / WASI
- https://docs.wasmtime.dev/
WASM is a portable compilation target; WASI provides controlled system interfaces and the component model supports cross-language composition. Suitable for isolated/untrusted plugins, not the primary Windows OS-control layer.

### eBPF
- https://www.kernel.org/doc/html/next/bpf/verifier.html
- https://docs.ebpf.io/linux/concepts/verifier/
eBPF verifies restricted programs before native execution in the Linux kernel. Useful for Linux observability/networking/security, not the Windows desktop agent core.

### Windows native access
- https://learn.microsoft.com/en-us/windows/dev-environment/rust/rust-for-windows
- https://github.com/microsoft/windows-rs
- https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview
- https://learn.microsoft.com/en-us/windows/win32/etw/about-event-tracing
Rust can call Win32/COM/WinRT through Microsoft's typed bindings. UI Automation is the supported desktop accessibility/control abstraction; ETW supports event tracing and performance diagnosis. Prefer documented user-mode APIs over kernel drivers.

### CUDA
- https://docs.nvidia.com/cuda/cuda-c-programming-guide/
CUDA suits parallel numeric/GPU workloads, not general agent orchestration. Keep model inference in Ollama/vendor backends; custom kernels only after profiling proves a bottleneck.

## 3. Architecture comparison

| Technology | Main strength | Main cost/risk | AUREN role |
|---|---|---|---|
| Python | research ecosystem, rapid integration | interpreter/runtime overhead | keep for research, planning, models, connectors |
| C | direct ABI and OS access | manual memory/lifetime discipline | narrow interop/existing libraries |
| C++ | mature systems/GPU ecosystem | complexity and lifetime surface | where CUDA/vendor SDK requires |
| Rust | native code, ownership and thread-safety checks | build/learning complexity; unsafe/FFI risks | preferred native core |
| Zig | explicit control, C interop, cross-compilation | smaller ecosystem | alternative benchmark candidate |
| LLVM IR | compiler optimization/codegen | not an application layer | future custom compiler only |
| Assembly | exact instruction control | brittle, CPU-specific, costly | profiled tiny hot spots only |
| WASM/WASI | portable plugin isolation | constrained host access | optional sandbox |
| eBPF | restricted Linux kernel programs | OS mismatch and verifier constraints | not Windows core |
| CUDA | massively parallel math | transfer/sync/driver complexity | custom kernels only after profiling |

## 4. Recommended architecture

    RESEARCH / COGNITIVE LAYER
    Python: web research, source comparison, planning,
            Ollama/model connectors, experiments, evaluation
                          |
              typed local IPC, versioned protocol
              Windows Named Pipes with restrictive ACL
                          |
    NATIVE CONTROL PLANE
    Rust: task state machine, policy and approval gates,
          scheduler, idempotency, audit ledger, recovery,
          bounded file/process operations
          |                    |                   |
      SQLite owner         Windows APIs        process broker
      one writer           windows-rs          explicit allowlist
      transactions         UI Automation      no shell by default
                           ETW diagnostics
                          |
       append-only evidence/events + checkpoint hashes

    Optional: WASM/WASI for untrusted plugins; C ABI for vetted
    libraries; CUDA only for measured GPU kernels.

### Ownership and security rules

1. One authoritative writer per SQLite DB. No independent concurrent Python/Rust mutation without an explicit transaction/locking protocol.
2. Rust owns deterministic task transitions, permissions, idempotency, audit records, checkpoint integrity and recovery orchestration.
3. Python submits typed requests and consumes typed results. It must not be the only holder of durable task state.
4. Model-generated text is never executable authority. Typed tool intents are checked against explicit policy and user approval.
5. Every external action records request ID, actor, capability, approval, precondition, result, timestamp and evidence pointer.
6. Prefer Windows Named Pipes with restrictive ACL over an unauthenticated localhost HTTP authority channel.
7. Safe Rust by default. Minimize unsafe/FFI blocks; document invariants and test pointer, length, ownership and panic boundaries.
8. No kernel driver or administrator privileges for ordinary desktop automation.

## 5. AUREN component allocation

| Capability | Preferred owner | Migration |
|---|---|---|
| Web research/providers | Python | keep |
| LLM/Ollama integration | Python initially | keep |
| SQLite/FTS5 | Rust service as sole writer, existing DB retained | staged; no schema redesign initially |
| deterministic retrieval | Rust core, Python may rank/interpret | benchmark first |
| task queue/state transitions | Rust core | high priority |
| approval/capability enforcement | Rust core | high priority |
| Windows file/process APIs | Rust + windows-rs | allowlisted |
| desktop automation | UIA through Rust bindings or proven bridge | prototype |
| telemetry | ETW | optional, measured |
| GPU/model kernels | Ollama/vendor backend | no custom CUDA absent profile |
| untrusted extensions | WASM/WASI | future option |

## 6. IPC contract

Start with JSON Lines over a Windows Named Pipe; choose MessagePack only if serialization profiling justifies it. Protocol fields:
- protocol_version, request_id (idempotency key), task_id, actor
- capability, operation, arguments (strict schema and bounded size)
- approval_state/token, preconditions, deadline, trace_id
- response status, result, error_code, evidence_refs, start/end time

Statuses: SUCCEEDED, REJECTED, NEEDS_APPROVAL, FAILED, TIMED_OUT, CANCELLED, INDETERMINATE. A transport timeout must never be interpreted as successful execution.

## 7. Incremental migration

Phase 0 — Baseline:
- measure current Python latency p50/p95, memory, CPU, I/O, recovery success and error rates.
- identify hot paths from traces; do not guess.
- freeze behavior with fixtures and golden tests.

Phase 1 — Native proof:
- minimal Rust executable with health/version/capability manifest and structured logging.
- no privileged actions.
- test IPC framing, malformed requests, timeout, cancellation, crash/restart.

Phase 2 — One deterministic responsibility:
- move one isolated task transition or read-only recovery query to Rust.
- Python calls over IPC.
- compare outputs with Python implementation; keep feature flag and rollback.

Phase 3 — State ownership:
- move one writer responsibility only after transaction, locking, backup and migration tests.
- reuse existing SQLite schema; no parallel DB/event ledger.
- verify digest/row counts and recovery after forced termination.

Phase 4 — Windows integration:
- one read-only UIA inspection and one benign approval-gated action.
- least privilege and process isolation.
- ETW traces to measure overhead/failure.

Phase 5 — Specialization:
- profile again; move only demonstrated bottlenecks.
- compare Rust, Zig and existing Python/C extension options on identical workloads.
- assembly/SIMD/CUDA only for proven hot spots.

Rollback: retain Python until equivalence/reliability pass; version IPC and DB migrations; preserve backups and downgrade path; never remove working code based on a microbenchmark alone.

## 8. Acceptance metrics

Compare on same PC/workload/data and warm/cold conditions:
- latency p50/p95/p99, throughput
- peak RSS, allocation count, CPU, context switches
- I/O and SQLite lock duration
- crash/restart recovery rate
- duplicate action/idempotency violations
- unauthorized side effects (must be zero)
- evidence/audit completeness
- reproducible build and binary hash

Correctness and safety precede speed:
- 100% contract/regression tests for migrated operation.
- zero unauthorized side effects in negative tests.
- zero unreviewed writes on startup/recovery.
- no secrets/raw private conversations in logs.
- if performance difference is within noise, keep simpler implementation.

## 9. Counter-hypotheses and risks

- Python may not be the bottleneck; network, model inference, disk and browser waits can dominate.
- Rust migration may add complexity without benefit for I/O-bound paths.
- FFI can reintroduce memory unsafety; process boundary is safer for first integration.
- Native binaries need target builds, packaging, signing and update discipline.
- UIA support varies by app/accessibility tree; native code cannot make inaccessible controls accessible.
- A single-writer DB may become a bottleneck; measure before redesign.
- Zig or C may win a specific narrow task; empirical comparison outranks language preference.

## 10. Adopt / reject

ADOPT:
- Rust as preferred language for a small native Windows AUREN control plane.
- Python as high-level research/orchestration/model integration.
- documented Windows APIs, UI Automation, ETW.
- versioned local IPC, least privilege, approval-gated capabilities, append-only evidence.
- incremental, benchmark-led and reversible migration.

DO NOT ADOPT:
- wholesale Python rewrite.
- assembly-first architecture.
- eBPF/kernel drivers for Windows desktop core.
- LLVM IR as application language.
- custom CUDA without measured need.
- second DB or competing event ledger.
- unrestricted shell/file/process execution from model output.

## 11. Continuity checkpoint

Next session:
1. Re-fetch latest main, PR #152 and PR #153 heads before editing.
2. Read this architecture and the five-method re-audit.
3. Inspect current Python recovery/task code and Windows local-agent state.
4. Start Phase 0 baseline. Do not install toolchains or change the user's PC until an explicit installation/build task is approved.
5. Treat this as a proposal until a minimal proof-of-concept and benchmarks validate it.

Status:
- research and architecture decision: RECORDED
- native Rust implementation: NOT_STARTED
- local Windows build: NOT_RUN
- Python-vs-Rust benchmark: NOT_RUN
- OS-control integration: NOT_RUN
- performance/safety improvement: NOT_ESTABLISHED
