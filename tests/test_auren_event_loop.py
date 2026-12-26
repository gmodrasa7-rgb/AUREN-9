import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from tools.auren_event_loop import load_state, save_state, ingest, run_due, derive_query

class FakeResult:
    returncode = 0
    stdout = "{}"
    stderr = ""

class TestAurenEventLoop(unittest.TestCase):
    def test_issue_event_queued_and_deduplicated(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"opened","issue":{"id":1,"updated_at":"2026-12-22T00:00:00Z","author_association":"OWNER",
            "title":"Improve durable agent recovery","body":"Compare event sourcing and checkpointing."}}
        first=ingest(state,"issues",payload)
        second=ingest(state,"issues",payload)
        self.assertEqual(first["status"],"QUEUED")
        self.assertEqual(second["status"],"DUPLICATE")
        self.assertIn("durable agent recovery",first["query"])

    def test_pull_request_target_event_queued_and_deduplicated(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"opened","pull_request":{"id":77,"updated_at":"2026-12-22T01:00:00Z",
            "head":{"sha":"a"*40},"author_association":"OWNER","title":"Improve research recovery","body":"Compare checkpoint replay."}}
        first=ingest(state,"pull_request_target",payload)
        second=ingest(state,"pull_request_target",payload)
        self.assertEqual(first["status"],"QUEUED")
        self.assertEqual(second["status"],"DUPLICATE")
        self.assertIn("Improve research recovery",first["query"])

    def test_unrelated_comment_is_ignored_and_explicit_command_is_queued(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"created","comment":{"id":1,"body":"thanks","author_association":"OWNER"}}
        self.assertEqual(ingest(state,"issue_comment",payload)["status"],"IGNORED")
        payload={"action":"created","comment":{"id":2,"body":"!auren research task recovery after process crash","author_association":"OWNER"}}
        self.assertEqual(ingest(state,"issue_comment",payload)["status"],"QUEUED")

    def test_untrusted_issue_author_cannot_enqueue_research(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"opened","issue":{"id":9,"updated_at":"2026-12-22T00:00:00Z",
            "author_association":"NONE","title":"Trigger research","body":"untrusted request"}}
        result=ingest(state,"issues",payload)
        self.assertEqual(result["status"],"IGNORED")
        self.assertEqual(state["events"],[])

    def test_untrusted_pull_request_target_cannot_enqueue_research(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"opened","pull_request":{"id":10,"updated_at":"2026-12-22T00:00:00Z",
            "head":{"sha":"b"*40},"author_association":"FIRST_TIME_CONTRIBUTOR",
            "title":"Trigger research","body":"untrusted request"}}
        result=ingest(state,"pull_request_target",payload)
        self.assertEqual(result["status"],"IGNORED")
        self.assertEqual(state["events"],[])

    def test_untrusted_comment_command_cannot_enqueue_research(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"created","comment":{"id":11,"body":"!auren research run expensive scan",
            "author_association":"CONTRIBUTOR"}}
        result=ingest(state,"issue_comment",payload)
        self.assertEqual(result["status"],"IGNORED")
        self.assertEqual(state["events"],[])

    def test_untrusted_markup_and_urls_are_removed(self):
        query=derive_query("issues",{"action":"opened","issue":{"title":"Research <script>bad</script>",
            "body":"see https://example.com/path and !rm -rf /"}})
        self.assertNotIn("https://",query)
        self.assertNotIn("<script>",query)
        self.assertNotIn("!",query)

    def test_state_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"state.json"
            state={"schema":"auren-event-ledger-v1","events":[]}
            ingest(state,"schedule",{})
            save_state(path,state)
            recovered=load_state(path)
            self.assertEqual(len(recovered["events"]),1)
            self.assertEqual(recovered["events"][0]["status"],"PENDING")

    def test_worker_processes_and_records_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            state={"schema":"auren-event-ledger-v1","events":[]}
            ingest(state,"schedule",{})
            calls=[]
            def fake(command,**kwargs):
                calls.append(command)
                output = Path(command[command.index("--output") + 1])
                output.write_text(json.dumps({"runs":[
                    {"provider": name, "status":"SUCCEEDED", "fetched":1, "new_candidates":1, "error":""}
                    for name in ("github_issues", "github_repositories", "hackernews", "stackoverflow")
                ]}), encoding="utf-8")
                return FakeResult()
            result=run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=fake)
            self.assertEqual(result[0]["status"],"SUCCEEDED")
            self.assertEqual(len(calls),1)
            self.assertIn("auren_community_discovery.py",calls[0][1])
            event=state["events"][0]
            self.assertTrue(event.get("execution_task_id","").startswith("tsk_"))
            with sqlite3.connect(Path(tmp)/"db.sqlite") as con:
                row=con.execute("SELECT state,objective FROM execution_tasks WHERE task_id=?",
                                (event["execution_task_id"],)).fetchone()
                self.assertIsNotNone(row)
                self.assertEqual(row[0],"PROPOSED")
                self.assertIn(event["query"],row[1])

    def test_failed_work_retries_with_backoff_then_dead_letters(self):
        with tempfile.TemporaryDirectory() as tmp:
            state={"schema":"auren-event-ledger-v1","events":[]}
            ingest(state,"schedule",{})
            def fail(*args,**kwargs):
                raise RuntimeError("network unavailable")
            result=run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=fail)
            event=state["events"][0]
            self.assertEqual(result[0]["status"],"RETRY")
            self.assertEqual(event["attempts"],1)
            self.assertIsNotNone(event["next_attempt_at"])
            first_task_id=event.get("execution_task_id")
            self.assertTrue(first_task_id.startswith("tsk_"))
            event["next_attempt_at"]="2000-01-01T00:00:00Z"
            event["attempts"]=2
            run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=fail)
            self.assertEqual(event["status"],"FAILED")
            self.assertEqual(event["execution_task_id"],first_task_id)
            with sqlite3.connect(Path(tmp)/"db.sqlite") as con:
                count=con.execute("SELECT COUNT(*) FROM execution_tasks").fetchone()[0]
                self.assertEqual(count,1)

    def test_partial_provider_results_are_retried_not_marked_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            state={"schema":"auren-event-ledger-v1","events":[]}
            ingest(state,"schedule",{})
            def partial(command,**kwargs):
                output=Path(command[command.index("--output") + 1])
                output.write_text(json.dumps({"runs":[
                    {"provider": name, "status": ("FAILED" if name=="stackoverflow" else "SUCCEEDED"),
                     "fetched":0, "new_candidates":0, "error":("timeout" if name=="stackoverflow" else "")}
                    for name in ("github_issues", "github_repositories", "hackernews", "stackoverflow")
                ]}), encoding="utf-8")
                return FakeResult()
            result=run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=partial)
            self.assertEqual(result[0]["status"],"RETRY")
            self.assertEqual(state["events"][0]["result"]["discovery_status"],"PARTIAL")
            self.assertEqual(state["events"][0]["result"]["provider_failures"],1)
            self.assertEqual(len(state["events"][0]["result"]["artifact_sha256"]),64)

    def test_missing_discovery_artifact_cannot_be_marked_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            state={"schema":"auren-event-ledger-v1","events":[]}
            ingest(state,"schedule",{})
            result=run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=lambda *a,**k: FakeResult())
            self.assertEqual(result[0]["status"],"RETRY")
            self.assertIn("artifact missing",state["events"][0]["last_error"])

    def test_scheduled_wakeups_share_one_daily_canonical_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            query="autonomous agent durable execution event driven research self improvement evaluation"
            state={"schema":"auren-event-ledger-v1","events":[
                {"event_id":"schedule-a","event_name":"schedule","query":query,"status":"PENDING","attempts":0,
                 "created_at":"2026-12-23T01:00:00Z","next_attempt_at":"2000-01-01T00:00:00Z","result":None,"last_error":None},
                {"event_id":"schedule-b","event_name":"schedule","query":query,"status":"PENDING","attempts":0,
                 "created_at":"2026-12-23T07:00:00Z","next_attempt_at":"2000-01-01T00:00:00Z","result":None,"last_error":None},
            ]}
            def fake(command,**kwargs):
                output=Path(command[command.index("--output")+1])
                output.write_text(json.dumps({"runs":[
                    {"provider":name,"status":"SUCCEEDED","fetched":1,"new_candidates":1,"error":""}
                    for name in ("github_issues","github_repositories","hackernews","stackoverflow")
                ]}),encoding="utf-8")
                return FakeResult()
            db=str(Path(tmp)/"db.sqlite")
            run_due(state,db,str(Path(tmp)/"out"),limit=2,runner=fake)
            self.assertEqual(state["events"][0]["execution_task_id"],state["events"][1]["execution_task_id"])
            with sqlite3.connect(db) as con:
                self.assertEqual(con.execute("SELECT COUNT(*) FROM execution_tasks").fetchone()[0],1)

    def test_event_capacity_blocks_without_deleting_history(self):
        state={"schema":"auren-event-ledger-v1","events":[
            {"event_id":str(i),"status":"SUCCEEDED"} for i in range(2000)
        ]}
        result=ingest(state,"schedule",{})
        self.assertEqual(result["status"],"BLOCKED_CAPACITY")
        self.assertEqual(len(state["events"]),2000)
        self.assertEqual(state["events"][0]["event_id"],"0")

    def test_ledger_schema_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"state.json"
            path.write_text(json.dumps({"schema":"wrong","events":[]}))
            with self.assertRaises(ValueError):
                load_state(path)

if __name__=="__main__":
    unittest.main()
