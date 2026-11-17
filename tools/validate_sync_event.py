#!/usr/bin/env python3
"""Dependency-free validator for the AUREN sync-event JSON Schema subset."""
import argparse
import json
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path


def _type_matches(value, expected):
    checks = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "null": lambda v: v is None,
    }
    return checks[expected](value)


def _format_error(value, fmt):
    if fmt == "uuid":
        try:
            parsed = uuid.UUID(value)
            return None if str(parsed) == value.lower() else "must be a canonical UUID"
        except (ValueError, AttributeError, TypeError):
            return "must be a valid UUID"
    if fmt == "date-time":
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                return "must include a timezone offset"
            return None
        except (ValueError, AttributeError, TypeError):
            return "must be an RFC3339-compatible date-time"
    return None


def validate(instance, schema, path="$"):
    errors = []
    expected = schema.get("type")
    if expected and not _type_matches(instance, expected):
        return [f"{path}: expected {expected}, got {type(instance).__name__}"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']!r}")

    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            errors.append(f"{path}: shorter than minLength")
        if len(instance) > schema.get("maxLength", float("inf")):
            errors.append(f"{path}: longer than maxLength")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: does not match required pattern")
        if "format" in schema:
            issue = _format_error(instance, schema["format"])
            if issue:
                errors.append(f"{path}: {issue}")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}.{key}: required property missing")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in instance.keys() - properties.keys():
                errors.append(f"{path}.{key}: additional property not allowed")
        for key, subschema in properties.items():
            if key in instance:
                errors.extend(validate(instance[key], subschema, f"{path}.{key}"))

    if isinstance(instance, list):
        item_schema = schema.get("items")
        if item_schema:
            for index, item in enumerate(instance):
                errors.extend(validate(item, item_schema, f"{path}[{index}]"))
        if schema.get("uniqueItems") and len(instance) != len(_json_unique(instance)):
            errors.append(f"{path}: items must be unique")

    for index, subschema in enumerate(schema.get("allOf", [])):
        errors.extend(validate(instance, subschema, f"{path}.allOf[{index}]"))

    conditional = schema.get("if")
    if conditional is not None and _matches(instance, conditional):
        errors.extend(validate(instance, schema.get("then", {}), f"{path}.then"))

    return errors


def _json_unique(items):
    seen = set()
    unique = []
    for item in items:
        marker = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if marker not in seen:
            seen.add(marker)
            unique.append(item)
    return unique


def _matches(instance, schema):
    # The repository schema uses this for a simple object-property const guard.
    if "required" in schema and (not isinstance(instance, dict) or
                                 any(key not in instance for key in schema["required"])):
        return False
    if not isinstance(instance, dict):
        return False
    for key, subschema in schema.get("properties", {}).items():
        if key in instance:
            if "const" in subschema and instance[key] != subschema["const"]:
                return False
            if "enum" in subschema and instance[key] not in subschema["enum"]:
                return False
    return True


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", default="schemas/sync_event.schema.json")
    parser.add_argument("--event", required=True, help="Path to one event JSON document")
    args = parser.parse_args(argv)
    try:
        schema = load_json(args.schema)
        event = load_json(args.event)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    errors = validate(event, schema)
    if errors:
        print(json.dumps({"valid": False, "error_count": len(errors), "errors": errors},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"valid": True, "error_count": 0}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
