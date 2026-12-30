# tests/rhosocial/activerecord_test/feature/rules/test_prose.py
"""The shared prose contract, run against the whole core package."""

import importlib
from pathlib import Path

from rhosocial.activerecord.testsuite.feature.rules.contracts.source import (
    prose_offenders,
)
from rhosocial.activerecord.testsuite.feature.rules.contracts.subject import (
    ExpressionSubject,
    Root,
)


def package_root() -> Path:
    """The installed ``rhosocial.activerecord`` package directory."""
    package = importlib.import_module("rhosocial.activerecord")
    for candidate in vars(package).get("__path__", ()):
        path = Path(candidate).resolve()
        if path.is_dir():
            return path
    raise AssertionError("the installed package exposes no directory")


def test_prose_uses_format_only() -> None:
    """Comments and docstrings name the SQL-producing behaviour format."""
    subject = ExpressionSubject(
        label="core",
        roots=(Root("core", package_root(), "rhosocial.activerecord"),),
    )
    offenders = prose_offenders(subject)
    assert not offenders, (
        "core comments and docstrings using a second verb:\n" + "\n".join(offenders)
    )
