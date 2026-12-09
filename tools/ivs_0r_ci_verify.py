#!/usr/bin/env python3
"""Validate IVS-0R JSON receipt batches and their SHA-256 hash chain.

Receipt format is intentionally narrow and versioned. This checks structure,
provenance linkage and tamper evidence; it does not authenticate authors,
re-run experiments, or establish scientific truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

GENESIS = "0" * 64
TIERS = {
    "OBSERVED", "CONFIRMED", "INFERRED", "HYPOTHESIS",
    "UNVERIFIED", "REFUTED", "SUPERSEDED",
}
OUTCOMES = {"PASS", "FAIL", "INDETERMINATE", "NOT_RUN"}
REQUIRED = {
    "check_id", "evidence_tier", "assumptions", "outcome",
    "evidence_refs", "previous_hash", "receipt_hash",
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def receipt_digest(receipt: dict[str, Any]) -> str:
    body = {key: value for key, value in receipt.items() if key != "receipt_hash"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def load_receipts(path: str) -> list[dict[str, Any]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        if set(raw) - {"receipts", "format_version"}:
            raise ValueError("wrapper contains unsupported top-level keys")
        if raw.get("format_version", 1) != 1:
            raise ValueError("unsupported format_version; expected 1")
        raw = raw.get("receipts")
    if not isinstance(raw, list):
        raise ValueError("input must be a receipt list or {'receipts': [...]} wrapper")
    if any(not isinstance(item, dict) for item in raw):
        raise ValueError("every receipt must be a JSON object")
    return raw


def verify_receipts(receipts: list[dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    seen: set[str] = set()
    previous = GENESIS

    for index, receipt in enumerate(receipts):
        prefix = f"receipts[{index}]"
        missing = sorted(REQUIRED - receipt.keys())
        if missing:
            errors.append(f"{prefix}: missing required fields: {', '.join(missing)}")
            continue

        check_id = receipt["check_id"]
        if not isinstance(check_id, str) or not check_id.strip():
            errors.append(f"{prefix}: check_id must be a non-empty string")
        elif check_id in seen:
            errors.append(f"{prefix}: duplicate check_id {check_id!r}")
        else:
            seen.add(check_id)

        tier = receipt["evidence_tier"]
        if not isinstance(tier, str) or tier not in TIERS:
            errors.append(f"{prefix}: invalid evidence_tier {tier!r}")

        assumptions = receipt["assumptions"]
        if not isinstance(assumptions, list) or any(not isinstance(x, str) or not x.strip() for x in assumptions):
            errors.append(f"{prefix}: assumptions must be an array of non-empty strings")

        outcome = receipt["outcome"]
        if not isinstance(outcome, str) or outcome not in OUTCOMES:
            errors.append(f"{prefix}: invalid outcome {outcome!r}")

        refs = receipt["evidence_refs"]
        if not isinstance(refs, list) or any(not isinstance(x, str) or not x.strip() for x in refs):
            errors.append(f"{prefix}: evidence_refs must be an array of non-empty strings")
        elif outcome == "PASS" and not refs:
            errors.append(f"{prefix}: PASS requires at least one evidence_ref")

        if receipt["previous_hash"] != previous:
            errors.append(f"{prefix}: previous_hash does not match preceding receipt")

        actual = receipt_digest(receipt)
        supplied = receipt["receipt_hash"]
        if not isinstance(supplied, str) or supplied.lower() != actual:
            errors.append(f"{prefix}: receipt_hash mismatch; expected {actual}")

        # Advance using the computed digest, not an untrusted supplied value.
        previous = actual

    return {
        "format_version": 1,
        "receipt_count": len(receipts),
        "valid": not errors,
        "chain_head": previous if receipts else GENESIS,
        "errors": errors,
        "limits": [
            "Hash chaining detects content changes relative to the supplied chain; it does not authenticate the chain author.",
            "A valid receipt is not proof that its claim is scientifically true or independently reproduced.",
            "External references are not fetched and experiments are not re-executed by this verifier.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON receipt list or wrapper file")
    parser.add_argument("--output", help="optional JSON report path")
    args = parser.parse_args()
    try:
        report = verify_receipts(load_receipts(args.input))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        report = {
            "format_version": 1, "receipt_count": 0, "valid": False,
            "chain_head": GENESIS, "errors": [str(exc)],
            "limits": ["Input could not be validated."],
        }
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
