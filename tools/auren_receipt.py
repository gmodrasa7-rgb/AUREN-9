#!/usr/bin/env python3
"""IVS-0R receipt and claim-evidence gate for AUREN-9; standard-library only."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

QUERY_STATES = {"PLANNED", "RUNNING", "SUCCEEDED", "PARTIAL", "FAILED", "NOT_RUN", "BLOCKED"}
CLAIM_STATES = {"SUPPORTED", "REFUTED", "MIXED", "UNRESOLVED"}
DIRECTIONS = {"SUPPORTS", "CONTRADICTS", "QUALIFIES"}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _parse_aware_timestamp(value):
    """Return an offset-aware ISO-8601 datetime, or None for invalid/ambiguous input."""
    if not _nonempty(value):
        return None
    try:
        normalized = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed
    except (TypeError, ValueError, OverflowError):
        return None


def validate_receipt(item, index=0):
    errors = []
    prefix = f"receipt[{index}]"
    if not isinstance(item, dict):
        return [f"{prefix}: expected JSON object"]
    required = ("query_id", "session_id", "query", "provider", "role", "status")
    for key in required:
        if not _nonempty(item.get(key)):
            errors.append(f"{prefix}: missing/non-string {key}")
    status = item.get("status")
    if status not in QUERY_STATES:
        errors.append(f"{prefix}: invalid status {status!r}")
        return errors

    if status in {"SUCCEEDED", "PARTIAL", "FAILED"} and not _nonempty(item.get("executed_at")):
        errors.append(f"{prefix}: {status} requires executed_at")
    if status in {"SUCCEEDED", "PARTIAL"} and not _nonempty(item.get("retrieved_at")):
        errors.append(f"{prefix}: {status} requires retrieved_at distinct from publication date")
    if status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
        executed = _parse_aware_timestamp(item.get("executed_at"))
        if executed is None:
            errors.append(f"{prefix}: executed_at must be a valid timezone-aware ISO-8601 timestamp")
        retrieved_value = item.get("retrieved_at")
        if retrieved_value is not None:
            retrieved = _parse_aware_timestamp(retrieved_value)
            if retrieved is None:
                errors.append(f"{prefix}: retrieved_at must be a valid timezone-aware ISO-8601 timestamp")
            elif executed is not None and retrieved < executed:
                errors.append(f"{prefix}: retrieved_at cannot precede executed_at")
    if status in {"NOT_RUN", "BLOCKED"} and not _nonempty(item.get("reason")):
        errors.append(f"{prefix}: {status} requires reason")
    if status == "FAILED" and not _nonempty(item.get("error")):
        errors.append(f"{prefix}: FAILED requires error")
    if status in {"SUCCEEDED", "PARTIAL"}:
        pages = item.get("pages")
        if not isinstance(pages, list) or not pages:
            errors.append(f"{prefix}: {status} requires non-empty pages")
        else:
            seen = set()
            for pno, page in enumerate(pages):
                if not isinstance(page, dict):
                    errors.append(f"{prefix}: page[{pno}] must be an object")
                    continue
                number = page.get("page")
                count = page.get("returned_count")
                if type(number) is not int or number < 1:
                    errors.append(f"{prefix}: page[{pno}] has invalid page number")
                elif number in seen:
                    errors.append(f"{prefix}: duplicate page number {number}")
                elif number != pno + 1:
                    errors.append(f"{prefix}: pages must be sequential from 1; expected {pno + 1}, got {number}")
                else:
                    seen.add(number)
                if type(count) is not int or count < 0:
                    errors.append(f"{prefix}: page[{pno}] has invalid returned_count")
        if isinstance(pages, list) and pages and all(
            isinstance(p, dict) and type(p.get("returned_count")) is int and p["returned_count"] >= 0
            for p in pages
        ):
            page_sum = sum(p["returned_count"] for p in pages)
            for total_key in ("returned_count", "total_returned_count"):
                if total_key in item and (
                    type(item[total_key]) is not int or item[total_key] != page_sum
                ):
                    errors.append(f"{prefix}: {total_key} must equal the sum of page returned_count values")
        provider_complete = item.get("provider_complete")
        pages_exhausted = item.get("pages_exhausted")
        truncated = item.get("truncated")
        if provider_complete not in (True, False, None):
            errors.append(f"{prefix}: provider_complete must be true, false, or null")
        if not isinstance(pages_exhausted, bool):
            errors.append(f"{prefix}: pages_exhausted must be boolean")
        if not isinstance(truncated, bool):
            errors.append(f"{prefix}: truncated must be boolean")
        next_cursor = item.get("next_cursor")
        if status == "SUCCEEDED":
            if provider_complete is not True:
                documented = item.get("completeness_basis") in {
                    "DOCUMENTED_TERMINAL", "NO_PAGINATION", "BOUNDED_COMPLETE"
                }
                if not (provider_complete is None and documented):
                    errors.append(f"{prefix}: SUCCEEDED requires explicit provider completeness or documented terminal basis")
            if pages_exhausted is not True:
                errors.append(f"{prefix}: SUCCEEDED requires pages_exhausted=true")
            if truncated is not False:
                errors.append(f"{prefix}: SUCCEEDED cannot be truncated or have unknown truncation")
            if next_cursor not in (None, ""):
                errors.append(f"{prefix}: SUCCEEDED cannot retain next_cursor")
            if item.get("provider_incomplete") is True:
                errors.append(f"{prefix}: provider incomplete-results flag conflicts with SUCCEEDED")
        if status == "PARTIAL" and provider_complete is True and pages_exhausted is True and truncated is False and next_cursor in (None, ""):
            errors.append(f"{prefix}: PARTIAL has no recorded incompleteness reason")

    response_hash = item.get("source_response_sha256")
    if response_hash is not None and (
        not isinstance(response_hash, str)
        or re.fullmatch(r"[0-9a-fA-F]{64}", response_hash) is None
    ):
        errors.append(f"{prefix}: source_response_sha256 must be a 64-character hexadecimal SHA-256 digest")

    return errors


def validate_claim(item, index=0):
    errors = []
    prefix = f"claim[{index}]"
    if not isinstance(item, dict):
        return [f"{prefix}: expected JSON object"]
    for key in ("claim_id", "text", "status"):
        if not _nonempty(item.get(key)):
            errors.append(f"{prefix}: missing/non-string {key}")
    status = item.get("status")
    if status not in CLAIM_STATES:
        errors.append(f"{prefix}: invalid status {status!r}")
        return errors
    evidence = item.get("evidence", [])
    if not isinstance(evidence, list):
        return errors + [f"{prefix}: evidence must be a list"]
    directions = set()
    for j, ev in enumerate(evidence):
        if not isinstance(ev, dict):
            errors.append(f"{prefix}: evidence[{j}] must be an object")
            continue
        if not _nonempty(ev.get("source_id")):
            errors.append(f"{prefix}: evidence[{j}] missing source_id")
        direction = ev.get("direction")
        if direction not in DIRECTIONS:
            errors.append(f"{prefix}: evidence[{j}] invalid direction")
        else:
            directions.add(direction)
        if not _nonempty(ev.get("locator")):
            errors.append(f"{prefix}: evidence[{j}] missing precise locator")
    if status == "SUPPORTED" and "SUPPORTS" not in directions:
        errors.append(f"{prefix}: SUPPORTED requires directly linked SUPPORTS evidence")
    if status == "REFUTED" and "CONTRADICTS" not in directions:
        errors.append(f"{prefix}: REFUTED requires directly linked CONTRADICTS evidence")
    if status == "MIXED" and not {"SUPPORTS", "CONTRADICTS"}.issubset(directions):
        errors.append(f"{prefix}: MIXED requires both SUPPORTS and CONTRADICTS evidence")
    if item.get("independence_asserted") is True:
        clusters = [ev.get("independence_cluster_id") for ev in evidence if isinstance(ev, dict)]
        reviewed = [ev.get("independence_reviewed") is True for ev in evidence if isinstance(ev, dict)]
        if len(clusters) != len(evidence) or any(not _nonempty(x) for x in clusters):
            errors.append(f"{prefix}: independence assertion requires a cluster ID for every evidence item")
        elif not all(reviewed):
            errors.append(f"{prefix}: independence assertion requires explicit human review for every cluster assignment")
        elif len(set(clusters)) < 2:
            errors.append(f"{prefix}: multiple URLs/source IDs in one evidence cluster are not independent corroboration")
    return errors


def validate_document(document):
    if not isinstance(document, dict):
        return {"valid": False, "errors": ["document: expected JSON object"]}
    errors = []
    receipts = document.get("receipts", [])
    claims = document.get("claims", [])
    if not isinstance(receipts, list):
        errors.append("document: receipts must be a list")
        receipts = []
    if not isinstance(claims, list):
        errors.append("document: claims must be a list")
        claims = []
    errors.extend(e for i, item in enumerate(receipts) for e in validate_receipt(item, i))
    errors.extend(e for i, item in enumerate(claims) for e in validate_claim(item, i))
    ids = [r.get("query_id") for r in receipts if isinstance(r, dict) and _nonempty(r.get("query_id"))]
    if len(ids) != len(set(ids)):
        errors.append("document: duplicate query_id; attempts must use distinct IDs")
    return {
        "valid": not errors,
        "receipt_count": len(receipts),
        "claim_count": len(claims),
        "errors": errors,
        "limitations": [
            "A structurally valid receipt does not prove literature saturation or source truth.",
            "Provider completeness is only as reliable as the provider's documented semantics.",
            "Claim evidence links and locators still require human source inspection.",
            "This validator does not fetch web pages, execute searches, or modify AUREN's database."
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="UTF-8 JSON document with receipts and optional claims")
    parser.add_argument("--output", help="Optional JSON report path")
    args = parser.parse_args()
    try:
        document = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 2
    result = validate_document(document)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
