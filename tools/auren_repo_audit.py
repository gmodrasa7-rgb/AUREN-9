#!/usr/bin/env python3
"""Deterministic, read-only structural audit for an AUREN repository checkout."""
from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

REQUIRED_FILES = (
    "README.md",
    "core/constitution.md",
    "core/operating_principles.md",
    "database/schema.sql",
    "database/README.md",
    "evaluation/README.md",
    "governance/AG_INITIAL_DEFINITION_v0.1.md",
    "research/README.md",
    "research/DISCOVERY.md",
    "research/ADJUDICATION.md",
    "security/README.md",
    "tools/auren_kb.py",
    "tools/auren_discovery.py",
    ".github/workflows/tests.yml",
)

MARKDOWN_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
PYTHON_TOOL_COMMAND = re.compile(r"\bpython(?:3)?\s+(tools/[A-Za-z0-9_./-]+\.py)\b")
ACTION_USE = re.compile(r"^\s*uses:\s*([^\s#]+)", re.MULTILINE)
PINNED_ACTION = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")
MIGRATION = re.compile(
    r"INSERT\s+OR\s+IGNORE\s+INTO\s+schema_migrations\s*\(\s*version\s*,",
    re.I,
)
MIGRATION_VERSION = re.compile(r"VALUES\s*\(\s*(\d+)\s*,", re.I)


def _heading_slugs(markdown: str) -> set[str]:
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for line in markdown.splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not match:
            continue
        heading = re.sub(r"`([^`]*)`", r"\1", match.group(1))
        heading = re.sub(r"<[^>]+>", "", heading).strip().lower()
        heading = re.sub(r"[^\w\- ]", "", heading, flags=re.UNICODE)
        base = re.sub(r"\s+", "-", heading).strip("-")
        count = counts.get(base, 0)
        counts[base] = count + 1
        slugs.add(base if count == 0 else f"{base}-{count}")
    return slugs


def audit_repository(root: str | Path) -> dict:
    """Return a deterministic structural audit; never writes to the repository."""
    root = Path(root).resolve()
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict] = []

    missing = [rel for rel in REQUIRED_FILES if not (root / rel).is_file()]
    checks.append({
        "id": "required_files",
        "status": "FAIL" if missing else "PASS",
        "count": len(REQUIRED_FILES) - len(missing),
        "missing": missing,
    })
    errors.extend(f"missing required file: {path}" for path in missing)

    py_files = sorted(
        path
        for folder in (root / "tools", root / "tests")
        if folder.exists()
        for path in folder.rglob("*.py")
    )
    syntax_errors = []
    for path in py_files:
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, UnicodeError, SyntaxError) as exc:
            syntax_errors.append({
                "path": path.relative_to(root).as_posix(),
                "error": f"{type(exc).__name__}: {exc}",
            })
    checks.append({
        "id": "python_syntax",
        "status": "FAIL" if syntax_errors else "PASS",
        "count": len(py_files),
        "failures": syntax_errors,
    })
    errors.extend(
        f"python syntax error: {item['path']}: {item['error']}"
        for item in syntax_errors
    )

    markdown_files = sorted(root.rglob("*.md"))
    broken_links: list[dict] = []
    for doc in markdown_files:
        try:
            content = doc.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            broken_links.append({
                "path": doc.relative_to(root).as_posix(),
                "target": "<read-error>",
                "error": str(exc),
            })
            continue
        for match in MARKDOWN_LINK.finditer(content):
            raw = match.group(1).strip()
            destination = (
                raw[1:raw.find(">")]
                if raw.startswith("<") and ">" in raw
                else raw.split()[0]
            )
            parsed = urlsplit(destination)
            if parsed.scheme or parsed.netloc:
                continue
            target_path = unquote(parsed.path)
            target = (
                (doc.parent / target_path).resolve()
                if target_path
                else doc.resolve()
            )
            try:
                target.relative_to(root)
            except ValueError:
                broken_links.append({
                    "path": doc.relative_to(root).as_posix(),
                    "target": destination,
                    "error": "target escapes repository root",
                })
                continue
            if target.is_dir():
                candidates = [target / "README.md", target / "index.md"]
                target = next((p for p in candidates if p.is_file()), target)
            if not target.exists():
                broken_links.append({
                    "path": doc.relative_to(root).as_posix(),
                    "target": destination,
                    "error": "target does not exist",
                })
                continue
            if (
                parsed.fragment
                and target.is_file()
                and target.suffix.lower() == ".md"
            ):
                slug = unquote(parsed.fragment).lower()
                if slug not in _heading_slugs(target.read_text(encoding="utf-8")):
                    broken_links.append({
                        "path": doc.relative_to(root).as_posix(),
                        "target": destination,
                        "error": "heading anchor does not exist",
                    })
    checks.append({
        "id": "markdown_links",
        "status": "FAIL" if broken_links else "PASS",
        "count": len(markdown_files),
        "failures": broken_links,
    })
    errors.extend(
        f"broken markdown link: {item['path']} -> {item['target']} ({item['error']})"
        for item in broken_links
    )

    missing_commands: list[dict] = []
    for doc in markdown_files:
        try:
            content = doc.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        for command in PYTHON_TOOL_COMMAND.findall(content):
            if not (root / command).is_file():
                missing_commands.append({
                    "path": doc.relative_to(root).as_posix(),
                    "command": command,
                })
    checks.append({
        "id": "documented_tool_paths",
        "status": "FAIL" if missing_commands else "PASS",
        "count": len(markdown_files),
        "failures": missing_commands,
    })
    errors.extend(
        f"documented tool path missing: {item['path']} -> {item['command']}"
        for item in missing_commands
    )

    schema_path = root / "database/schema.sql"
    versions: list[int] = []
    if schema_path.is_file():
        sql = schema_path.read_text(encoding="utf-8")
        for match in MIGRATION.finditer(sql):
            version_match = MIGRATION_VERSION.search(sql[match.end():])
            if version_match:
                versions.append(int(version_match.group(1)))
    migration_problem = bool(versions) and (
        len(versions) != len(set(versions))
        or sorted(versions) != list(range(1, max(versions) + 1))
    )
    if not versions:
        warnings.append("no schema migration version records detected")
    checks.append({
        "id": "schema_migrations",
        "status": "FAIL" if migration_problem else ("WARN" if not versions else "PASS"),
        "versions": versions,
    })
    if migration_problem:
        errors.append(
            f"schema migration versions are duplicated or non-contiguous: {versions}"
        )

    workflow_path = root / ".github/workflows/tests.yml"
    workflow = (
        workflow_path.read_text(encoding="utf-8")
        if workflow_path.is_file()
        else ""
    )
    required_ci = (
        "python -m compileall -q tools tests",
        "python -m compileall -q evaluation",
        "python tools/auren_repo_audit.py",
        "python -m unittest discover -s tests -v",
        "python evaluation/run_community_retrieval_benchmark.py",
    )
    missing_ci = [command for command in required_ci if command not in workflow]
    checks.append({
        "id": "ci_coverage",
        "status": "FAIL" if missing_ci else "PASS",
        "required": list(required_ci),
        "missing": missing_ci,
    })
    errors.extend(
        f"CI workflow missing required check: {command}"
        for command in missing_ci
    )

    action_refs = ACTION_USE.findall(workflow)
    unpinned_actions = [
        ref for ref in action_refs
        if not ref.startswith("./") and not PINNED_ACTION.fullmatch(ref)
    ]
    checks.append({
        "id": "action_pinning",
        "status": "FAIL" if unpinned_actions else ("WARN" if not action_refs else "PASS"),
        "actions": action_refs,
        "unpinned": unpinned_actions,
    })
    errors.extend(
        f"GitHub Action is not pinned to a full 40-character commit SHA: {ref}"
        for ref in unpinned_actions
    )

    return {
        "audit_version": "0.1",
        "root": str(root),
        "status": "FAIL" if errors else ("WARN" if warnings else "PASS"),
        "summary": {
            "checks": len(checks),
            "passed": sum(check["status"] == "PASS" for check in checks),
            "failed": sum(check["status"] == "FAIL" for check in checks),
            "warnings": len(warnings),
            "python_files": len(py_files),
            "markdown_files": len(markdown_files),
        },
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "limitations": [
            "Read-only structural audit; it does not assess scientific truth, source independence, runtime behavior, security, or model capability.",
            "External URLs are not fetched; only repository-local Markdown paths and Markdown heading anchors are checked.",
            "A passing audit is not proof of completeness, correctness, or production readiness.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="repository root",
    )
    args = parser.parse_args(argv)
    result = audit_repository(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
