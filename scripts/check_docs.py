#!/usr/bin/env python3
"""Check the documentation tree without a database or a network.

What it checks
--------------
1. UTF-8: every text file under ``docs/`` decodes as UTF-8.
2. Links: every relative Markdown link resolves. A link that leaves the
   repository root is skipped: sibling-repository links are valid in the full
   organisation checkout, not in a single-repository CI clone.
3. SUMMARY: every link in every ``SUMMARY.md`` resolves, and every page in a
   language tree is registered, except ``README.md``, ``SUMMARY.md`` and the
   ``template/`` tree.
4. Examples: every ``.py`` file under ``docs/`` compiles. Nothing is executed.

Exit status is 1 when an error is found, 0 otherwise. Warnings do not fail
unless ``--strict`` is given.
"""

from __future__ import annotations

import argparse
import re
import sys
import warnings
from pathlib import Path

LINK_RE = re.compile(r"\]\(([^)]+)\)")
TEXT_SUFFIXES = {".md", ".py", ".txt", ".yaml", ".yml", ".toml", ".json", ".cfg", ".ini"}
SKIP_PARTS = {".git", "__pycache__", "node_modules"}
EXTERNAL_RE = re.compile(r"^(https?:|mailto:|tel:|#)")


def repo_root() -> Path:
    """The repository root, two levels above this script."""
    return Path(__file__).resolve().parent.parent


def iter_files(root: Path, suffixes):
    """Yield the files under *root* with one of *suffixes*, skipping caches."""
    if not root.is_dir():
        return
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if any(part in SKIP_PARTS or part.startswith(".venv") for part in path.parts):
            continue
        yield path


def strip_fenced_blocks(text: str):
    """Yield ``(line_number, line)`` with fenced code blocks blanked out."""
    in_fence = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            yield number, ""
            continue
        yield number, "" if in_fence else line


def link_targets(path: Path):
    """Yield ``(line_number, target)`` for every relative Markdown link."""
    text = path.read_text(encoding="utf-8")
    for number, line in strip_fenced_blocks(text):
        for match in LINK_RE.finditer(line):
            raw = match.group(1).strip()
            if EXTERNAL_RE.match(raw):
                continue
            target = raw.split("#", 1)[0].split("?", 1)[0]
            if target:
                yield number, target


def inside_repo(root: Path, path: Path) -> bool:
    """Whether *path* stays inside *root* (symlinks resolved)."""
    try:
        path.resolve().relative_to(root)
        return True
    except ValueError:
        return False


def check_utf8(root: Path, errors):
    """Every documentation text file must be valid UTF-8."""
    for path in iter_files(root / "docs", TEXT_SUFFIXES):
        try:
            path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(
                "{}: invalid UTF-8 ({})".format(path.relative_to(root), exc.reason)
            )


def check_links(root: Path, errors):
    """Every relative Markdown link must resolve, unless it leaves the repo."""
    for path in iter_files(root / "docs", {".md"}):
        for number, target in link_targets(path):
            resolved = path.parent / target
            if resolved.exists():
                continue
            if not inside_repo(root, resolved):
                continue
            errors.append(
                "{}:{}: broken link {}".format(path.relative_to(root), number, target)
            )


def check_summary(root: Path, errors, warnings):
    """SUMMARY links must resolve and language pages must be registered."""
    for summary in (root / "docs").glob("*/SUMMARY.md"):
        language = summary.parent
        linked = set()
        for number, target in link_targets(summary):
            resolved = summary.parent / target
            if resolved.exists():
                linked.add(resolved.resolve())
                continue
            if not inside_repo(root, resolved):
                continue
            errors.append(
                "{}:{}: broken link {}".format(summary.relative_to(root), number, target)
            )
        for page in language.rglob("*.md"):
            if page.name in ("README.md", "SUMMARY.md"):
                continue
            if "template" in page.relative_to(language).parts:
                continue
            if page.resolve() not in linked:
                warnings.append(
                    "{}: not registered in {}".format(
                        page.relative_to(root), summary.relative_to(root)
                    )
                )


def check_examples(root: Path, errors):
    """Every documentation example must compile; it is never executed."""
    for path in iter_files(root / "docs", {".py"}):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            errors.append(
                "{}: does not compile: {}".format(path.relative_to(root), exc.msg)
            )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict", action="store_true", help="treat warnings as errors"
    )
    args = parser.parse_args(argv)
    root = repo_root()
    errors = []
    warnings = []
    check_utf8(root, errors)
    check_links(root, errors)
    check_summary(root, errors, warnings)
    check_examples(root, errors)
    for warning in warnings:
        print("warning: " + warning)
    for error in errors:
        print("error: " + error)
    print("{} error(s), {} warning(s)".format(len(errors), len(warnings)))
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
