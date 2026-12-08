#!/usr/bin/env python3
"""Explicit, loss-aware adapter from AUREN local sync events to the global v1 envelope."""
from __future__ import annotations
import hashlib, json, re, uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from tools.validate_sync_event import validate

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "sync_event.schema.json"
EVENT_TYPES = {"SOURCE_ADDED","CLAIM_CREATED","HYPOTHESIS_UPDATED","EXPERIMENT_RECORDED","RESULT_RECORDED","DECISION_RECORDED","FAILURE_RECORDED","CORRECTION_RECORDED","SUPERSESSION_RECORDED","TASK_STATE_CHANGED","SYNC_RECEIPT","SYNC_FAILURE"}
EPISTEMIC_STATES = {"OBSERVED","CONFIRMED","INFERRED","HYPOTHESIS","UNVERIFIED","REFUTED","SUPERSEDED","NOT_APPLICABLE"}
SYNC_STATES = {"NOT_ATTEMPTED","PENDING","SUCCEEDED_UNVERIFIED","VERIFIED","FAILED","BLOCKED","CONFLICT"}
CLASSIFICATIONS = {"PUBLIC","INTERNAL","PRIVATE","SENSITIVE_RESTRICTED"}
ACTOR_TYPES = {"HUMAN","AGENT","AUTOMATION","SYSTEM"}
SOURCE_KINDS = {"URL","DOI","GITHUB_FILE","COMMIT","CHAT_EVENT","INTERNAL_ID"}

def _timestamp(value: Any, field: str) -> str:
    if not isinstance(value,str) or not value.strip(): raise ValueError(f"{field} must be supplied explicitly")
    try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc: raise ValueError(f"{field} must be an ISO-8601 date-time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError(f"{field} must include a timezone")
    return value

def _uuid(value: Any) -> str:
    if not isinstance(value,str): raise ValueError("event_id must be a string")
    candidate=value[4:] if re.fullmatch(r"evt_[0-9a-fA-F]{32}",value) else value
    try: return str(uuid.UUID(candidate))
    except (ValueError,AttributeError) as exc: raise ValueError("event_id must be a UUID or evt_ plus 32 hexadecimal digits") from exc

def _verify_local_digest(event: dict[str,Any]) -> None:
    body={k:v for k,v in event.items() if k not in {"payload_sha256","lease_token","target_id"}}
    raw=json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    if event.get("payload_sha256") != hashlib.sha256(raw.encode("utf-8")).hexdigest():
        raise ValueError("local event payload_sha256 mismatch")

def adapt_local_event(event: dict[str,Any], *, domain: str, project: str,
    actor_type: str, data_classification: str, epistemic_state: str, sync_state: str,
    payload_repository: str, payload_path: str, event_type_map: dict[str,str],
    occurred_at: str|None=None, actor_id: str|None=None, source_ref_kind: str|None=None,
    decision_state: str|None=None, validation: dict[str,Any]|None=None,
    dependency_refs: list[str]|None=None, idempotency_key: str|None=None,
    correlation_id: str|None=None, supersedes_event_ids: list[str]|None=None) -> dict[str,Any]:
    """Convert only when all semantic mappings and payload location are explicit."""
    if not isinstance(event,dict): raise ValueError("event must be an object")
    _verify_local_digest(event)
    if any(k not in event for k in ("event_id","event_type","recorded_at","payload")):
        raise ValueError("local event is missing required fields")
    if not isinstance(event["payload"],dict): raise ValueError("payload must be an object")
    mapped=event_type_map.get(event["event_type"])
    if mapped not in EVENT_TYPES: raise ValueError("event_type_map must explicitly map this event to a supported global event_type")
    if not isinstance(domain,str) or not domain.strip(): raise ValueError("domain is required")
    if not isinstance(project,str) or not project.strip(): raise ValueError("project is required")
    if actor_type not in ACTOR_TYPES: raise ValueError("actor_type must be explicit and supported")
    if data_classification not in CLASSIFICATIONS: raise ValueError("data_classification must be explicit and supported")
    if epistemic_state not in EPISTEMIC_STATES: raise ValueError("epistemic_state must be explicit and supported")
    if sync_state not in SYNC_STATES: raise ValueError("sync_state must be explicit and supported")
    if not isinstance(payload_repository,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",payload_repository):
        raise ValueError("payload_repository must be owner/repository")
    if not isinstance(payload_path,str) or not payload_path.strip(): raise ValueError("payload_path is required")
    occurred=_timestamp(occurred_at if occurred_at is not None else event.get("event_time"),"occurred_at")
    recorded=_timestamp(event["recorded_at"],"recorded_at")
    refs=[]
    if event.get("source_ref"):
        if source_ref_kind not in SOURCE_KINDS: raise ValueError("source_ref_kind is required when source_ref is present")
        refs.append({"kind":source_ref_kind,"uri_or_id":event["source_ref"]})
    result={"event_id":_uuid(event["event_id"]),"schema_version":"1.0.0",
      "occurred_at":occurred,"recorded_at":recorded,"domain":domain,"project":project,
      "event_type":mapped,"source_ref":refs,"epistemic_state":epistemic_state,
      "sync_state":sync_state,"data_classification":data_classification,
      "actor":{"type":actor_type,**({"id":actor_id} if actor_id is not None else {})},
      "payload_ref":{"repository":payload_repository,"path":payload_path}}
    optional={"decision_state":decision_state,"validation":validation,"dependency_refs":dependency_refs,
      "idempotency_key":idempotency_key,"correlation_id":correlation_id,
      "supersedes_event_ids":supersedes_event_ids}
    result.update({k:v for k,v in optional.items() if v is not None})
    schema=json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors=validate(result,schema)
    if errors: raise ValueError("global sync envelope validation failed: "+"; ".join(errors))
    return result
