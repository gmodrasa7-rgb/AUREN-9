#!/usr/bin/env python3
"""Fail-closed static audit for AUREN's repository execution contract.

This verifies that the repository's written contract and CI enforcement remain
present. It does not prove that an external assistant runtime obeys the contract.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PINNED_ACTION = re.compile(
    r"^[ \t]*-[ \t]*uses:[ \t]*[^\s@]+@([0-9a-fA-F]{40})(?:[ \t]+#.*)?$",
    re.MULTILINE,
)
USES_LINE = re.compile(r"^[ \t]*-[ \t]*uses:[ \t]*[^\s]+", re.MULTILINE)

REQUIRED_AGENT_SECTIONS = (
    "## Mandatory execution loop",
    "## Communication constraints",
    "## Evidence and memory",
    "## Completion criteria",
    "## Required outcome metrics",
)
REQUIRED_AGENT_CONCEPTS = (
    "prior failures",
    "inspect the live repository",
    "primary literature",
    "falsification",
    "independently read back",
    "failed attempts",
    "private",
    "sha-256",
    "unknown",
)
REQUIRED_WORKFLOW_COMMANDS = (
    "python -m unittest discover -s tests -v",
    "python -m py_compile",
)


def _write_permission_findings(workflow_text: str) -> list[str]:
    """Reject write scopes in workflow-level or job-level permissions blocks."""
    findings: list[str] = []
    lines = workflow_text.splitlines()
    header = re.compile(r"^(?P<indent> *)permissions:[ \t]*(?P<value>.*)$")
    scope = re.compile(
        r"^[ \t]*[A-Za-z0-9_-]+:[ \t]*['\"]?write(?:-all)?['\"]?[ \t]*(?:#.*)?$",
        re.IGNORECASE,
    )
    for index, line in enumerate(lines):
        match = header.match(line)
        if not match:
            continue
        indent = len(match.group("indent"))
        value = match.group("value").split("#", 1)[0].strip()
        if value:
            if re.search(r"\bwrite(?:-all)?\b", value, re.IGNORECASE):
                findings.append(f"permissions declaration on line {index + 1} grants write access")
            continue
        for child_index in range(index + 1, len(lines)):
            child = lines[child_index]
            if not child.strip() or child.lstrip().startswith("#"):
                continue
            child_indent = len(child) - len(child.lstrip(" "))
            if child_indent <= indent:
                break
            if scope.match(child):
                findings.append(
                    f"permissions scope grants write access on line {child_index + 1}"
                )
    return findings


def _workflow_security_findings(workflow_text: str) -> list[str]:
    findings: list[str] = []
    if not re.search(r"(?m)^[ ]*permissions:[ \\t]*", workflow_text):
        findings.append("workflow must declare explicit permissions")
    findings.extend(_write_permission_findings(workflow_text))
    uses_lines = USES_LINE.findall(workflow_text)
    pinned_lines = PINNED_ACTION.findall(workflow_text)
    if len(uses_lines) != len(pinned_lines):
        findings.append("every GitHub Action uses: reference must be pinned to a full 40-character commit SHA")
    return findings


def audit_text(agent_text: str, workflow_text: str) -> list[str]:
    findings: list[str] = []
    agent_lower = agent_text.lower()
    for section in REQUIRED_AGENT_SECTIONS:
        if section not in agent_text:
            findings.append(f"AGENTS.md missing required section: {section}")
    for concept in REQUIRED_AGENT_CONCEPTS:
        if concept not in agent_lower:
            findings.append(f"AGENTS.md missing required concept: {concept}")

    if not re.search(r"(?m)^permissions:[ \t]*\n[ \t]+contents:[ \t]*read[ \t]*$", workflow_text):
        findings.append("workflow must declare repository contents: read permission")
    findings.extend(_workflow_security_findings(workflow_text))
    for command in REQUIRED_WORKFLOW_COMMANDS:
        if command not in workflow_text:
            findings.append(f"workflow missing required CI command: {command}")
    return findings


def audit_repository(root: Path) -> dict:
    agent_path = root / "AGENTS.md"
    workflow_path = root / ".github" / "workflows" / "tests.yml"
    missing = [str(path.relative_to(root)) for path in (agent_path, workflow_path) if not path.is_file()]
    if missing:
        return {"status": "FAIL", "findings": [f"required file missing: {name}" for name in missing]}
    findings = audit_text(
        agent_path.read_text(encoding="utf-8"),
        workflow_path.read_text(encoding="utf-8"),
    )
    workflow_dir = root / ".github" / "workflows"
    workflow_paths = sorted(
        path for pattern in ("*.yml", "*.yaml") for path in workflow_dir.glob(pattern)
    )
    for path in workflow_paths:
        if path == workflow_path:
            continue
        relative = str(path.relative_to(root))
        for finding in _workflow_security_findings(path.read_text(encoding="utf-8")):
            findings.append(f"{relative}: {finding}")
    return {"status": "PASS" if not findings else "FAIL", "findings": findings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = audit_repository(args.root)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        print(f"AUREN contract audit: {result['status']}")
        for finding in result["findings"]:
            print(f"- {finding}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
