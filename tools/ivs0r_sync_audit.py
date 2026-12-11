#!/usr/bin/env python3
"""IVS-0R structural audit for AUREN synchronization ledgers."""
import argparse
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

try:
    from .auren_sync import payload_hash, verify_sync_state, verify_target_deliveries
except ImportError:
    from auren_sync import payload_hash, verify_sync_state, verify_target_deliveries

REQUIRED = {"sync_outbox", "sync_inbox", "sync_receipts", "sync_quarantine",
            "sync_aggregate_versions", "sync_aggregate_cursors", "sync_outbox_deliveries"}


def audit_sync_database(db_path):
    findings, warnings = [], []
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        integrity = [r[0] for r in con.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            findings.append({"check": "sqlite_integrity", "detail": repr(integrity[:10])})
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk:
            findings.append({"check": "foreign_keys", "detail": f"{len(fk)} violation(s)"})
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = sorted(REQUIRED - tables)
        if missing:
            findings.append({"check": "required_tables", "detail": ", ".join(missing)})
            return {"verdict": "FAIL", "structural_status": "FAIL",
                    "findings": findings, "warnings": [], "remote_delivery": "NOT_VERIFIED"}

        findings.extend({"check": "sync_state", **x} for x in verify_sync_state(con))
        findings.extend({"check": "target_delivery", **x} for x in verify_target_deliveries(con))

        versions = defaultdict(list)
        for row in con.execute("""SELECT event_id,event_json,payload_sha256,aggregate_type,
                                  aggregate_id,aggregate_version FROM sync_outbox
                                  ORDER BY aggregate_type,aggregate_id,aggregate_version"""):
            try:
                body = json.loads(row["event_json"])
                if not isinstance(body, dict) or payload_hash(body) != row["payload_sha256"]:
                    raise ValueError("canonical event digest mismatch")
                if (body.get("event_id") != row["event_id"]
                    or body.get("aggregate_type") != row["aggregate_type"]
                    or body.get("aggregate_id") != row["aggregate_id"]
                    or body.get("aggregate_version") != row["aggregate_version"]):
                    raise ValueError("event envelope differs from indexed columns")
                versions[(row["aggregate_type"], row["aggregate_id"])].append(row["aggregate_version"])
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                findings.append({"check": "event_envelope", "event_id": row["event_id"], "detail": str(exc)})

        for (kind, ident), observed in versions.items():
            expected = list(range(1, max(observed) + 1))
            if observed != expected:
                findings.append({"check": "aggregate_sequence",
                                 "detail": f"{kind}/{ident}: expected {expected}, observed {observed}"})
            counter = con.execute(
                "SELECT last_version FROM sync_aggregate_versions WHERE aggregate_type=? AND aggregate_id=?",
                (kind, ident)).fetchone()
            if counter is None or counter["last_version"] != max(observed):
                findings.append({"check": "aggregate_counter",
                                 "detail": f"{kind}/{ident}: counter missing or not equal to {max(observed)}"})

        for row in con.execute("""SELECT d.*,o.payload_sha256 AS event_hash
                                  FROM sync_outbox_deliveries d
                                  LEFT JOIN sync_outbox o ON o.event_id=d.event_id"""):
            if row["event_hash"] is None:
                findings.append({"check": "delivery_parent", "event_id": row["event_id"],
                                 "detail": f"missing outbox parent for {row['target_id']}"})
                continue
            if row["status"] == "ACKNOWLEDGED":
                try:
                    receipt = json.loads(row["receiver_receipt_json"] or "{}")
                    if (payload_hash(receipt) != row["receiver_receipt_sha256"]
                        or receipt.get("event_id") != row["event_id"]
                        or receipt.get("consumer_id") != row["target_id"]
                        or receipt.get("payload_sha256") != row["event_hash"]
                        or receipt.get("outcome") != "APPLIED"
                        or not receipt.get("committed_at") or not receipt.get("lease_token")):
                        raise ValueError("receipt incomplete or not bound to event, target and lease")
                except (TypeError, ValueError, json.JSONDecodeError) as exc:
                    findings.append({"check": "delivery_receipt", "event_id": row["event_id"],
                                     "detail": f"{row['target_id']}: {exc}"})
            elif row["receiver_receipt_json"] or row["receiver_receipt_sha256"] or row["acknowledged_at"]:
                findings.append({"check": "premature_receipt", "event_id": row["event_id"],
                                 "detail": f"{row['target_id']} has receipt fields before ACK"})

        if not findings:
            warnings.append("Local hashes and ledgers are consistent; remote peer identity, network delivery and receiver read-back remain unverified.")
        return {
            "verdict": "FAIL" if findings else "INDETERMINATE",
            "structural_status": "FAIL" if findings else "STRUCTURAL_PASS",
            "outbox_events": con.execute("SELECT COUNT(*) FROM sync_outbox").fetchone()[0],
            "inbox_events": con.execute("SELECT COUNT(*) FROM sync_inbox").fetchone()[0],
            "target_deliveries": con.execute("SELECT COUNT(*) FROM sync_outbox_deliveries").fetchone()[0],
            "acknowledged_deliveries": con.execute("SELECT COUNT(*) FROM sync_outbox_deliveries WHERE status='ACKNOWLEDGED'").fetchone()[0],
            "findings": findings, "warnings": warnings, "remote_delivery": "NOT_VERIFIED",
        }
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    args = parser.parse_args()
    result = audit_sync_database(args.db)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if result["verdict"] == "FAIL" else 2)


if __name__ == "__main__":
    main()
