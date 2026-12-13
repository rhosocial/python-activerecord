# .claude/skills/user-avoid-raw-sql/scripts/check_raw_sql_boundary.py
"""Check that RawSQL / RawSQLPredicate stay inside their documented boundary.

The two classes are an unsafe escape hatch kept for compatibility. They are
allowed at a short, explicit allowlist (their definitions, their own tests,
the docs that introduce them, the string-parameter overloads, and the package
exports). Everywhere else they are an implementation detail leaking into code.

This script walks source text, finds literal references, and reports the ones
outside the allowlist. It has no third-party dependencies and never imports the
packages it scans, so it works on any checkout, including a fresh worktree.

Exit status is 0 when clean and 1 when out-of-bound references exist, so the
same command can be used locally and in CI.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

PATTERN = re.compile(r"\bRawSQL(?:Predicate)?\b|\bformat_raw_sql(?:_predicate)?\b|\braw_sql\b")

# fnmatch patterns: '*' also spans directories, so these match at any depth.
ALLOWLIST: Tuple[str, ...] = (
    # definitions and the exports that make them importable
    "*/operators.py",
    "*/operators/operators.py",
    "*/expression/__init__.py",
    "*/operators/__init__.py",
    # the formatter and its protocol declaration
    "*/backend/dialect/mixins/expression.py",
    "*/backend/dialect/protocols/query/expression_support.py",
    # compatibility boundary: string overloads for where / having / JOIN on
    "*/query/base.py",
    "*/query/join.py",
    "*/query/async_join.py",
    # tests of the classes themselves, and registry / serialization contracts
    "*/test_operators.py",
    "*/test_registry_contract.py",
    "*/test_expression_registry.py",
    "*/test_serialization_contract.py",
    "*/test_golden_vectors.py",
    "*/test_expression_traversal_dummy2.py",
    "*/test_graph.py",
    # docs that introduce the escape hatch (each must carry a safety warning)
    "*/core.md",
    "*/extending.md",
    "*/format-reference.md",
    "*/cheatsheet.md",
    "*/active_query.md",
    # project rules, local plans, historical notes, and this skill itself
    "code_style.md",
    "*/code_style.md",
    "operation-contracts.md",
    "*/operation-contracts.md",
    "*/architecture.md",
    "CLAUDE.md",
    "AGENTS.md",
    "*/plan/*",
    "*/changelog.d/*",
    "*/golden_vector_support.py",
    "*/named_expression/exceptions.py",
    "*/user-avoid-raw-sql/*",
)

SKIP_DIRS = {
    ".git",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".benchmarks",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    ".worktree",
}

CHEATSHEET: Tuple[Tuple[str, str], ...] = (
    ("where / having string", "FieldProxy predicates, e.g. (User.c.age >= 18)"),
    ("JOIN on string", "typed predicate, e.g. Order.c.user_id == User.c.id"),
    ("COUNT(*) star", "RowCountWildcard via count(dialect, '*')"),
    ("RETURNING *", "AllColumnsWildcard"),
    ("CTE body", "QueryStatement or (sql, params); never Subquery"),
    ("set operation operand", "QueryStatement from query.to_query_expression()"),
    ("DDL TTL / defaults", "a typed storage-option or expression node"),
)


def iter_files(paths: Sequence[str], skips: Iterable[str]) -> Iterable[Tuple[Path, str]]:
    """Yield (path, relative-posix-path) for scannable text files."""
    skip = set(skips) | SKIP_DIRS
    for raw in paths:
        root = Path(raw)
        if root.is_file():
            yield root, root.as_posix()
            continue
        for file in root.rglob("*"):
            if not file.is_file():
                continue
            relative = file.relative_to(root)
            # Skip relative to the scanned root: scanning a worktree whose
            # absolute path contains '.worktree' must not skip its files.
            if any(part in skip or part.startswith(".venv") for part in relative.parts):
                continue
            yield file, relative.as_posix()


def is_allowed(relative: str, extra: Sequence[str]) -> bool:
    """Whether a relative path is inside the documented allowlist."""
    normalized = relative.replace("\\", "/").lstrip("./")
    patterns = tuple(ALLOWLIST) + tuple(extra)
    return any(fnmatch.fnmatch(normalized, pattern) for pattern in patterns)


def scan(paths: Sequence[str], extra: Sequence[str], skips: Iterable[str]) -> List[dict]:
    """Return out-of-bound references as JSON-serializable records."""
    findings: List[dict] = []
    for file, relative in iter_files(paths, skips):
        if is_allowed(relative, extra):
            continue
        try:
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if PATTERN.search(line):
                findings.append(
                    {
                        "path": relative,
                        "line": number,
                        "text": line.strip()[:200],
                    }
                )
    return findings


def print_cheatsheet() -> None:
    """Print typed replacements for the common raw-SQL shapes."""
    print("Typed replacements:")
    for raw, typed in CHEATSHEET:
        print(f"  {raw:<24} -> {typed}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", default=["."], help="files or trees to scan")
    parser.add_argument(
        "--allow", action="append", default=[], metavar="GLOB", help="extra allowlist pattern"
    )
    parser.add_argument(
        "--skip", action="append", default=[], metavar="DIR", help="extra directory name to skip"
    )
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    parser.add_argument(
        "--cheatsheet", action="store_true", help="print typed replacements and exit"
    )
    args = parser.parse_args(argv)

    if args.cheatsheet:
        print_cheatsheet()
        return 0

    findings = scan(args.paths, args.allow, args.skip)
    if args.json:
        print(json.dumps(findings, indent=2, ensure_ascii=False))
    elif findings:
        print(f"Out-of-bound RawSQL references ({len(findings)}):")
        for item in findings:
            print(f"  {item['path']}:{item['line']}: {item['text']}")
    else:
        print("OK: no out-of-bound RawSQL references")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
