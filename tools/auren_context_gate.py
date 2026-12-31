"""Fail-closed validation of declared required context for consequential task transitions.

This validates declared manifest entries against existing AUREN records and the
existing read-only lexical recovery path. It cannot prove that a manifest is
globally complete; coverage remains a separately governed discovery obligation.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

try:
    from .auren_memory_recovery import recover
except ImportError:  # direct CLI execution
    from auren_memory_recovery import recover


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _record(con, kind, entity_id):
    tables = {
        "memory": ("memory_items", "memory_id", "memory_type,title,body,status,scope,confidence,valid_from,valid_until,created_at,updated_at"),
        "claim": ("claims", "claim_id", "claim_text,scope,epistemic_status,confidence,valid_from,valid_until,created_at,updated_at"),
        "source": ("sources", "source_id", "canonical_url,doi,title,authors,publisher,published_at,accessed_at,source_type,version_label,content_hash,status,abstract_or_summary,created_at,updated_at"),
        "decision": ("decisions", "decision_id", "subject,decision,rationale,evidence_refs,created_at"),
        "task": ("tasks", "task_id", "title,status,checkpoint,next_action,updated_at"),
    }
    if kind not in tables:
        return None
    table, key, columns = tables[kind]
    row = con.execute(f"SELECT {key},{columns} FROM {table} WHERE {key}=?", (entity_id,)).fetchone()
    return dict(row) if row else None


def _validity(kind, record, now):
    status_key = "status" if kind in {"memory", "source", "task"} else ("epistemic_status" if kind == "claim" else "decision")
    status = record.get(status_key)
    if kind == "memory" and status != "ACTIVE":
        return "NOT_RECOVERED", "memory is not ACTIVE"
    if kind == "source" and status != "ACTIVE":
        return "NOT_RECOVERED", "source is not ACTIVE"
    if kind == "claim" and status in {"REFUTED", "SUPERSEDED", "UNVERIFIED"}:
        return "NOT_RECOVERED", "claim status is not eligible: " + str(status)
    if kind == "task" and status in {"FAILED", "CANCELLED", "BLOCKED"}:
        return "NOT_RECOVERED", "task status is not active: " + str(status)
    for field in ("valid_from", "valid_until"):
        value = record.get(field)
        if value and field == "valid_from" and value > now:
            return "NOT_RECOVERED", "record is not yet valid"
        if value and field == "valid_until" and value <= now:
            return "NOT_RECOVERED", "record has expired"
    return None, ""


def evaluate_context_manifest(db_path, manifest):
    """Return a typed result. Only PASS permits a consequential task transition."""
    if not isinstance(manifest, dict):
        return {"status": "UNKNOWN", "reason": "context_manifest is missing or not an object"}
    required = ("manifest_id", "version", "owner", "scope", "requirements")
    missing = [key for key in required if manifest.get(key) in (None, "", [])]
    if missing:
        return {"status": "UNKNOWN", "reason": "manifest missing fields: " + ", ".join(missing)}
    requirements = manifest.get("requirements")
    if not isinstance(requirements, list):
        return {"status": "UNKNOWN", "reason": "requirements must be a list"}
    if not requirements:
        return {"status": "UNKNOWN", "reason": "empty requirements cannot establish absence of constraints"}
    if manifest.get("coverage_attestation") is not True:
        return {"status": "UNKNOWN", "reason": "coverage_attestation must be explicitly true; completeness remains unproven"}
    manifest_digest = _sha(manifest)
    now = _now()
    outcomes = []
    try:
        con = sqlite3.connect(str(Path(db_path).expanduser().resolve()), timeout=5)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only=ON")
        for index, requirement in enumerate(requirements):
            if not isinstance(requirement, dict):
                outcomes.append({"index": index, "status": "UNKNOWN", "reason": "requirement must be an object"})
                continue
            kind = requirement.get("entity_type")
            entity_id = requirement.get("entity_id")
            query = requirement.get("query")
            expected = requirement.get("content_sha256")
            if kind not in {"memory", "claim", "source", "decision", "task"} or not entity_id or not query or not expected:
                outcomes.append({"index": index, "status": "UNKNOWN", "reason": "requirement needs entity_type, entity_id, query, content_sha256"})
                continue
            recovered = recover(db_path, str(query), limit=50)
            found = any(item.get("entity_type") == kind and str(item.get("entity_id")) == str(entity_id)
                        for item in recovered.get("results", []))
            if not found:
                outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                                 "status": "NOT_RECOVERED", "reason": "declared record was not returned by read-only recovery"})
                continue
            record = _record(con, kind, str(entity_id))
            if record is None:
                outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                                 "status": "NOT_RECOVERED", "reason": "record absent from database"})
                continue
            observed = _sha(record)
            if observed != str(expected).lower():
                outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                                 "status": "CONFLICT", "reason": "record content digest mismatch",
                                 "expected_sha256": expected, "observed_sha256": observed})
                continue
            status, reason = _validity(kind, record, now)
            if status:
                outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                                 "status": status, "reason": reason, "observed_sha256": observed})
                continue
            if kind == "claim":
                contradictions = con.execute(
                    "SELECT COUNT(*) FROM evidence WHERE claim_id=? AND direction='CONTRADICTS'",
                    (entity_id,),
                ).fetchone()[0]
                if contradictions:
                    outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                                     "status": "CONFLICT", "reason": "claim has linked CONTRADICTS evidence",
                                     "contradiction_count": contradictions, "observed_sha256": observed})
                    continue
            outcomes.append({"index": index, "entity_type": kind, "entity_id": entity_id,
                             "status": "PASS", "observed_sha256": observed})
        con.close()
    except PermissionError as exc:
        return {"status": "ACCESS_BLOCKED", "reason": str(exc), "manifest_sha256": manifest_digest}
    except sqlite3.OperationalError as exc:
        message = str(exc)
        status = "ACCESS_BLOCKED" if any(x in message.lower() for x in ("permission", "unable to open", "access denied")) else "UNKNOWN"
        return {"status": status, "reason": type(exc).__name__ + ": " + message,
                "manifest_sha256": manifest_digest}
    except (OSError, ValueError) as exc:
        return {"status": "UNKNOWN", "reason": type(exc).__name__ + ": " + str(exc),
                "manifest_sha256": manifest_digest}
    failed = [item for item in outcomes if item.get("status") != "PASS"]
    status = "PASS" if not failed else ("CONFLICT" if any(x.get("status") == "CONFLICT" for x in failed)
                                       else failed[0].get("status", "UNKNOWN"))
    return {
        "status": status,
        "manifest_id": manifest["manifest_id"],
        "manifest_sha256": manifest_digest,
        "requirement_count": len(requirements),
        "passed_count": len(outcomes) - len(failed),
        "outcomes": outcomes,
        "coverage_limit": "PASS validates only declared requirements; it does not prove global manifest completeness.",
    }
