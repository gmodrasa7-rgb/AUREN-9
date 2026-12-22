import json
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
        payload={"action":"opened","issue":{"id":1,"updated_at":"2026-12-22T00:00:00Z",
            "title":"Improve durable agent recovery","body":"Compare event sourcing and checkpointing."}}
        first=ingest(state,"issues",payload)
        second=ingest(state,"issues",payload)
        self.assertEqual(first["status"],"QUEUED")
        self.assertEqual(second["status"],"DUPLICATE")
        self.assertIn("durable agent recovery",first["query"])

    def test_pull_request_target_event_queued_and_deduplicated(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"opened","pull_request":{"id":77,"updated_at":"2026-12-22T01:00:00Z",
            "head":{"sha":"a"*40},"title":"Improve research recovery","body":"Compare checkpoint replay."}}
        first=ingest(state,"pull_request_target",payload)
        second=ingest(state,"pull_request_target",payload)
        self.assertEqual(first["status"],"QUEUED")
        self.assertEqual(second["status"],"DUPLICATE")
        self.assertIn("Improve research recovery",first["query"])

    def test_unrelated_comment_is_ignored_and_explicit_command_is_queued(self):
        state={"schema":"auren-event-ledger-v1","events":[]}
        payload={"action":"created","comment":{"id":1,"body":"thanks"}}
        self.assertEqual(ingest(state,"issue_comment",payload)["status"],"IGNORED")
        payload={"action":"created","comment":{"id":2,"body":"!auren research task recovery after process crash"}}
        self.assertEqual(ingest(state,"issue_comment",payload)["status"],"QUEUED")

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
                return FakeResult()
            result=run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=fake)
            self.assertEqual(result[0]["status"],"SUCCEEDED")
            self.assertEqual(len(calls),1)
            self.assertIn("auren_community_discovery.py",calls[0][1])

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
            event["next_attempt_at"]="2000-01-01T00:00:00Z"
            event["attempts"]=2
            run_due(state,str(Path(tmp)/"db.sqlite"),str(Path(tmp)/"out"),runner=fail)
            self.assertEqual(event["status"],"FAILED")

    def test_ledger_schema_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"state.json"
            path.write_text(json.dumps({"schema":"wrong","events":[]}))
            with self.assertRaises(ValueError):
                load_state(path)

if __name__=="__main__":
    unittest.main()
