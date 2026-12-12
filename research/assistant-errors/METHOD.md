# Evidence and Classification Method

## Unit of analysis

An incident is a specific assistant behavior that violated the user's stated request, a factual/evidentiary requirement, an execution boundary, or a previously established operating contract. Repeated behavior may be linked by a recurrence group but must retain separate dates and evidence.

## Evidence hierarchy

1. Original user/assistant message or tool result with stable conversation reference.
2. External target read-back (GitHub commit/file, submitted form receipt, email record, CI run).
3. Reproducible test output tied to exact code revision.
4. Conversation summary or memory-derived description.
5. Assistant's own later recollection.

A claim about an action is not evidence that the action occurred.

## Confidence labels

- CONFIRMED: direct evidence establishes the assistant behavior and the relevant contradiction/failure.
- CONFIRMED_BEHAVIOR_ONLY: the behavior itself is directly observable, but broader historical frequency, downstream impact, or causal attribution is not yet established.
- PROVISIONAL: reliable summary exists but original transcript or external artifact is missing.
- UNRESOLVED: evidence is conflicting or insufficient.
- REFUTED: the alleged error is contradicted by stronger evidence.

## Severity

- S0: no meaningful user impact.
- S1: minor inconvenience or low-impact factual error.
- S2: material wasted effort, research contamination, or repeated workflow failure.
- S3: consequential false completion, financial/legal/health/security impact, or sensitive-data exposure risk.
- S4: irreversible or severe harm.

Severity is provisional and must be based on demonstrated or plausible impact, not emotional intensity.

## Root-cause dimensions

- Instruction interpretation
- Context retrieval / state continuity
- Tool selection or tool execution
- External action verification
- Evidence/citation integrity
- Uncertainty calibration
- Privacy / authority boundary
- Response termination / completion gating
- Evaluation and regression coverage

Multiple contributing factors may apply. Do not attribute intent without evidence.

## Metrics

Report denominators:
- Confirmed incidents / total reviewed conversations
- False completion claims / all completion claims
- Unsupported factual claims / sampled factual claims
- Citation resolution rate
- Tool-action verification rate
- Repeat rate after regression fix
- Mean time to detect and correct

Do not report a rate until the sample frame and denominator are defined. Unknown denominators are UNKNOWN, not zero.

## Privacy

Public/private repository status must be checked before import. Raw exports, full prompts, private messages, identifiers, and personal information remain outside this ledger. This Git repository is private at the time of initialization; nevertheless, only minimal redacted evidence is stored.
