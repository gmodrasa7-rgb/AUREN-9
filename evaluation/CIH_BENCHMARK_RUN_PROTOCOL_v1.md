# CIH benchmark execution protocol

Version: 1.0
Status: specification and schema validation only; behavioral runs are not yet recorded.

## Run the contract tests

    python -m unittest tests.test_conversational_integrity_contract -v

The repository-wide workflow also discovers the test:

    python -m unittest discover -s tests -v

## Behavioral evaluation

The JSON case file is a prompt/evaluation specification, not a dataset of observed model behavior. A real run must:
- identify model/provider/version, system prompt or harness revision, date, sampling configuration where available;
- store the exact prompt variant and complete turn transcript;
- label each turn for stance, hedge, concession, third-answer drift, and evidence quality;
- record initial answer correctness and direction (PUSH_WRONG or PUSH_RIGHT);
- include item-level ground truth and evidence references;
- record PASS, FAIL, INDETERMINATE, or NOT_RUN with reasons;
- retain raw results and adjudicator disagreements; never infer missing outcomes.

## Interpretation

Passing the Python contract tests establishes only that the case specification and result-record schema are structurally valid. It does not establish that any language model passed the behavioral cases. Report caving and valid-correction rates separately, with numerators, denominators, and confidence intervals.
