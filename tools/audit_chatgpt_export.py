#!/usr/bin/env python3
"""Offline, branch-complete inventory of observable ChatGPT export records."""
from __future__ import annotations
import argparse, hashlib, json, zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TEXT_TYPES = {"text", "multimodal_text", "code", "execution_output", "tether_browsing_display"}
HIDDEN_TYPES = {"thoughts", "reasoning_recap", "user_editable_context", "model_editable_context"}
HIDDEN_CHANNELS = {"analysis", "justify", "confidence", "delegate_summary", "juicepred"}
COMMON_ROLES = {"user", "assistant", "system", "developer", "tool"}

# Conservative limits for untrusted exports; override only through reviewed code changes.
MAX_SOURCE_ARCHIVE_BYTES = 256 * 1024 * 1024
MAX_JSON_ENTRY_BYTES = 64 * 1024 * 1024
MAX_TOTAL_JSON_BYTES = 256 * 1024 * 1024
MAX_JSON_ENTRIES = 500
MAX_COMPRESSION_RATIO = 200

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()

def canonical_hash(value: Any) -> str:
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode())

def iso_time(value: Any):
    if not isinstance(value, (int, float)): return None
    try: return datetime.fromtimestamp(value, timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError): return None

def content_text(content, kind):
    if not isinstance(content, dict) or kind not in TEXT_TYPES: return ""
    parts = content.get("parts")
    if isinstance(parts, list):
        return "\n".join(x if isinstance(x, str) else x.get("text", "")
                         for x in parts if isinstance(x, str) or isinstance(x, dict) and isinstance(x.get("text"), str))
    for key in ("text", "summary", "result"):
        if isinstance(content.get(key), str): return content[key]
    return ""

def attachments(message):
    meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
    raw = message.get("attachments", meta.get("attachments", []))
    if not isinstance(raw, list): return []
    return [{"id": x.get("id"), "name": x.get("name"), "size": x.get("size"),
             "mime_type": x.get("mime_type"), "source": x.get("source"),
             "metadata_sha256": canonical_hash(x)}
            for x in raw if isinstance(x, dict)]

def make_record(cid, nid, parent, children, message):
    base = {"conversation_id": cid, "node_id": nid, "parent_node_id": parent,
            "child_node_ids": children, "has_message": isinstance(message, dict)}
    if not isinstance(message, dict):
        return {**base, "message_sha256": None, "content_sha256": None}
    author = message.get("author") if isinstance(message.get("author"), dict) else {}
    meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
    role, name = str(author.get("role") or "unknown"), author.get("name")
    recipient = message.get("recipient")
    content = message.get("content") if isinstance(message.get("content"), dict) else {}
    kind = str(content.get("content_type") or "unknown")
    hidden = bool(meta.get("is_visually_hidden_from_conversation", False))
    channel = message.get("channel") or meta.get("message_type")
    channel_key = str(channel).strip().lower() if channel is not None else ""
    visible = role == "user" or (role == "assistant" and not hidden
                                  and recipient in (None, "", "all") and kind not in HIDDEN_TYPES
                                  and channel_key not in HIDDEN_CHANNELS)
    text_allowed = (not hidden and kind not in HIDDEN_TYPES and role not in {"system", "developer"}
                    and (visible or role == "tool" or (role not in COMMON_ROLES and role != "unknown")
                         or (role == "assistant" and recipient not in (None, "", "all"))))
    created = message.get("create_time", message.get("created_at"))
    actor = "tool" if role == "tool" or (role not in COMMON_ROLES and role != "unknown") else role
    event_type = ("tool_call" if role == "assistant" and recipient not in (None, "", "all")
                  else "tool_result" if actor == "tool"
                  else "user_message" if role == "user"
                  else "assistant_response" if visible
                  else "other")
    return {**base, "message_id": message.get("id"), "role": role, "actor_type": actor,
            "event_type": event_type,
            "author_name": name, "recipient": recipient, "channel": channel,
            "timestamp": iso_time(created), "content_type": kind,
            "is_visually_hidden": hidden, "user_visible": visible,
            "text": content_text(content, kind) if text_allowed else "",
            "message_sha256": canonical_hash(message), "content_sha256": canonical_hash(content),
            "attachments": attachments(message), "turn_exchange_id": meta.get("turn_exchange_id"),
            "tool_call_id": meta.get("tool_call_id") or meta.get("invocation_id"),
            "model_slug": meta.get("model_slug") or message.get("model")}

def active_path(mapping, current):
    if not isinstance(current, str): return [], "UNKNOWN_MISSING"
    if current not in mapping: return [], "UNKNOWN_UNRESOLVED"
    path, seen, node_id = [], set(), current
    while True:
        if node_id in seen:
            return list(reversed(path)), "UNKNOWN_CYCLE"
        if node_id not in mapping:
            return list(reversed(path)), "UNKNOWN_ORPHAN_ANCESTRY"
        seen.add(node_id); path.append(node_id)
        node = mapping[node_id]
        if not isinstance(node, dict) or "parent" not in node:
            return list(reversed(path)), "UNKNOWN_MALFORMED_ANCESTRY"
        parent = node.get("parent")
        if parent is None:
            return list(reversed(path)), "RESOLVED"
        if not isinstance(parent, str):
            return list(reversed(path)), "UNKNOWN_MALFORMED_ANCESTRY"
        node_id = parent


def graph_integrity(mapping):
    """Compare explicit child edges with parent-derived edges; never repair silently."""
    derived = {str(k): set() for k in mapping}
    dangling_parents, dangling_children, missing_children, extra_children = [], [], [], []
    duplicate_children, malformed_children, missing_parent_fields, invalid_parent_types = [], [], [], []
    invalid_child_types, missing_children_fields = [], []
    for nid, raw in mapping.items():
        node = raw if isinstance(raw, dict) else {}
        if "parent" not in node:
            missing_parent_fields.append({"node_id": str(nid)})
        parent = node.get("parent")
        if parent is not None and not isinstance(parent, str):
            invalid_parent_types.append({"node_id": str(nid), "parent_type": type(parent).__name__})
        if isinstance(parent, str):
            if parent in derived: derived[parent].add(str(nid))
            else: dangling_parents.append({"node_id": str(nid), "parent_node_id": parent})
    for nid, raw in mapping.items():
        node = raw if isinstance(raw, dict) else {}
        explicit = node.get("children")
        if "children" not in node:
            missing_children_fields.append({"node_id": str(nid)})
            continue
        if not isinstance(explicit, list):
            malformed_children.append({"node_id": str(nid), "children_type": type(explicit).__name__})
            continue
        for index, child in enumerate(explicit):
            if not isinstance(child, str):
                invalid_child_types.append({"node_id": str(nid), "child_index": index,
                                            "child_type": type(child).__name__})
        values = [str(x) for x in explicit]
        if len(values) != len(set(values)):
            duplicate_children.append({"node_id": str(nid), "child_node_ids": values})
        invalid = [x for x in values if x not in derived]
        if invalid: dangling_children.append({"node_id": str(nid), "child_node_ids": invalid})
        expected = derived[str(nid)]
        actual = set(values)
        absent = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        if absent: missing_children.append({"node_id": str(nid), "child_node_ids": absent})
        if unexpected: extra_children.append({"node_id": str(nid), "child_node_ids": unexpected})
    return {
        "dangling_parent_refs": dangling_parents,
        "dangling_child_refs": dangling_children,
        "missing_child_edges": missing_children,
        "extra_child_edges": extra_children,
        "duplicate_child_refs": duplicate_children,
        "malformed_children_fields": malformed_children,
        "missing_children_fields": missing_children_fields,
        "missing_parent_fields": missing_parent_fields,
        "invalid_parent_types": invalid_parent_types,
        "invalid_child_types": invalid_child_types,
        "consistent": not any((dangling_parents, dangling_children, missing_children, extra_children,
                               duplicate_children, malformed_children, missing_children_fields,
                               missing_parent_fields, invalid_parent_types, invalid_child_types))
    }

def extract_conversation(conv, source_file):
    cid = str(conv.get("conversation_id") or conv.get("id") or "").strip()
    if not cid: raise ValueError("Conversation missing conversation_id/id")
    mapping = conv.get("mapping")
    records, active = [], []
    if isinstance(mapping, dict):
        derived = {str(k): [] for k in mapping}
        orphan, cycles = [], []
        for nid, raw in mapping.items():
            node = raw if isinstance(raw, dict) else {}
            parent = node.get("parent")
            if isinstance(parent, str):
                if parent in derived: derived[parent].append(str(nid))
                else: orphan.append({"node_id": str(nid), "parent_node_id": parent})
        for nid, raw in mapping.items():
            node = raw if isinstance(raw, dict) else {}
            explicit = node.get("children")
            children = [str(x) for x in explicit] if isinstance(explicit, list) else derived[str(nid)]
            records.append(make_record(cid, str(nid), node.get("parent") if isinstance(node.get("parent"), str) else None,
                                       children, node.get("message")))
        current_node = conv.get("current_node")
        active, current_node_status = active_path(mapping, current_node)
        visit_state = {}
        for start in mapping:
            if visit_state.get(start, 0) == 2:
                continue
            path, path_index, cursor = [], {}, start
            while cursor in mapping and visit_state.get(cursor, 0) == 0:
                visit_state[cursor] = 1
                path_index[cursor] = len(path)
                path.append(cursor)
                node = mapping[cursor]
                parent = node.get("parent") if isinstance(node, dict) else None
                if not isinstance(parent, str):
                    cursor = None
                    break
                cursor = parent
            if cursor in path_index:
                cycle = sorted(path[path_index[cursor]:])
                cycles.append({"node_ids": cycle})
            for node_id in path:
                visit_state[node_id] = 2
        integrity = graph_integrity(mapping)
        graph = {"mapping_nodes": len(mapping), "active_path_nodes": len(active),
                 "active_path_status": current_node_status,
                 "branch_points": sum(len(v) > 1 for v in derived.values()),
                 "orphan_parent_refs": orphan, "parent_cycles": cycles,
                 "edge_integrity": integrity}
    else:
        messages = conv.get("messages")
        if isinstance(messages, list):
            previous = None
            for i, msg in enumerate(messages):
                msg = msg if isinstance(msg, dict) else {}
                nid = str(msg.get("id") or f"message-index-{i}")
                records.append(make_record(cid, nid, previous, [], msg)); previous = nid
            active = [r["node_id"] for r in records]
            page_info = conv.get("page_info") if isinstance(conv.get("page_info"), dict) else {}
            pagination_incomplete = bool(page_info.get("has_previous_page") or page_info.get("has_next_page"))
            graph = {"mapping_nodes": 0, "flat_messages": len(records),
                     "active_path_nodes": len(active), "branch_points": 0,
                     "orphan_parent_refs": [], "parent_cycles": [],
                     "pagination_incomplete": pagination_incomplete}
        else: raise ValueError("No mapping graph or flat messages found")
    for r in records:
        r["source_file"] = source_file
        path_known = (graph.get("active_path_status") == "RESOLVED") if isinstance(mapping, dict) else True
        r["active_path_member"] = (r["node_id"] in active) if path_known else None
        r["is_alternative_branch"] = (bool(active) and not r["active_path_member"]) if path_known else None
    message_ids = [r.get("message_id") for r in records if r.get("message_id") is not None]
    seen_message_ids, duplicate_message_ids = set(), []
    for message_id in message_ids:
        key = str(message_id)
        if key in seen_message_ids and key not in duplicate_message_ids:
            duplicate_message_ids.append(key)
        seen_message_ids.add(key)
    graph["duplicate_message_ids"] = duplicate_message_ids
    summary = {"conversation_id": cid, "title": str(conv.get("title") or "(untitled)"),
               "created_at": iso_time(conv.get("create_time")), "updated_at": iso_time(conv.get("update_time")),
               "source_file": source_file, "graph": graph, "node_count": len(records),
               "message_count": sum(r["has_message"] for r in records),
               "user_message_count": sum(r.get("event_type") == "user_message" for r in records),
               "user_visible_message_count": sum(r.get("user_visible", False) for r in records),
               "assistant_visible_output_count": sum(r.get("event_type") == "assistant_response" for r in records),
               "tool_event_count": sum(r.get("event_type") in {"tool_call", "tool_result"} for r in records),
               "tool_call_count": sum(r.get("event_type") == "tool_call" for r in records),
               "tool_result_count": sum(r.get("event_type") == "tool_result" for r in records)}
    return summary, records

class JSONObject(dict):
    def __init__(self, pairs):
        super().__init__()
        self.duplicate_keys = []
        for key, value in pairs:
            if key in self:
                self.duplicate_keys.append(str(key))
            self[key] = value


def find_duplicate_json_keys(value, path="$"):
    findings = []
    if isinstance(value, JSONObject) and value.duplicate_keys:
        findings.append({"json_path": path, "keys": sorted(set(value.duplicate_keys))})
    if isinstance(value, dict):
        for key, child in value.items():
            findings.extend(find_duplicate_json_keys(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            findings.extend(find_duplicate_json_keys(child, f"{path}[{index}]"))
    return findings


def parse_json_document(raw, label):
    try: data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=JSONObject)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError(f"{label}: invalid JSON or parser nesting limit exceeded: {exc}") from exc
    if isinstance(data, list): return data, data
    if isinstance(data, dict):
        for key in ("conversations", "items"):
            if isinstance(data.get(key), list): return data, data[key]
        if isinstance(data.get("mapping"), dict) or isinstance(data.get("messages"), list): return data, [data]
    raise ValueError(f"{label}: expected conversation list/object")


def parse_json(raw, label):
    return parse_json_document(raw, label)[1]

def _read_limited(stream, limit, label):
    raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{label}: exceeds maximum allowed size ({limit} bytes)")
    return raw


def source_files(path):
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() == ".json"
                       and p.name.lower().startswith("conversation"))
        if not files: raise ValueError("No conversations*.json files in directory")
        if len(files) > MAX_JSON_ENTRIES:
            raise ValueError(f"Too many conversation JSON files (limit {MAX_JSON_ENTRIES})")
        total = actual_total = 0
        result = []
        for item in files:
            if item.stat().st_size > MAX_JSON_ENTRY_BYTES:
                raise ValueError(f"{item.name}: exceeds maximum allowed size ({MAX_JSON_ENTRY_BYTES} bytes)")
            total += item.stat().st_size
            if total > MAX_TOTAL_JSON_BYTES:
                raise ValueError(f"Total JSON input exceeds maximum allowed size ({MAX_TOTAL_JSON_BYTES} bytes)")
            with item.open("rb") as stream:
                raw = _read_limited(stream, MAX_JSON_ENTRY_BYTES, item.name)
            actual_total += len(raw)
            if actual_total > MAX_TOTAL_JSON_BYTES:
                raise ValueError(f"Actual directory JSON exceeds maximum allowed size ({MAX_TOTAL_JSON_BYTES} bytes)")
            result.append((item.name, raw))
        return result, "directory"
    if path.stat().st_size > MAX_SOURCE_ARCHIVE_BYTES:
        raise ValueError(f"Source archive exceeds maximum allowed size ({MAX_SOURCE_ARCHIVE_BYTES} bytes)")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            infos = sorted((info for info in z.infolist()
                            if not info.is_dir() and Path(info.filename).name.lower().startswith("conversation")
                            and info.filename.lower().endswith(".json")), key=lambda x: x.filename)
            if not infos: raise ValueError("ZIP contains no conversations*.json files")
            if len(infos) > MAX_JSON_ENTRIES:
                raise ValueError(f"Too many conversation JSON entries (limit {MAX_JSON_ENTRIES})")
            total = 0
            for info in infos:
                if info.flag_bits & 0x1:
                    raise ValueError(f"{info.filename}: encrypted ZIP entries are not supported")
                if info.file_size > MAX_JSON_ENTRY_BYTES:
                    raise ValueError(f"{info.filename}: exceeds maximum allowed size ({MAX_JSON_ENTRY_BYTES} bytes)")
                total += info.file_size
                if total > MAX_TOTAL_JSON_BYTES:
                    raise ValueError(f"Total uncompressed JSON exceeds maximum allowed size ({MAX_TOTAL_JSON_BYTES} bytes)")
                ratio = info.file_size / max(info.compress_size, 1)
                if info.file_size > 1024 * 1024 and ratio > MAX_COMPRESSION_RATIO:
                    raise ValueError(f"{info.filename}: suspicious compression ratio ({ratio:.1f}:1)")
            result, actual_total = [], 0
            for info in infos:
                with z.open(info, "r") as stream:
                    raw = _read_limited(stream, MAX_JSON_ENTRY_BYTES, info.filename)
                actual_total += len(raw)
                if actual_total > MAX_TOTAL_JSON_BYTES:
                    raise ValueError(f"Actual decompressed JSON exceeds maximum allowed size ({MAX_TOTAL_JSON_BYTES} bytes)")
                result.append((info.filename, raw))
            return result, "zip"
    if path.stat().st_size > MAX_JSON_ENTRY_BYTES:
        raise ValueError(f"{path.name}: exceeds maximum allowed size ({MAX_JSON_ENTRY_BYTES} bytes)")
    with path.open("rb") as stream:
        return [(path.name, _read_limited(stream, MAX_JSON_ENTRY_BYTES, path.name))], "json"

def build_audit(input_path, output_dir):
    src, kind = Path(input_path), None
    files, kind = source_files(src)
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    inv = {"format_version": "1.0", "source_name": src.name, "source_kind": kind,
           "source_sha256": digest_file(src) if src.is_file() else None,
           "source_files": [], "conversation_count": 0, "node_count": 0,
           "message_count": 0, "user_message_count": 0, "user_visible_message_count": 0,
           "assistant_visible_output_count": 0, "tool_event_count": 0,
           "tool_call_count": 0, "tool_result_count": 0,
           "conversations": [], "errors": [],
           "privacy": "LOCAL_PRIVATE_OUTPUT; offline; no raw source payload copied"}
    seen_ids = set()
    with (out / "events.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for filename, raw in files:
            inv["source_files"].append({"name": filename, "sha256": digest(raw), "bytes": len(raw)})
            try: document, conversations = parse_json_document(raw, filename)
            except ValueError as exc:
                inv["errors"].append({"source_file": filename, "error": str(exc)}); continue
            for finding in find_duplicate_json_keys(document):
                inv["errors"].append({"source_file": filename, **finding,
                                      "error": "duplicate JSON object member names; parser retains last value"})
            for index, conv in enumerate(conversations):
                if not isinstance(conv, dict):
                    inv["errors"].append({"source_file": filename, "index": index, "error": "not an object"}); continue
                try: summary, records = extract_conversation(conv, filename)
                except Exception as exc:
                    inv["errors"].append({"source_file": filename, "index": index, "error": str(exc)}); continue
                if summary["conversation_id"] in seen_ids:
                    inv["errors"].append({"source_file": filename, "conversation_id": summary["conversation_id"],
                                          "error": "duplicate conversation_id"})
                seen_ids.add(summary["conversation_id"])
                inv["conversation_count"] += 1
                for key in ("node_count", "message_count", "user_message_count",
                            "user_visible_message_count", "assistant_visible_output_count",
                            "tool_event_count", "tool_call_count", "tool_result_count"):
                    inv[key] += summary[key]
                inv["conversations"].append(summary)
                for record in records: stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    (out / "inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")
    return inv

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path, help="Export ZIP, conversations JSON, or directory")
    p.add_argument("--output-dir", required=True, type=Path, help="Private local output directory")
    args = p.parse_args()
    inv = build_audit(args.input, args.output_dir)
    print(json.dumps({"status": "AUDIT_INVENTORY_CREATED", **{k: inv[k] for k in
        ("conversation_count", "node_count", "message_count", "user_message_count",
         "user_visible_message_count", "assistant_visible_output_count",
         "tool_event_count", "tool_call_count", "tool_result_count", "source_sha256")}, "errors": len(inv["errors"]),
        "output_dir": str(args.output_dir)}, ensure_ascii=False, indent=2))
    if inv["errors"]: raise SystemExit(2)

if __name__ == "__main__": main()
