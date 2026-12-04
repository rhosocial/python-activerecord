# tests/rhosocial/activerecord_test/feature/rules/backend/conftest.py
"""The subject for the generic layer's namespace rules.

Core is one side of the split: it owns the shared expression vocabulary and
names no implementation. Three fields say everything the rules need, and none of
them names a backend:

``prefix = None``
    There is no owner to write in front of a class, so the naming claim does not
    apply here. It is skipped as not applicable rather than satisfied by a list of
    names to avoid -- recognising "this name looks like some backend's" would
    require the knowledge this side is defined not to have.
``excluded_dirs = ("impl",)``
    ``impl`` is the extension point where concrete implementations are
    contributed. It is not part of the generic vocabulary, so the rules do not
    scan it; the packages there are described by whoever tests them.
``open_package_root = backend/impl``
    The umbrella every distribution contributes into must stay a namespace
    package, or a backend installed elsewhere becomes invisible.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from rhosocial.activerecord.testsuite.feature.rules.contracts.subject import (
    ExpressionSubject,
    Root,
)
from rhosocial.activerecord.testsuite.feature.rules.contracts.suggestion import (
    SuggestionSubject,
)


def backend_root() -> Path:
    """The installed generic ``backend`` package directory."""
    package = importlib.import_module("rhosocial.activerecord.backend")
    for candidate in vars(package).get("__path__", ()):
        path = Path(candidate).resolve()
        if path.is_dir():
            return path
    raise AssertionError("the installed backend package exposes no directory")


@pytest.fixture
def subject() -> ExpressionSubject:
    """Core's generic layer, described without naming any implementation."""
    root = backend_root()
    return ExpressionSubject(
        label="core",
        roots=(Root("core", root, "rhosocial.activerecord.backend"),),
        excluded_dirs=("impl",),
        open_package_root=root / "impl",
    )


#: Known violations, keyed by rule. A new offender fails; a fixed one must be
#: removed from this mapping, so the score cannot change silently.
CORE_SUGGESTION_BASELINE = {
    "SUG-01": frozenset(
        {
            "functions.py::state=actions",
            "general.py::state=actions",
            "general_suggestions.py::state=actions",
        }
    ),
    "SUG-02": frozenset(
        {
            "base/derivation.py::no-protocol",
        }
    ),
    "SUG-03": frozenset(),
    "SUG-04": frozenset(
        {
            "DataTypeSuggestionSupport::suggest_substitute_types",
            "IndexSuggestionSupport::suggest_create_index_statement",
            "IndexSuggestionSupport::suggest_drop_index_statement",
            "IntrospectionSuggestionSupport::suggest_introspection_scopes",
            "JSONSuggestionSupport::suggest_json_access_operator",
            "StringConcatenationSuggestionSupport::suggest_concatenation_function",
            "UpsertSuggestionSupport::suggest_upsert_syntax_type",
        }
    ),
    "SUG-07": frozenset(
        {
            "FunctionSuggestion::missing-published+verdict",
            "IndexTypeSuggestion::missing-published+verdict",
            "IntrospectionScopeSuggestion::missing-published+verdict",
        }
    ),
    "SUG-08": frozenset(),
}


@pytest.fixture
def suggestion_subject() -> SuggestionSubject:
    """Core's own suggestion trees, plus the resolver that may report skips."""
    root = backend_root().parent
    return SuggestionSubject(
        label="core",
        roots=(Root("core", root, "rhosocial.activerecord"),),
        resolution_dirs=("migration",),
        consumer_facades=(
            "migration/context.py",
            "backend/base/type_adaption.py",
        ),
    )


@pytest.fixture
def suggestion_baseline():
    """Core's pinned suggestion-shape violations."""
    return CORE_SUGGESTION_BASELINE

