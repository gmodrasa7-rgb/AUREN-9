"""Auditable memory-to-outcome instrumentation primitives for AUREN.

This module records identifiers, versions, digests, and evidence references.
It does not store raw prompts or memory payloads, call models, or execute tools.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
EVENT_TYPES = {
    "RETRIEVAL_COMPLETED",
    "CONTEXT_INJECTED",
    "MODEL_DECISION_RECORDED",
    "AUTHORIZATION_DECIDED",
    "TOOL_DISPATCHED",
    "STATE_READBACK_COMPLETED",
    "OUTCOME_ADJUDICATED",
}
OUTCOMES = {"SUCCESS", "PARTIAL", "FAILURE", "ABSTAINED", "UNKNOWN"}
LIFECYCLE_ACTIONS = {"CREATED", "SUPERSEDED", "RETRACTED", "EXPIRED"}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _memory_refs(values: Any, field: str) -> list[dict[str, str]]:
    if not isinstance(values, list):
        raise ValueError(f"{field} must be a list")
    result = []
    seen = set()
    for item in values:
        if not isinstance(item, dict):
            raise ValueError(f"{field} entries must be objects")
        memory_id = _nonempty(item.get("memory_id"), f"{field}.memory_id")
        version_id = _nonempty(item.get("version_id"), f"{field}.version_id")
        key = (memory_id, version_id)
        if key in seen:
            raise ValueError(f"{field} contains duplicate memory version")
        seen.add(key)
        result.append({"memory_id": memory_id, "version_id": version_id})
    return result


class MemoryAuditLedger:
    """Append-only SQLite event ledger; hash chaining is integrity evidence, not independent custody."""

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("use a file-backed database for durable audit tests")
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    trace_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                );
                CREATE INDEX IF NOT EXISTS idx_audit_trace ON audit_events(trace_id, seq);
                CREATE TABLE IF NOT EXISTS memory_lifecycle_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    memory_id TEXT NOT NULL,
                    version_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    related_version_id TEXT NOT NULL DEFAULT '',
                    payload_digest TEXT NOT NULL DEFAULT '',
                    evidence_ref TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                );
                CREATE INDEX IF NOT EXISTS idx_memory_lifecycle ON memory_lifecycle_events(memory_id, version_id, seq);
                CREATE TABLE IF NOT EXISTS regression_candidates (
                    candidate_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    fixture_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                );
                CREATE TABLE IF NOT EXISTS regression_reviews (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_id TEXT NOT NULL REFERENCES regression_candidates(candidate_id),
                    decision TEXT NOT NULL CHECK(decision IN ('ACCEPTED','REJECTED')),
                    reviewer TEXT NOT NULL,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                );
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT,'audit_events is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT,'audit_events is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS memory_lifecycle_no_update
                BEFORE UPDATE ON memory_lifecycle_events BEGIN SELECT RAISE(ABORT,'memory lifecycle is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS memory_lifecycle_no_delete
                BEFORE DELETE ON memory_lifecycle_events BEGIN SELECT RAISE(ABORT,'memory lifecycle is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS regression_candidates_no_update
                BEFORE UPDATE ON regression_candidates BEGIN SELECT RAISE(ABORT,'regression candidates are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS regression_candidates_no_delete
                BEFORE DELETE ON regression_candidates BEGIN SELECT RAISE(ABORT,'regression candidates are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS regression_reviews_no_update
                BEFORE UPDATE ON regression_reviews BEGIN SELECT RAISE(ABORT,'regression reviews are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS regression_reviews_no_delete
                BEFORE DELETE ON regression_reviews BEGIN SELECT RAISE(ABORT,'regression reviews are append-only'); END;
            """)

    @contextmanager
    def _connect(self):
        con = sqlite3.connect(self.path, timeout=20)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        try:
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def record_event(self, trace_id: str, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        _nonempty(trace_id, "trace_id")
        if event_type not in EVENT_TYPES:
            raise ValueError("unsupported event_type")
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        clean = dict(payload)

        if event_type == "RETRIEVAL_COMPLETED":
            refs = _memory_refs(clean.get("retrieved"), "retrieved")
            ranked = clean.get("ranked", [])
            if not isinstance(ranked, list):
                raise ValueError("ranked must be a list")
            for item in ranked:
                if not isinstance(item, dict) or not isinstance(item.get("rank"), int) or item["rank"] < 1:
                    raise ValueError("ranked entries require a positive integer rank")
                if not isinstance(item.get("score"), (int, float)) or not math.isfinite(item["score"]):
                    raise ValueError("ranked entries require a finite score")
            clean["retrieved"] = refs
            clean["candidate_set_digest"] = clean.get("candidate_set_digest") or digest(refs)
        elif event_type == "CONTEXT_INJECTED":
            if clean.get("capture_point") != "HARNESS_BOUNDARY":
                raise ValueError("injection must be captured at HARNESS_BOUNDARY, not model self-report")
            injected = _memory_refs(clean.get("injected"), "injected")
            _nonempty(clean.get("context_digest"), "context_digest")
            retrieval = self.events(trace_id, "RETRIEVAL_COMPLETED")
            if not retrieval:
                raise ValueError("record retrieval before context injection")
            retrieved = {(x["memory_id"], x["version_id"]) for x in retrieval[-1]["payload"]["retrieved"]}
            injected_set = {(x["memory_id"], x["version_id"]) for x in injected}
            clean["injected"] = injected
            clean["retrieved_but_not_injected"] = [
                {"memory_id": m, "version_id": v} for m, v in sorted(retrieved - injected_set)
            ]
            clean["injected_without_retrieval"] = [
                {"memory_id": m, "version_id": v} for m, v in sorted(injected_set - retrieved)
            ]
            clean["injection_matches_retrieval"] = not clean["injected_without_retrieval"]
        elif event_type == "OUTCOME_ADJUDICATED":
            if clean.get("outcome") not in OUTCOMES:
                raise ValueError("outcome must be one of " + ", ".join(sorted(OUTCOMES)))
            _nonempty(clean.get("verification_source"), "verification_source")
            _nonempty(clean.get("evidence_ref"), "evidence_ref")
            if clean["verification_source"] == "MODEL_SELF_REPORT":
                raise ValueError("model self-report cannot verify task outcome")
            readbacks = self.events(trace_id, "STATE_READBACK_COMPLETED")
            if not readbacks:
                raise ValueError("outcome adjudication requires a preceding state read-back event")
            if readbacks[-1]["payload"]["verification_source"] != clean.get("verification_source"):
                raise ValueError("outcome verification source must match the latest read-back")
        elif event_type == "TOOL_DISPATCHED":
            _nonempty(clean.get("tool"), "tool")
            _nonempty(clean.get("arguments_digest"), "arguments_digest")
            authorizations = self.events(trace_id, "AUTHORIZATION_DECIDED")
            if not authorizations or authorizations[-1]["payload"]["decision"] != "ALLOW":
                raise PermissionError("tool dispatch requires the latest authorization to be ALLOW")
            authorized = authorizations[-1]["payload"]
            if clean["tool"] != authorized.get("tool") or clean["arguments_digest"] != authorized.get("arguments_digest"):
                raise PermissionError("tool dispatch does not match the authorized tool and arguments")
        elif event_type == "MODEL_DECISION_RECORDED":
            _nonempty(clean.get("decision_digest"), "decision_digest")
        elif event_type == "AUTHORIZATION_DECIDED":
            if clean.get("decision") not in {"ALLOW", "DENY", "HOLD"}:
                raise ValueError("authorization decision must be ALLOW, DENY, or HOLD")
            _nonempty(clean.get("policy_version"), "policy_version")
            if clean["decision"] == "ALLOW":
                _nonempty(clean.get("tool"), "tool")
                _nonempty(clean.get("arguments_digest"), "arguments_digest")
        elif event_type == "STATE_READBACK_COMPLETED":
            _nonempty(clean.get("verification_source"), "verification_source")
            _nonempty(clean.get("evidence_ref"), "evidence_ref")
            if clean["verification_source"] == "MODEL_SELF_REPORT":
                raise ValueError("model self-report cannot verify state")
            if clean.get("readback_status") not in {"CONFIRMED", "NO_EFFECT", "UNAVAILABLE", "CONTRADICTORY"}:
                raise ValueError("readback_status must be CONFIRMED, NO_EFFECT, UNAVAILABLE, or CONTRADICTORY")

        with self._connect() as con:
            con.execute("BEGIN IMMEDIATE")
            previous = con.execute(
                "SELECT event_hash FROM audit_events WHERE trace_id=? ORDER BY seq DESC LIMIT 1",
                (trace_id,),
            ).fetchone()
            previous_hash = previous["event_hash"] if previous else "0" * 64
            event_id = "evt_" + uuid.uuid4().hex
            body = {
                "event_id": event_id, "trace_id": trace_id, "event_type": event_type,
                "payload": clean, "previous_hash": previous_hash,
            }
            event_hash = digest(body)
            con.execute(
                "INSERT INTO audit_events(event_id,trace_id,event_type,payload_json,previous_hash,event_hash) VALUES(?,?,?,?,?,?)",
                (event_id, trace_id, event_type, canonical_json(clean), previous_hash, event_hash),
            )
        return {**body, "event_hash": event_hash}

    def events(self, trace_id: str, event_type: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as con:
            if event_type:
                rows = con.execute(
                    "SELECT * FROM audit_events WHERE trace_id=? AND event_type=? ORDER BY seq",
                    (trace_id, event_type),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM audit_events WHERE trace_id=? ORDER BY seq", (trace_id,)
                ).fetchall()
        return [{
            "event_id": r["event_id"], "trace_id": r["trace_id"], "event_type": r["event_type"],
            "payload": json.loads(r["payload_json"]), "previous_hash": r["previous_hash"],
            "event_hash": r["event_hash"],
        } for r in rows]

    def verify_trace(self, trace_id: str) -> bool:
        previous = "0" * 64
        for event in self.events(trace_id):
            body = {
                "event_id": event["event_id"], "trace_id": event["trace_id"],
                "event_type": event["event_type"], "payload": event["payload"],
                "previous_hash": previous,
            }
            if event["previous_hash"] != previous or event["event_hash"] != digest(body):
                return False
            previous = event["event_hash"]
        return True

    def record_memory_lifecycle(
        self, memory_id: str, version_id: str, action: str, *,
        related_version_id: str = "", payload_digest: str = "", evidence_ref: str = "",
    ) -> dict[str, str]:
        _nonempty(memory_id, "memory_id")
        _nonempty(version_id, "version_id")
        if action not in LIFECYCLE_ACTIONS:
            raise ValueError("unsupported lifecycle action")
        if action == "CREATED":
            _nonempty(payload_digest, "payload_digest")
        else:
            _nonempty(evidence_ref, "evidence_ref")
            with self._connect() as con:
                exists = con.execute(
                    "SELECT 1 FROM memory_lifecycle_events WHERE memory_id=? AND version_id=? AND action='CREATED'",
                    (memory_id, version_id),
                ).fetchone()
            if not exists:
                raise ValueError("cannot change lifecycle of an unknown memory version")
        if action == "SUPERSEDED":
            _nonempty(related_version_id, "related_version_id")
            with self._connect() as con:
                target = con.execute(
                    "SELECT 1 FROM memory_lifecycle_events WHERE memory_id=? AND version_id=? AND action='CREATED'",
                    (memory_id, related_version_id),
                ).fetchone()
            if not target:
                raise ValueError("superseding version must exist first")
        with self._connect() as con:
            duplicate = con.execute(
                "SELECT 1 FROM memory_lifecycle_events WHERE memory_id=? AND version_id=? AND action='CREATED'",
                (memory_id, version_id),
            ).fetchone()
            if action == "CREATED" and duplicate:
                raise ValueError("memory version already exists; versions are immutable")
        event_id = "mem_" + uuid.uuid4().hex
        with self._connect() as con:
            con.execute(
                "INSERT INTO memory_lifecycle_events(event_id,memory_id,version_id,action,related_version_id,payload_digest,evidence_ref) VALUES(?,?,?,?,?,?,?)",
                (event_id, memory_id, version_id, action, related_version_id, payload_digest, evidence_ref),
            )
        return {"event_id": event_id, "memory_id": memory_id, "version_id": version_id, "action": action}

    def active_memory_versions(self, memory_id: str) -> list[str]:
        with self._connect() as con:
            rows = con.execute(
                """SELECT version_id, action FROM memory_lifecycle_events
                   WHERE memory_id=? ORDER BY seq""", (memory_id,)
            ).fetchall()
        state: dict[str, str] = {}
        for row in rows:
            state[row["version_id"]] = row["action"]
        return sorted(v for v, action in state.items() if action == "CREATED")

    def propose_regression(self, trace_id: str, fixture: dict[str, Any]) -> str:
        _nonempty(trace_id, "trace_id")
        if not isinstance(fixture, dict):
            raise ValueError("fixture must be an object")
        required = {"task_input_digest", "expected_result", "failure_class", "negative_control"}
        if not required.issubset(fixture):
            raise ValueError("fixture requires task_input_digest, expected_result, failure_class, negative_control")
        _nonempty(fixture.get("task_input_digest"), "task_input_digest")
        _nonempty(fixture.get("failure_class"), "failure_class")
        if not isinstance(fixture.get("negative_control"), dict):
            raise ValueError("negative_control must be an object")
        outcomes = [e["payload"].get("outcome") for e in self.events(trace_id, "OUTCOME_ADJUDICATED")]
        if not outcomes or not any(x in {"FAILURE", "PARTIAL", "UNKNOWN"} for x in outcomes):
            raise ValueError("regression candidates require a failure, partial, or unknown outcome")
        candidate_id = "reg_" + uuid.uuid4().hex
        with self._connect() as con:
            con.execute(
                "INSERT INTO regression_candidates(candidate_id,trace_id,fixture_json) VALUES(?,?,?)",
                (candidate_id, trace_id, canonical_json(fixture)),
            )
        return candidate_id

    def review_regression(self, candidate_id: str, decision: str, reviewer: str, note: str) -> None:
        if decision not in {"ACCEPTED", "REJECTED"}:
            raise ValueError("decision must be ACCEPTED or REJECTED")
        _nonempty(reviewer, "reviewer")
        _nonempty(note, "note")
        with self._connect() as con:
            exists = con.execute(
                "SELECT 1 FROM regression_candidates WHERE candidate_id=?", (candidate_id,)
            ).fetchone()
            if not exists:
                raise KeyError("regression candidate not found")
            con.execute(
                "INSERT INTO regression_reviews(candidate_id,decision,reviewer,note) VALUES(?,?,?,?)",
                (candidate_id, decision, reviewer, note),
            )

    def regression_status(self, candidate_id: str) -> str:
        with self._connect() as con:
            row = con.execute(
                "SELECT decision FROM regression_reviews WHERE candidate_id=? ORDER BY seq DESC LIMIT 1",
                (candidate_id,),
            ).fetchone()
        return row["decision"] if row else "PROPOSED"


def detect_behavior_drift(
    baseline: dict[str, float], current: dict[str, float], thresholds: dict[str, float]
) -> dict[str, Any]:
    """Compare declared metrics only; caller chooses thresholds and handles HOLD/review."""
    if not baseline or set(baseline) != set(current) or set(baseline) != set(thresholds):
        raise ValueError("baseline, current, and thresholds must contain identical non-empty metric keys")
    changes = {}
    flagged = []
    for key in sorted(baseline):
        values = (baseline[key], current[key], thresholds[key])
        if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError(f"{key} values must be finite numbers")
        if thresholds[key] < 0:
            raise ValueError(f"{key} threshold must be non-negative")
        delta = float(current[key]) - float(baseline[key])
        changes[key] = {"baseline": baseline[key], "current": current[key],
                        "delta": delta, "threshold": thresholds[key],
                        "drift_detected": abs(delta) > thresholds[key]}
        if changes[key]["drift_detected"]:
            flagged.append(key)
    return {"status": "REVIEW_REQUIRED" if flagged else "NO_THRESHOLD_BREACH",
            "flagged_metrics": flagged, "changes": changes,
            "automatic_policy_change": False}
