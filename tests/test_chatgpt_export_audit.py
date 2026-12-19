import json, tempfile, unittest, zipfile
from pathlib import Path
from tools.audit_chatgpt_export import (build_audit, extract_conversation, parse_json, find_duplicate_json_keys,
    source_files, MAX_JSON_ENTRY_BYTES, MAX_COMPRESSION_RATIO)

def fixture():
    return {"conversation_id":"conv-branch","title":"Branch audit","current_node":"answer-current",
      "mapping":{
       "root":{"parent":None,"children":["user-1"],"message":None},
       "user-1":{"parent":"root","children":["answer-current","answer-alt"],
        "message":{"author":{"role":"user"},"content":{"content_type":"text","parts":["Question"]}}},
       "answer-current":{"parent":"user-1","children":["tool-call"],
        "message":{"author":{"role":"assistant"},"recipient":"all",
                  "content":{"content_type":"text","parts":["Visible answer"]}}},
       "answer-alt":{"parent":"user-1","children":[],
        "message":{"author":{"role":"assistant"},"recipient":"all",
                  "content":{"content_type":"text","parts":["Alternative answer"]}}},
       "tool-call":{"parent":"answer-current","children":["tool-result"],
        "message":{"author":{"role":"assistant"},"recipient":"python",
                  "content":{"content_type":"code","text":"print(1)"}}},
       "tool-result":{"parent":"tool-call","children":[],
        "message":{"author":{"role":"python","name":"python"},
                  "content":{"content_type":"execution_output","text":"1"}}},
       "hidden":{"parent":"tool-result","children":[],
        "message":{"author":{"role":"assistant"},
          "metadata":{"is_visually_hidden_from_conversation":True},
          "content":{"content_type":"thoughts","thoughts":[{"content":"secret"}]}}}}}

class AuditTests(unittest.TestCase):
    def test_all_nodes_and_branches(self):
        summary, rows = extract_conversation(fixture(), "conversations.json")
        by = {x["node_id"]:x for x in rows}
        self.assertEqual(summary["node_count"], 7)
        self.assertEqual(summary["user_message_count"], 1)
        self.assertEqual(summary["assistant_visible_output_count"], 2)
        self.assertEqual(summary["tool_call_count"], 1)
        self.assertEqual(summary["tool_result_count"], 1)
        self.assertEqual(summary["graph"]["branch_points"], 1)
        self.assertEqual(summary["graph"]["parent_cycles"], [])
        self.assertTrue(by["answer-current"]["active_path_member"])
        self.assertTrue(by["answer-alt"]["is_alternative_branch"])
        self.assertEqual(by["answer-alt"]["text"], "Alternative answer")

    def test_tool_call_and_result_separate(self):
        _, rows = extract_conversation(fixture(), "conversations.json")
        by = {x["node_id"]:x for x in rows}
        self.assertEqual(by["tool-call"]["recipient"], "python")
        self.assertEqual(by["tool-call"]["event_type"], "tool_call")
        self.assertEqual(by["tool-call"]["text"], "print(1)")
        self.assertEqual(by["tool-result"]["actor_type"], "tool")
        self.assertEqual(by["tool-result"]["event_type"], "tool_result")
        self.assertEqual(by["tool-result"]["text"], "1")

    def test_hidden_reasoning_not_extracted(self):
        _, rows = extract_conversation(fixture(), "conversations.json")
        hidden = next(x for x in rows if x["node_id"] == "hidden")
        self.assertTrue(hidden["is_visually_hidden"])
        self.assertFalse(hidden["user_visible"])
        self.assertEqual(hidden["text"], "")

    def test_zip_hash_and_node_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / "export.zip"
            with zipfile.ZipFile(source, "w") as z:
                z.writestr("conversations.json", json.dumps([fixture()]))
            out = root / "audit"; inv = build_audit(source, out)
            self.assertEqual(inv["conversation_count"], 1)
            self.assertEqual(inv["node_count"], 7)
            self.assertTrue(inv["source_sha256"])
            self.assertEqual(len((out / "events.jsonl").read_text().splitlines()), 7)

    def test_parent_cycle_is_reported(self):
        conv = {"conversation_id":"cycle","mapping":{
          "a":{"parent":"b","message":None}, "b":{"parent":"a","message":None}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["parent_cycles"], [{"node_ids":["a","b"]}])


    def test_long_parent_chain_is_processed_without_false_cycles(self):
        mapping = {}
        for index in range(5000):
            node_id = f"n{index}"
            parent = None if index == 0 else f"n{index - 1}"
            mapping[node_id] = {"parent":parent,"children":[],"message":None}
        summary, _ = extract_conversation({"conversation_id":"long-chain","mapping":mapping}, "conversations.json")
        self.assertEqual(summary["graph"]["parent_cycles"], [])
        self.assertEqual(summary["node_count"], 5000)


    def test_flat_page_info_marks_incomplete_capture(self):
        conv = {"conversation_id":"partial","messages":[
          {"id":"m1","author":{"role":"user"},
           "content":{"content_type":"text","parts":["Hi"]}}],
          "page_info":{"has_previous_page":True,"has_next_page":False}}
        summary, _ = extract_conversation(conv, "conversations-001.json")
        self.assertTrue(summary["graph"]["pagination_incomplete"])


    def test_missing_current_node_is_unknown_not_alternative(self):
        conv = {"conversation_id":"unknown-path","mapping":{
          "root":{"parent":None,"children":["u"],"message":None},
          "u":{"parent":"root","children":[],"message":{"author":{"role":"user"},"content":{"content_type":"text","parts":["Hi"]}}}}}
        summary, rows = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["active_path_status"], "UNKNOWN_MISSING")
        self.assertTrue(all(row["active_path_member"] is None for row in rows))
        self.assertTrue(all(row["is_alternative_branch"] is None for row in rows))

    def test_inconsistent_child_edges_are_reported(self):
        conv = {"conversation_id":"edge-mismatch","current_node":"a","mapping":{
          "a":{"parent":None,"children":["b","ghost"],"message":None},
          "b":{"parent":"a","children":[],"message":None},
          "c":{"parent":"b","children":[],"message":None}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        integrity = summary["graph"]["edge_integrity"]
        self.assertFalse(integrity["consistent"])
        self.assertEqual(integrity["missing_child_edges"], [{"node_id":"b","child_node_ids":["c"]}])
        self.assertEqual(integrity["extra_child_edges"], [{"node_id":"a","child_node_ids":["ghost"]}])
        self.assertEqual(integrity["dangling_child_refs"], [{"node_id":"a","child_node_ids":["ghost"]}])

    def test_active_path_cycle_is_unknown(self):
        conv = {"conversation_id":"active-cycle","current_node":"a","mapping":{
          "a":{"parent":"b","children":["b"],"message":None},
          "b":{"parent":"a","children":["a"],"message":None}}}
        summary, rows = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["active_path_status"], "UNKNOWN_CYCLE")
        self.assertTrue(all(row["active_path_member"] is None for row in rows))
        self.assertTrue(all(row["is_alternative_branch"] is None for row in rows))

    def test_duplicate_child_edges_are_reported(self):
        conv = {"conversation_id":"duplicate-edge","current_node":"a","mapping":{
          "a":{"parent":None,"children":["b","b"],"message":None},
          "b":{"parent":"a","children":[],"message":None}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["edge_integrity"]["duplicate_child_refs"],
                         [{"node_id":"a","child_node_ids":["b","b"]}])


    def test_analysis_channel_is_not_user_visible(self):
        conv = {"conversation_id":"hidden-analysis","current_node":"a","mapping":{
          "a":{"parent":None,"children":[],"message":{"id":"a","author":{"role":"assistant"},
            "metadata":{"message_type":"analysis"},"recipient":"all","content":{"content_type":"text","parts":["private reasoning"]}}},
          "b":{"parent":"a","children":[],"message":{"id":"b","author":{"role":"assistant"},
            "channel":"final","recipient":"all","content":{"content_type":"text","parts":["public answer"]}}}}}
        summary, rows = extract_conversation(conv, "conversations.json")
        by_id = {row.get("message_id"): row for row in rows}
        self.assertFalse(by_id["a"]["user_visible"])
        self.assertEqual(by_id["a"]["text"], "")
        self.assertTrue(by_id["b"]["user_visible"])
        self.assertEqual(by_id["b"]["text"], "public answer")
        self.assertEqual(summary["assistant_visible_output_count"], 1)

    def test_malformed_graph_metadata_is_not_consistent(self):
        conv = {"conversation_id":"malformed-graph","current_node":"a","mapping":{
          "a":{"children":"not-a-list","parent":None,"message":None},
          "b":{"parent":7,"message":None},
          "c":{"children":[],"message":None}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        integrity = summary["graph"]["edge_integrity"]
        self.assertFalse(integrity["consistent"])
        self.assertEqual(integrity["malformed_children_fields"], [{"node_id":"a","children_type":"str"}])
        self.assertEqual(integrity["invalid_parent_types"], [{"node_id":"b","parent_type":"int"}])
        self.assertEqual(integrity["missing_parent_fields"], [{"node_id":"c"}])
        self.assertEqual(integrity["missing_children_fields"], [{"node_id":"b"}])

    def test_duplicate_message_ids_are_reported(self):
        conv = {"conversation_id":"duplicate-message-id","current_node":"b","mapping":{
          "a":{"parent":None,"children":["b"],"message":{"id":"same","author":{"role":"user"},"content":{"content_type":"text","parts":["A"]}}},
          "b":{"parent":"a","children":[],"message":{"id":"same","author":{"role":"assistant"},"content":{"content_type":"text","parts":["B"]}}}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["duplicate_message_ids"], ["same"])


    def test_duplicate_json_object_keys_are_detected(self):
        raw = b'{"conversations":[{"conversation_id":"x","mapping":{"node":{"parent":null},"node":{"parent":"x"}}}]}'
        data = parse_json(raw, "duplicate.json")
        findings = find_duplicate_json_keys(data)
        self.assertEqual(findings, [{"json_path":"$[0].mapping","keys":["node"]}])


    def test_duplicate_keys_in_root_wrapper_are_reported(self):
        raw = b'{"conversations":[],"conversations":[]}'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "conversations.json"
            source.write_bytes(raw)
            inv = build_audit(source, root / "audit")
        self.assertEqual(inv["errors"], [{
            "source_file": "conversations.json",
            "json_path": "$",
            "keys": ["conversations"],
            "error": "duplicate JSON object member names; parser retains last value"
        }])


    def test_non_string_child_ids_are_reported(self):
        conv = {"conversation_id":"numeric-child","current_node":"a","mapping":{
          "a":{"parent":None,"children":[7],"message":None}}}
        summary, _ = extract_conversation(conv, "conversations.json")
        integrity = summary["graph"]["edge_integrity"]
        self.assertFalse(integrity["consistent"])
        self.assertEqual(integrity["invalid_child_types"], [
            {"node_id":"a","child_index":0,"child_type":"int"}
        ])


    def test_oversized_json_file_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "conversations.json"
            with source.open("wb") as stream:
                stream.truncate(MAX_JSON_ENTRY_BYTES + 1)
            with self.assertRaisesRegex(ValueError, "exceeds maximum allowed size"):
                source_files(source)


    def test_suspicious_zip_compression_ratio_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "bomb.zip"
            payload = b"0" * (2 * 1024 * 1024)
            with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("conversations.json", payload)
            with self.assertRaisesRegex(ValueError, "suspicious compression ratio"):
                source_files(source)


    def test_zip_entry_count_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "many.zip"
            with zipfile.ZipFile(source, "w") as archive:
                for index in range(501):
                    archive.writestr(f"conversations-{index:03}.json", "[]")
            with self.assertRaisesRegex(ValueError, "Too many conversation JSON entries"):
                source_files(source)


    def test_deeply_nested_json_is_recorded_not_crashing_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "conversations.json"
            source.write_text("[" * 1500 + "0" + "]" * 1500, encoding="utf-8")
            inv = build_audit(source, root / "audit")
        self.assertEqual(inv["conversation_count"], 0)
        self.assertEqual(len(inv["errors"]), 1)
        self.assertIn("nesting limit exceeded", inv["errors"][0]["error"])


    def test_active_path_with_missing_parent_is_unknown(self):
        conv = {"conversation_id":"active-missing-parent","current_node":"b","mapping":{
          "a":{"children":["b"],"message":None},
          "b":{"parent":"a","children":[],"message":{"author":{"role":"user"},"content":{"content_type":"text","parts":["Hi"]}}}}}
        summary, rows = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["active_path_status"], "UNKNOWN_MALFORMED_ANCESTRY")
        self.assertTrue(all(row["active_path_member"] is None for row in rows))

    def test_active_path_with_orphan_parent_is_unknown(self):
        conv = {"conversation_id":"active-orphan-parent","current_node":"b","mapping":{
          "b":{"parent":"missing-node","children":[],"message":None}}}
        summary, rows = extract_conversation(conv, "conversations.json")
        self.assertEqual(summary["graph"]["active_path_status"], "UNKNOWN_ORPHAN_ANCESTRY")
        self.assertTrue(all(row["is_alternative_branch"] is None for row in rows))

    def test_flat_messages_supported(self):
        conv = {"conversation_id":"flat","messages":[
          {"id":"u","author":{"role":"user"},"content":{"content_type":"text","parts":["Hi"]}},
          {"id":"a","author":{"role":"assistant"},"content":{"content_type":"text","parts":["Hello"]}}]}
        summary, rows = extract_conversation(conv, "conversations-000.json")
        self.assertEqual(summary["graph"]["flat_messages"], 2)
        self.assertEqual([x["node_id"] for x in rows], ["u","a"])

if __name__ == "__main__": unittest.main()
