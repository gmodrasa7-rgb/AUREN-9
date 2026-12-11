#!/usr/bin/env python3
"""Evidence-gated cognitive graph primitives for AUREN-BIO v1.

Software architecture inspired by biological concepts; not a biological neural
simulator or a claim of human-like cognition.
"""
import argparse
import json
import sqlite3
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_SCHEMA = ROOT / "database" / "schema.sql"
BIO_MIGRATION = ROOT / "database" / "migrations" / "006_bio_cognitive.sql"
PLASTICITY_RULE_VERSION = "evidence-gated-v1"


def connect(db_path):
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init_db(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as con:
        has_migrations = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone() is not None
        if not has_migrations:
            con.executescript(BASE_SCHEMA.read_text(encoding="utf-8"))
        current = con.execute("SELECT COALESCE(MAX(version),0) FROM schema_migrations").fetchone()[0]
        if current < 6:
            con.executescript(BIO_MIGRATION.read_text(encoding="utf-8"))
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys = con.execute("PRAGMA foreign_key_check").fetchall()
        version = con.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    if integrity != "ok" or foreign_keys:
        raise RuntimeError(f"database integrity failed: {integrity}; foreign_keys={len(foreign_keys)}")
    return {"integrity_check": integrity, "foreign_key_violations": len(foreign_keys), "schema_version": version}


def add_node(db_path, node_type, label, description="", epistemic_status="UNVERIFIED", source_refs=None, metadata=None):
    node_id = "cnode_" + uuid.uuid4().hex[:20]
    with connect(db_path) as con:
        con.execute(
            """INSERT INTO cognitive_nodes(node_id,node_type,label,description,epistemic_status,source_refs_json,metadata_json)
               VALUES(?,?,?,?,?,?,?)""",
            (node_id, node_type, label, description, epistemic_status,
             json.dumps(source_refs or [], ensure_ascii=False),
             json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True)),
        )
    return node_id


def add_edge(db_path, source_node_id, target_node_id, relation_type, polarity="NEUTRAL", weight=0.1, confidence=None, status="HYPOTHESIS"):
    edge_id = "syn_" + uuid.uuid4().hex[:20]
    with connect(db_path) as con:
        con.execute(
            """INSERT INTO synaptic_edges(edge_id,source_node_id,target_node_id,relation_type,polarity,weight,confidence,status)
               VALUES(?,?,?,?,?,?,?,?)""",
            (edge_id, source_node_id, target_node_id, relation_type, polarity, weight, confidence, status),
        )
    return edge_id


def apply_plasticity(db_path, edge_id, evidence_refs, evidence_status, independent_source_count,
                     delta, rationale, polarity=None):
    """Update a synapse only with independently verified evidence.

    Source independence is asserted by the caller and must be established by
    IVS-0R; this function does not authenticate bibliographic independence.
    """
    refs = sorted(set(str(x).strip() for x in (evidence_refs or []) if str(x).strip()))
    with connect(db_path) as con:
        edge = con.execute("SELECT * FROM synaptic_edges WHERE edge_id=?", (edge_id,)).fetchone()
        if edge is None:
            raise ValueError("synaptic edge not found")
        old_weight = float(edge["weight"])
        eligible = evidence_status == "CONFIRMED" and independent_source_count >= 2 and len(refs) >= 2
        if not eligible:
            con.execute(
                """INSERT INTO plasticity_events(event_id,edge_id,event_type,previous_weight,new_weight,
                   evidence_refs_json,rule_version,rationale) VALUES(?,?,?,?,?,?,?,?)""",
                ("pl_evt_" + uuid.uuid4().hex[:20], edge_id, "HOLD", old_weight, old_weight,
                 json.dumps(refs, ensure_ascii=False), PLASTICITY_RULE_VERSION,
                 "HOLD: requires CONFIRMED evidence, at least two independent sources, and at least two distinct evidence references. " + rationale),
            )
            return {"status": "HOLD", "previous_weight": old_weight, "new_weight": old_weight}

        if not isinstance(delta, (int, float)) or not (-0.25 <= float(delta) <= 0.25):
            raise ValueError("delta must be numeric and within [-0.25, 0.25]")
        new_weight = max(0.0, min(1.0, old_weight + float(delta)))
        event_type = "POTENTIATION" if delta > 0 else "DEPRESSION" if delta < 0 else "HOLD"
        new_polarity = polarity or edge["polarity"]
        con.execute(
            """UPDATE synaptic_edges SET weight=?,polarity=?,status='ACTIVE',confidence=1.0,
               evidence_refs_json=?,last_verified_at=strftime('%Y-%m-%dT%H:%M:%fZ','now'),
               updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE edge_id=?""",
            (new_weight, new_polarity, json.dumps(refs, ensure_ascii=False), edge_id),
        )
        con.execute(
            """INSERT INTO plasticity_events(event_id,edge_id,event_type,previous_weight,new_weight,
               evidence_refs_json,rule_version,rationale) VALUES(?,?,?,?,?,?,?,?)""",
            ("pl_evt_" + uuid.uuid4().hex[:20], edge_id, event_type, old_weight, new_weight,
             json.dumps(refs, ensure_ascii=False), PLASTICITY_RULE_VERSION, rationale),
        )
    return {"status": event_type, "previous_weight": old_weight, "new_weight": new_weight}


def get_edge(db_path, edge_id):
    with connect(db_path) as con:
        row = con.execute("SELECT * FROM synaptic_edges WHERE edge_id=?", (edge_id,)).fetchone()
    return dict(row) if row else None


def record_resource_state(db_path, resource_id, resource_type, capacity, allocated, unit, metadata=None):
    if capacity < 0 or allocated < 0 or allocated > capacity:
        raise ValueError("resource allocation must satisfy 0 <= allocated <= capacity")
    with connect(db_path) as con:
        con.execute(
            """INSERT INTO resource_states(resource_id,resource_type,capacity,allocated,unit,metadata_json)
               VALUES(?,?,?,?,?,?) ON CONFLICT(resource_id) DO UPDATE SET
               resource_type=excluded.resource_type,capacity=excluded.capacity,allocated=excluded.allocated,
               unit=excluded.unit,metadata_json=excluded.metadata_json,
               observed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
            (resource_id, resource_type, capacity, allocated, unit,
             json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True)),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(ROOT / "data" / "auren.sqlite"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    node = sub.add_parser("add-node")
    node.add_argument("--type", dest="node_type", required=True)
    node.add_argument("--label", required=True)
    node.add_argument("--description", default="")
    node.add_argument("--status", default="UNVERIFIED")
    edge = sub.add_parser("add-edge")
    edge.add_argument("--source", required=True)
    edge.add_argument("--target", required=True)
    edge.add_argument("--relation", required=True)
    edge.add_argument("--polarity", default="NEUTRAL")
    edge.add_argument("--weight", type=float, default=0.1)
    args = parser.parse_args()
    if args.command == "init":
        result = init_db(args.db)
    elif args.command == "add-node":
        result = {"node_id": add_node(args.db, args.node_type, args.label, args.description, args.status)}
    else:
        result = {"edge_id": add_edge(args.db, args.source, args.target, args.relation, args.polarity, args.weight)}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
