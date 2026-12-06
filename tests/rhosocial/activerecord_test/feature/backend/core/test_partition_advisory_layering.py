# tests/rhosocial/activerecord_test/feature/backend/core/test_partition_advisory_layering.py
"""The advisory's caller-side contract, and the layering rule it must keep.

Two things are fixed here. The advisory itself is asserted over a request
value and a WHERE double -- no model class, no fixture, no database, because
the facts it needs are the ones a caller can state. And the layering axiom is
asserted as source text: the backend layer must not know the model layer
exists, so the advisory module carries no model vocabulary at all beyond the
one deprecated branch that is scheduled for removal.
"""

import ast
from pathlib import Path

import pytest

from rhosocial.activerecord.backend.base.partition_pruning import (
    advise_partition_pruning,
)
from rhosocial.activerecord.backend.expression import Column, ComparisonPredicate, Parameter
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.suggestion.definitions import (
    ConstraintKind,
    PartitionPruningRequest,
    PartitionPruningSuggestion,
    PartitionStrategy,
    PruningVerdict,
)

#: From tests/rhosocial/activerecord_test/feature/backend/core/<this file> the
#: worktree root is six levels up; the layering scan reads the sources from there.
SRC = Path(__file__).resolve().parents[6] / "src" / "rhosocial" / "activerecord"
ADVISORY_MODULE = SRC / "backend" / "base" / "partition_pruning.py"
OPERATIONS_MODULE = SRC / "backend" / "base" / "operations.py"

_DIALECT = DummyDialect()


class _NotUsed:
    """A dialect double that answers not-used, with a route to take."""

    def supports_table_partitioning(self):
        return True

    def supports_automatic_partitioning(self):
        return False

    def suggest_partition_pruning(self, request):
        return PartitionPruningSuggestion(
            verdict=PruningVerdict.NOT_USED,
            alternatives=("supply_range",),
        )


class _RecordingDialect:
    """Records the request it was asked with, and answers not-used."""

    def __init__(self):
        self.requests = []

    def supports_table_partitioning(self):
        return True

    def supports_automatic_partitioning(self):
        return False

    def suggest_partition_pruning(self, request):
        self.requests.append(request)
        return PartitionPruningSuggestion(
            verdict=PruningVerdict.NOT_USED,
            alternatives=("supply_range",),
        )


class _Unknown:
    def supports_table_partitioning(self):
        return True

    def supports_automatic_partitioning(self):
        return False

    def suggest_partition_pruning(self, request):
        return PartitionPruningSuggestion(verdict=PruningVerdict.UNKNOWN)


class _Used:
    def supports_table_partitioning(self):
        return True

    def supports_automatic_partitioning(self):
        return False

    def suggest_partition_pruning(self, request):
        return PartitionPruningSuggestion(verdict=PruningVerdict.USED)


class _Backend:
    def __init__(self, dialect):
        self.dialect = dialect


def _where(column: str, value):
    """A typed equality predicate naming one column, as the engine would build it."""
    return ComparisonPredicate(_DIALECT, "=", Column(_DIALECT, column), Parameter(_DIALECT, value))


def _ranged_where(column: str):
    """A typed range predicate on the column."""
    return ComparisonPredicate(
        _DIALECT, ">=", Column(_DIALECT, column), Parameter(_DIALECT, "2026-01-01")
    )


def _declaration(**overrides):
    """The declaration half, as the model layer would state it."""
    facts = dict(
        key_columns=("created_day",),
        strategy=PartitionStrategy.RANGE,
        subpartition=False,
        required_filter=False,
    )
    facts.update(overrides)
    return PartitionPruningRequest(**facts)


class TestAdvisoryOverFacts:
    """No model fixture: a request value and a where tree are the whole input."""

    def test_a_declarative_question_is_asked_with_its_statement_facts(self):
        dialect = _RecordingDialect()
        answer = advise_partition_pruning(_Backend(dialect), _declaration(), _where("id", 1))
        assert answer.verdict is PruningVerdict.NOT_USED
        (request,) = dialect.requests
        # The declaration half travelled untouched...
        assert request.key_columns == ("created_day",)
        assert request.strategy is PartitionStrategy.RANGE
        assert request.required_filter is False
        # ...and the statement half was filled in from the WHERE tree.
        assert request.constrained == ()
        assert dict(request.constraint_kinds) == {}

    def test_the_statement_facts_name_the_constrained_key(self):
        dialect = _RecordingDialect()
        advise_partition_pruning(_Backend(dialect), _declaration(), _ranged_where("created_day"))
        (request,) = dialect.requests
        assert request.constrained == ("created_day",)
        assert request.constraint_kinds["created_day"] is ConstraintKind.RANGE

    def test_the_callers_request_is_never_modified(self):
        declaration = _declaration()
        advise_partition_pruning(_Backend(_NotUsed()), declaration, _where("id", 1))
        assert declaration.constrained == ()
        assert dict(declaration.constraint_kinds) == {}

    def test_no_partition_keys_asks_nothing(self):
        dialect = _RecordingDialect()
        answer = advise_partition_pruning(
            _Backend(dialect), _declaration(key_columns=()), _where("id", 1)
        )
        assert answer is None
        assert dialect.requests == []

    def test_an_unpartitioned_dialect_asks_nothing(self):
        class _Unsupported:
            def supports_table_partitioning(self):
                return False

            def supports_automatic_partitioning(self):
                return False

        dialect = _RecordingDialect()
        dialect.supports_table_partitioning = lambda: False
        dialect.supports_automatic_partitioning = lambda: False
        answer = advise_partition_pruning(_Backend(dialect), _declaration(), _where("id", 1))
        assert answer is None
        assert dialect.requests == []

    def test_a_structurally_absent_protocol_is_not_an_error(self):
        dialect = DummyDialect()
        answer = advise_partition_pruning(_Backend(dialect), _declaration(), _where("id", 1))
        assert answer is None

    def test_a_where_less_statement_constrains_nothing(self):
        dialect = _RecordingDialect()
        advise_partition_pruning(_Backend(dialect), _declaration(), None)
        (request,) = dialect.requests
        assert request.constrained == ()
        assert dict(request.constraint_kinds) == {}


class TestDeprecatedModelSpelling:
    """One development cycle of forwarding, and it says so."""

    class _Model:
        @classmethod
        def partition_request(cls):
            return _declaration()

        @classmethod
        def table_name(cls):
            return "events"

    def test_a_model_is_recognised_and_its_declaration_is_read(self):
        with pytest.warns(DeprecationWarning):
            answer = advise_partition_pruning(self._Model(), _where("id", 1), _Backend(_NotUsed()))
        assert answer.verdict is PruningVerdict.NOT_USED


class TestLayering:
    """The axiom, asserted as source text rather than as an intention."""

    def _tree(self):
        return ast.parse(ADVISORY_MODULE.read_text(encoding="utf-8"))

    def test_the_advisory_module_names_no_model_concept(self):
        forbidden = {"model", "partition_key_columns", "table_partition", "table_options"}
        tree = self._tree()
        offenders = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in forbidden:
                offenders.add(node.id)
            if isinstance(node, ast.Attribute) and node.attr in forbidden:
                offenders.add(node.attr)
        # The one exception is the deprecated branch, spelled by its own name.
        assert offenders <= {"model"}, "the advisory module speaks model vocabulary: %s" % sorted(
            offenders
        )

    def test_the_advisory_module_imports_no_warning_vocabulary(self):
        """Answers are worded by the caller; the backend words nothing.

        The standard-library ``warnings`` is allowed -- the one deprecated
        branch still says so -- but the advisory must not import the warning
        vocabulary from the backend: raising a ``PartitionPruningWarning`` is
        the caller's job.
        """
        tree = self._tree()
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
        assert "..warnings" not in imported and "warnings" not in imported - {"warnings"}
        assert not any(
            name.startswith("rhosocial") and name.endswith("warnings") for name in imported
        )

    def test_the_operations_mixin_no_longer_advises(self):
        """The write path asks from the model layer, not from inside the backend."""
        source = OPERATIONS_MODULE.read_text(encoding="utf-8")
        assert "advise_from_options" not in source
        assert "partition_pruning" not in source
