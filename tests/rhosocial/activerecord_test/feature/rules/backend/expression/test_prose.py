# tests/rhosocial/activerecord_test/feature/rules/backend/expression/test_prose.py
"""The shared prose contract, run against core's expression and dialect trees."""

import importlib
from pathlib import Path

from rhosocial.activerecord.testsuite.feature.rules.contracts.source import (
    prose_offenders,
)
from rhosocial.activerecord.testsuite.feature.rules.contracts.subject import (
    ExpressionSubject,
    Root,
)


def test_generic_prose_uses_format_only():
    package = importlib.import_module("rhosocial.activerecord.backend")
    root = next(Path(candidate) for candidate in package.__path__ if Path(candidate).is_dir())
    subject = ExpressionSubject(
        label="core-expression-dialect",
        roots=(
            Root(
                "expression",
                root / "expression",
                "rhosocial.activerecord.backend.expression",
            ),
            Root(
                "dialect",
                root / "dialect",
                "rhosocial.activerecord.backend.dialect",
            ),
        ),
    )

    offenders = prose_offenders(subject)
    assert not offenders, "core prose using a second verb:\n" + "\n".join(offenders)
