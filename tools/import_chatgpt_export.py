#!/usr/bin/env python3
"""Preview and selectively import a ChatGPT data export into a private AUREN DB.

No network access. No automatic import. A JSON allowlist and --apply are both
required before any conversation content is written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def load_export(path: Path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        conversations = data
    elif isinstance(data, dict):
        conversations = data.get("conversations", data.get("items"))
    else:
        conversations = None
    if not isinstance(conversations, list):
        raise ValueError("Expected conversations.json to contain a list of conversations")
    return conversations


def message_text(content):
    if not isinstance(content, dict):
        return ""
    parts = content.get("parts")
    if isinstance(parts, list):
        out = []
        for part in parts:
            if isinstance(part, str):
                out.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                out.append(part["text"])
        return "\n".join(x for x in out if x.strip())
    text = content.get("text")
    return text if isinstance(text, str) else ""


def active_path(conversation):
    mapping = conversation.get("mapping")
    if not isinstance(mapping, dict):
        return []
    current = conversation.get("current_node")
    if current in mapping:
        chain = []
        seen = set()
        node_id = current
        while node_id and node_id in mapping and node_id not in seen:
            seen.add(node_id)
            node = mapping[node_id]
            chain.append((node_id, node))
            node_id = node.get("parent")
        return list(reversed(chain))
    # Some exports may omit current_node. Keep all nodes in deterministic time order
    # and label the fallback so the caller can distinguish it from a current path.
    return sorted(
        mapping.items(),
        key=lambda item: (
            (item[1].get("message") or {}).get("create_time") or 0,
            item[0]
        )
    )


def extract_conversation(conversation):
    conversation_id = str(conversation.get("conversation_id") or conversation.get("id") or "").strip()
    if not conversation_id:
        raise ValueError("Conversation is missing id/conversation_id")
    title = str(conversation.get("title") or "(untitled conversation)").strip()
    lines = []
    for node_id, node in active_path(conversation):
        message = node.get("message")
        if not isinstance(message, dict):
            continue
        author = message.get("author") or {}
        role = author.get("role")
        if role not in {"user", "assistant"}:
            continue
        text = message_text(message.get("content") or {})
        if not text.strip():
            continue
        created = message.get("create_time")
        timestamp = ""
        if isinstance(created, (int, float)):
            try:
                timestamp = datetime.fromtimestamp(
                    created, timezone.utc
                ).isoformat(timespec="seconds")
            except (OverflowError, OSError, ValueError):
                timestamp = "UNRESOLVED_TIMESTAMP"
        lines.append(f"[{timestamp or 'TIME_UNKNOWN'}] {role} [{node_id}]\n{text}")
    body = "\n\n".join(lines).strip()
    if not body:
        raise ValueError(f"Conversation {conversation_id} contains no importable user/assistant text")
    # A missing current_node means the entire available tree was used; do not hide it.
    path_mode = "CURRENT_NODE_ANCESTRY" if conversation.get("current_node") else "FULL_MAPPING_FALLBACK"
    body = f"IMPORT_PATH_MODE={path_mode}\nCONVERSATION_ID={conversation_id}\nTITLE={title}\n\n{body}"
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return {
        "conversation_id": conversation_id,
        "title": title,
        "body": body,
        "digest": digest,
        "characters": len(body),
        "path_mode": path_mode
    }


def selected_records(conversations, allowlist):
    records = []
    errors = []
    for index, conversation in enumerate(conversations):
        if not isinstance(conversation, dict):
            errors.append({"index": index, "error": "not_an_object"})
            continue
        cid = str(conversation.get("conversation_id") or conversation.get("id") or "").strip()
        if cid not in allowlist:
            continue
        try:
            records.append(extract_conversation(conversation))
        except Exception as exc:
            errors.append({"index": index, "conversation_id": cid, "error": str(exc)})
    found = {r["conversation_id"] for r in records}
    missing = sorted(allowlist - found)
    return records, errors, missing


def import_records(db_path: Path, records):
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"AUREN database not found: {db_path}")
    inserted = 0
    with sqlite3.connect(db_path) as con:
        con.execute("PRAGMA foreign_keys=ON")
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        if "sources" not in tables:
            raise RuntimeError("AUREN database schema is missing the sources table")
        for record in records:
            canonical_url = (
                "chatgpt-export://conversation/" +
                record["conversation_id"] + "/" + record["digest"]
            )
            source_id = "src_chatgpt_" + hashlib.sha256(
                canonical_url.encode("utf-8")
            ).hexdigest()[:20]
            cur = con.execute(
                """INSERT OR IGNORE INTO sources
                   (source_id, canonical_url, title, source_type, license,
                    content_hash, abstract_or_summary)
                   VALUES (?, ?, ?, 'chatgpt_export_private', 'PRIVATE_USER_EXPORT',
                           ?, ?)""",
                (
                    source_id, canonical_url, record["title"],
                    record["digest"], record["body"]
                )
            )
            inserted += cur.rowcount
    return {"inserted": inserted, "already_present": len(records) - inserted}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conversations", required=True, type=Path)
    parser.add_argument("--allowlist", type=Path,
                        help="JSON array of exact conversation IDs to import")
    parser.add_argument("--db", type=Path, default=Path("data/auren.sqlite"))
    parser.add_argument("--apply", action="store_true",
                        help="Write selected conversations into the private AUREN database")
    args = parser.parse_args()

    if args.apply and not args.allowlist:
        parser.error("--apply requires --allowlist; bulk import without an explicit ID list is disabled")

    conversations = load_export(args.conversations)
    if not args.allowlist:
        preview = []
        for conversation in conversations:
            if isinstance(conversation, dict):
                preview.append({
                    "id": conversation.get("conversation_id") or conversation.get("id"),
                    "title": conversation.get("title") or "(untitled)",
                    "updated_at": conversation.get("update_time")
                })
        print(json.dumps({
            "status": "PREVIEW_ONLY",
            "conversation_count": len(preview),
            "conversations": preview
        }, ensure_ascii=False, indent=2))
        return

    ids = json.loads(args.allowlist.read_text(encoding="utf-8"))
    if not isinstance(ids, list) or not all(isinstance(x, str) and x.strip() for x in ids):
        raise ValueError("allowlist must be a JSON array of non-empty conversation ID strings")
    allowlist = set(ids)
    records, errors, missing = selected_records(conversations, allowlist)
    result = {
        "status": "SELECTED_PREVIEW" if not args.apply else "IMPORTED",
        "selected_count": len(records),
        "selected": [
            {k: r[k] for k in ("conversation_id", "title", "characters", "path_mode", "digest")}
            for r in records
        ],
        "parse_errors": errors,
        "allowlisted_ids_not_found_or_empty": missing
    }
    if args.apply:
        result["database_write"] = import_records(args.db, records)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
