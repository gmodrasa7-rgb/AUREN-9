#!/usr/bin/env python3
"""AUREN GEAR experience-to-capability loop; deterministic, auditable, dependency-free."""
import argparse
import json
import sqlite3
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"


def connect(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def ensure_db(db):
    Path(db).parent.mkdir(parents=True, exist_ok=True)
    with connect(db) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("database integrity check failed")


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def event(con, entity_type, entity_id, action, after, reason):
    con.execute(
        "INSERT INTO change_events(event_id,entity_type,entity_id,action,after_json,reason) VALUES(?,?,?,?,?,?)",
        ("evt_" + uuid.uuid4().hex[:20], entity_type, entity_id, action,
         json.dumps(after, ensure_ascii=False), reason),
    )


def task_create(a):
    ensure_db(a.db)
    task_id = "tsk_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        con.execute(
            "INSERT INTO tasks(task_id,title,status,checkpoint,next_action) VALUES(?,?,'PLANNED',?,?)",
            (task_id, a.title, a.checkpoint, a.next_action),
        )
        event(con, "task", task_id, "CREATED",
              {"title": a.title, "status": "PLANNED", "next_action": a.next_action},
              "Task created through AUREN evolution CLI")
    emit({"task_id": task_id, "status": "PLANNED"})


def task_update(a):
    ensure_db(a.db)
    fields, values = [], []
    if a.status:
        fields.append("status=?")
        values.append(a.status)
    if a.checkpoint is not None:
        fields.append("checkpoint=?")
        values.append(a.checkpoint)
    if a.next_action is not None:
        fields.append("next_action=?")
        values.append(a.next_action)
    if not fields:
        raise SystemExit("at least one of --status, --checkpoint, --next-action is required")
    values.append(a.task_id)
    with connect(a.db) as con:
        before = con.execute("SELECT * FROM tasks WHERE task_id=?", (a.task_id,)).fetchone()
        if not before:
            raise SystemExit("task not found")
        con.execute(f"UPDATE tasks SET {', '.join(fields)}, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE task_id=?", values)
        after = dict(con.execute("SELECT * FROM tasks WHERE task_id=?", (a.task_id,)).fetchone())
        event(con, "task", a.task_id, "UPDATED", after, a.reason)
    emit(after)


def experience_record(a):
    ensure_db(a.db)
    exp_id = "exp_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if a.task_id and not con.execute("SELECT 1 FROM tasks WHERE task_id=?", (a.task_id,)).fetchone():
            raise SystemExit("task not found")
        con.execute(
            """INSERT INTO experiences(experience_id,task_id,outcome,title,context,action_taken,observed_result,lesson,tags)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (exp_id, a.task_id, a.outcome, a.title, a.context, a.action, a.result, a.lesson, a.tags),
        )
        event(con, "experience", exp_id, "RECORDED",
              {"task_id": a.task_id, "outcome": a.outcome, "title": a.title, "lesson": a.lesson},
              "Observed experience; recording does not itself validate a general strategy")
    emit({"experience_id": exp_id, "task_id": a.task_id, "outcome": a.outcome, "status": "RECORDED_NOT_GENERALIZED"})


def experience_search(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        rows = con.execute(
            """SELECT e.*, bm25(evolution_fts) AS rank
               FROM evolution_fts JOIN experiences e ON e.experience_id=evolution_fts.entity_id
               WHERE evolution_fts MATCH ? AND evolution_fts.entity_type='experience'
               ORDER BY rank LIMIT ?""",
            (a.query, a.limit),
        ).fetchall()
    emit([dict(r) for r in rows])


def strategy_extract(a):
    ensure_db(a.db)
    strategy_id = "sty_" + uuid.uuid4().hex[:20]
    link_id = "lnk_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        exp = con.execute("SELECT experience_id FROM experiences WHERE experience_id=?", (a.experience_id,)).fetchone()
        if not exp:
            raise SystemExit("experience not found")
        con.execute(
            "INSERT INTO strategies(strategy_id,title,procedure,scope,status) VALUES(?,?,?,?,'CANDIDATE')",
            (strategy_id, a.title, a.procedure, a.scope),
        )
        con.execute(
            "INSERT INTO experience_strategy_links(link_id,experience_id,strategy_id,relation,notes) VALUES(?,?,?,'EXTRACTED_FROM',?)",
            (link_id, a.experience_id, strategy_id, a.notes),
        )
        event(con, "strategy", strategy_id, "CANDIDATE_CREATED",
              {"source_experience": a.experience_id, "title": a.title},
              "Single experience yields a candidate only; no verified capability promotion")
    emit({"strategy_id": strategy_id, "status": "CANDIDATE", "source_experience": a.experience_id})


def strategy_link(a):
    ensure_db(a.db)
    link_id = "lnk_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        if not con.execute("SELECT 1 FROM strategies WHERE strategy_id=?", (a.strategy_id,)).fetchone():
            raise SystemExit("strategy not found")
        if not con.execute("SELECT 1 FROM experiences WHERE experience_id=?", (a.experience_id,)).fetchone():
            raise SystemExit("experience not found")
        con.execute(
            "INSERT INTO experience_strategy_links(link_id,experience_id,strategy_id,relation,notes) VALUES(?,?,?,?,?)",
            (link_id, a.experience_id, a.strategy_id, a.relation, a.notes),
        )
        event(con, "strategy", a.strategy_id, "EVIDENCE_LINKED",
              {"experience_id": a.experience_id, "relation": a.relation}, a.notes)
    emit({"link_id": link_id, "strategy_id": a.strategy_id, "relation": a.relation})


def strategy_review(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        row = con.execute("SELECT status FROM strategies WHERE strategy_id=?", (a.strategy_id,)).fetchone()
        if not row:
            raise SystemExit("strategy not found")
        if row["status"] != "CANDIDATE":
            raise SystemExit("only CANDIDATE strategies can be reviewed")
        if a.decision == "VERIFIED":
            support = con.execute(
                """SELECT COUNT(DISTINCT l.experience_id) AS n,
                          COUNT(DISTINCT CASE WHEN e.outcome='SUCCESS' THEN e.task_id END) AS successful_tasks,
                          SUM(CASE WHEN e.outcome='SUCCESS' THEN 1 ELSE 0 END) AS successes,
                          SUM(CASE WHEN e.outcome<>'SUCCESS' THEN 1 ELSE 0 END) AS non_success_supports
                   FROM experience_strategy_links l JOIN experiences e ON e.experience_id=l.experience_id
                   WHERE l.strategy_id=? AND l.relation='SUPPORTS'""",
                (a.strategy_id,),
            ).fetchone()
            if support["n"] is None or support["n"] < 2 or (support["successful_tasks"] or 0) < 2:
                raise SystemExit("verification blocked: require SUPPORTS links from SUCCESS experiences on at least 2 distinct tasks")
            if (support["non_success_supports"] or 0) > 0:
                raise SystemExit(
                    "verification blocked: SUPPORTS links include FAILURE/PARTIAL experiences; "
                    "correct the evidence relations before review"
                )
            contradiction = con.execute(
                """SELECT COUNT(DISTINCT l.experience_id) AS experiences,
                          COUNT(DISTINCT e.task_id) AS tasks,
                          SUM(CASE WHEN e.outcome='FAILURE' THEN 1 ELSE 0 END) AS failures,
                          SUM(CASE WHEN e.outcome='PARTIAL' THEN 1 ELSE 0 END) AS partials
                   FROM experience_strategy_links l
                   JOIN experiences e ON e.experience_id=l.experience_id
                   WHERE l.strategy_id=? AND l.relation='CONTRADICTS'""",
                (a.strategy_id,),
            ).fetchone()
            if (contradiction["experiences"] or 0) > 0:
                raise SystemExit(
                    "verification blocked: unresolved CONTRADICTS evidence "
                    f"(experiences={contradiction['experiences']}, "
                    f"tasks={contradiction['tasks']}, failures={contradiction['failures'] or 0}, "
                    f"partials={contradiction['partials'] or 0}); "
                    "strategy remains CANDIDATE pending scoped adjudication"
                )
        con.execute(
            "UPDATE strategies SET status=?,review_reason=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE strategy_id=?",
            (a.decision, a.reason, a.strategy_id),
        )
        event(con, "strategy", a.strategy_id, a.decision,
              {"status": a.decision, "reason": a.reason},
              "Explicit review; VERIFIED requires successful supporting experiences from two distinct tasks")
    emit({"strategy_id": a.strategy_id, "status": a.decision, "reason": a.reason})


def strategy_search(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        rows = con.execute(
            """SELECT s.*, bm25(evolution_fts) AS rank
               FROM evolution_fts JOIN strategies s ON s.strategy_id=evolution_fts.entity_id
               WHERE evolution_fts MATCH ? AND evolution_fts.entity_type='strategy'
               AND (?='ALL' OR s.status=?)
               ORDER BY rank LIMIT ?""",
            (a.query, a.status, a.status, a.limit),
        ).fetchall()
    emit([dict(r) for r in rows])


def strategy_use(a):
    ensure_db(a.db)
    use_id = "use_" + uuid.uuid4().hex[:20]
    with connect(a.db) as con:
        task = con.execute("SELECT task_id FROM tasks WHERE task_id=?", (a.task_id,)).fetchone()
        strategy = con.execute("SELECT status,title FROM strategies WHERE strategy_id=?", (a.strategy_id,)).fetchone()
        if not task:
            raise SystemExit("task not found")
        if not strategy:
            raise SystemExit("strategy not found")
        if strategy["status"] != "VERIFIED":
            raise SystemExit("only VERIFIED strategies may be applied; candidate strategies are research leads")
        con.execute(
            "INSERT INTO task_strategy_uses(use_id,task_id,strategy_id,notes) VALUES(?,?,?,?)",
            (use_id, a.task_id, a.strategy_id, a.notes),
        )
        event(con, "task", a.task_id, "STRATEGY_APPLIED",
              {"strategy_id": a.strategy_id, "strategy_title": strategy["title"]},
              a.notes or "Applied a VERIFIED strategy")
    emit({"use_id": use_id, "task_id": a.task_id, "strategy_id": a.strategy_id, "status": "APPLIED"})


def evaluation_record(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        if not con.execute("SELECT 1 FROM tasks WHERE task_id=?", (a.task_id,)).fetchone():
            raise SystemExit("task not found")
        evaluation_id = "eva_" + uuid.uuid4().hex[:20]
        conditions = json.dumps({"task_id": a.task_id, "notes": a.conditions}, ensure_ascii=False)
        con.execute(
            "INSERT INTO evaluations(evaluation_id,test_name,system_version,metric,value,sample_size,conditions) VALUES(?,?,?,?,?,?,?)",
            (evaluation_id, "task:" + a.task_id, a.version, a.metric, a.value, a.sample_size, conditions),
        )
        event(con, "evaluation", evaluation_id, "RECORDED",
              {"task_id": a.task_id, "metric": a.metric, "value": a.value, "sample_size": a.sample_size},
              "Raw evaluation measurement; direction and statistical significance are not inferred")
    emit({"evaluation_id": evaluation_id, "task_id": a.task_id, "metric": a.metric, "value": a.value})


def evaluation_compare(a):
    ensure_db(a.db)
    with connect(a.db) as con:
        rows = con.execute(
            """SELECT evaluation_id,system_version,metric,value,sample_size,conditions,created_at
               FROM evaluations WHERE test_name=? AND metric=?
               ORDER BY created_at DESC LIMIT ?""",
            ("task:" + a.task_id, a.metric, a.limit),
        ).fetchall()
    items = [dict(r) for r in rows]
    if len(items) < 2:
        emit({"task_id": a.task_id, "metric": a.metric, "status": "INSUFFICIENT_BASELINE", "records": items})
        return
    latest, previous = items[0], items[1]
    delta = latest["value"] - previous["value"]
    percent = None if previous["value"] == 0 else (delta / abs(previous["value"])) * 100
    emit({
        "task_id": a.task_id, "metric": a.metric, "status": "COMPARISON_ONLY",
        "latest": latest, "previous": previous, "absolute_delta": delta,
        "percent_delta": percent,
        "warning": "Positive delta is not automatically an improvement; interpret metric direction, sample size, conditions, and uncertainty.",
    })


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="command", required=True)
    q = s.add_parser("task-create"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--title", required=True); q.add_argument("--checkpoint", default=""); q.add_argument("--next-action", default=""); q.set_defaults(func=task_create)
    q = s.add_parser("task-update"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task-id", required=True); q.add_argument("--status", choices=["PLANNED","RUNNING","BLOCKED","COMPLETED","FAILED","CANCELLED"]); q.add_argument("--checkpoint"); q.add_argument("--next-action"); q.add_argument("--reason", default=""); q.set_defaults(func=task_update)
    q = s.add_parser("experience-record"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task-id"); q.add_argument("--outcome", choices=["SUCCESS","FAILURE","PARTIAL"], required=True); q.add_argument("--title", required=True); q.add_argument("--context", default=""); q.add_argument("--action", default=""); q.add_argument("--result", default=""); q.add_argument("--lesson", required=True); q.add_argument("--tags", default=""); q.set_defaults(func=experience_record)
    q = s.add_parser("experience-search"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--query", required=True); q.add_argument("--limit", type=int, default=10); q.set_defaults(func=experience_search)
    q = s.add_parser("strategy-extract"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--experience-id", required=True); q.add_argument("--title", required=True); q.add_argument("--procedure", required=True); q.add_argument("--scope", default=""); q.add_argument("--notes", default=""); q.set_defaults(func=strategy_extract)
    q = s.add_parser("strategy-link"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--strategy-id", required=True); q.add_argument("--experience-id", required=True); q.add_argument("--relation", choices=["SUPPORTS","CONTRADICTS"], required=True); q.add_argument("--notes", default=""); q.set_defaults(func=strategy_link)
    q = s.add_parser("strategy-review"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--strategy-id", required=True); q.add_argument("--decision", choices=["VERIFIED","REJECTED"], required=True); q.add_argument("--reason", required=True); q.set_defaults(func=strategy_review)
    q = s.add_parser("strategy-search"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--query", required=True); q.add_argument("--status", choices=["ALL","CANDIDATE","VERIFIED","REJECTED","DEPRECATED"], default="ALL"); q.add_argument("--limit", type=int, default=10); q.set_defaults(func=strategy_search)
    q = s.add_parser("strategy-use"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task-id", required=True); q.add_argument("--strategy-id", required=True); q.add_argument("--notes", default=""); q.set_defaults(func=strategy_use)
    q = s.add_parser("evaluation-record"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task-id", required=True); q.add_argument("--metric", required=True); q.add_argument("--value", type=float, required=True); q.add_argument("--sample-size", type=int, default=0); q.add_argument("--version", default="unversioned"); q.add_argument("--conditions", default=""); q.set_defaults(func=evaluation_record)
    q = s.add_parser("evaluation-compare"); q.add_argument("--db", default="data/auren.sqlite"); q.add_argument("--task-id", required=True); q.add_argument("--metric", required=True); q.add_argument("--limit", type=int, default=10); q.set_defaults(func=evaluation_compare)
    a = p.parse_args()
    if hasattr(a, "limit") and a.limit < 1: raise SystemExit("--limit must be >= 1")
    if hasattr(a, "sample_size") and a.sample_size < 0: raise SystemExit("--sample-size must be >= 0")
    a.func(a)


if __name__ == "__main__":
    main()
