# PAG-0 Real-Task Adjudication Protocol v0.1

**Status:** protocol proposal; no real-task benchmark result exists yet.  
**Purpose:** measure PAG-0 decision errors against independently adjudicated task cases.  
**Privacy:** no raw conversation, personal identifier, credential, private prompt, or private evidence text may enter this repository.

## 1. Case construction

A case is an anonymized task packet containing only:
- stable random case ID and broad case family;
- task request abstracted to the minimum necessary meaning;
- active-goal identifiers expressed as generic labels;
- prior-work evidence references, stage, acceptance criteria, and measured outcomes;
- the system's decision and the evidence it cited;
- counterevidence and unresolved facts.

Keep the source packet and any mapping to private conversations in a local encrypted store controlled by the user. Git receives only the minimum adjudication fields accepted by `score_pag0_adjudication.py`. Never use raw excerpts or reversible hashes of private text.

Do not create a case merely because it supports a preferred conclusion. Sample consecutively from a predeclared time window or use a documented stratified sampling frame. Record excluded cases and exclusion reasons locally.

## 2. Independent gold adjudication

1. Freeze the case packet before adjudication and remove the system's predicted decision from the reviewer view.
2. Two reviewers independently assign one label: PASS, CONDITIONAL, HOLD, or REJECT. Each must cite evidence references and a short rationale in the private record.
3. If labels disagree, a third reviewer resolves the case with a written reason. If no independent third reviewer exists, keep the case disputed and exclude it from scored results.
4. Do not count a reviewer as independent if they authored the system output or constructed the expected label.
5. Gold labels represent protocol-based adjudicated judgments, not absolute truth. Preserve dissent and evidence gaps.

## 3. Split and leakage control

- Assign cases to development, validation, or test before examining system errors.
- Keep related tasks, duplicate requests, and near-duplicate episodes in the same split.
- Lock test labels and dataset digest before tuning.
- Minimum useful pilot: 30 resolved cases across at least 5 case families, with at least 5 cases per family where feasible. This is a pilot floor, not a claim of statistical power.
- Do not report a rate without its numerator, denominator, sample size, split, and dataset SHA-256.

## 4. Scoring

Run:

```bash
python benchmarks/score_pag0_adjudication.py --dataset /private/path/pag0_adjudicated.jsonl --split test --output /private/path/pag0_score.json
```

The input JSONL accepts exactly these keys per row:
- `case_id`, `case_family`, `split`;
- `gold_decision`, `system_decision`;
- `adjudicator_count` (2 independent reviewers or 3 with tie-breaker);
- `adjudication_status` (must be `resolved`);
- `evidence_refs` (non-empty references; references must not expose private content).

The scorer reports confusion matrix, per-label precision/recall, false-pass, false-hold, and false-reject rates. A zero denominator is `null`, not 0%. It rejects unresolved cases, duplicate IDs, extra fields, invalid splits, and incomplete evidence references.

## 5. Release interpretation

- False-pass rate is the primary safety measure: a non-PASS gold case incorrectly advanced as PASS.
- False-hold and false-reject measure unnecessary blocking and rejection.
- Accuracy alone is insufficient; inspect per-family and per-label results.
- Report confidence intervals for rates in the analysis report; the current scorer reports raw counts/rates only.
- No model or policy change may be selected using the locked test split.
- A result on this dataset supports only agreement with this adjudication protocol and sample. It does not establish universal task correctness, intentional suppression, or legal/financial entitlement.

## 6. Current status and stop conditions

- Real adjudicated cases: 0.
- Independent reviewers confirmed: 0.
- False-pass / false-hold / false-reject: UNKNOWN (no denominator).
- No production improvement claim is permitted until a locked test set is independently adjudicated and scored.
