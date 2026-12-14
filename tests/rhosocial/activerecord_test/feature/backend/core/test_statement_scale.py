# tests/rhosocial/activerecord_test/feature/backend/core/test_statement_scale.py
"""The execution-boundary advisory: warn, never refuse, never silently skip.

The expression layer never renders SQL, so scale is only knowable here. These
tests pin what the advisory does with each situation the boundary can see,
using doubles: a backend whose dialect declares scales, and one that declares
nothing at all.
"""

import contextlib
import warnings

import pytest

from rhosocial.activerecord.backend.base.statement_scale import warn_statement_scale
from rhosocial.activerecord.backend.suggestion import BatchLimitsSuggestion
from rhosocial.activerecord.backend.suggestion.protocols import (
    BatchLimitsSuggestionSupport,
)
from rhosocial.activerecord.backend.warnings import StatementScaleWarning


class _LimitsDialect:
    """A dialect that declares both scales, and records nothing."""

    def __init__(self, answer):
        self._answer = answer

    def suggest_batch_limits(self, request=None):
        return self._answer


class _PlainDialect:
    """A dialect without the protocol at all (structural absence)."""


class _Backend:
    def __init__(self, dialect):
        self.dialect = dialect


LIMITS = BatchLimitsSuggestion(max_parameters=100, max_sql_length=200)


def test_parameter_oversize_warns():
    backend = _Backend(_LimitsDialect(LIMITS))
    with pytest.warns(StatementScaleWarning, match="101 bound parameter"):
        warn_statement_scale(backend, "SELECT 1", 101)


def test_sql_length_oversize_warns():
    backend = _Backend(_LimitsDialect(LIMITS))
    with pytest.warns(StatementScaleWarning, match="201 character"):
        warn_statement_scale(backend, "x" * 201, 0)


def test_both_dimensions_reported_in_one_warning():
    """One message naming both facts, not two messages."""
    backend = _Backend(_LimitsDialect(LIMITS))
    with pytest.warns(StatementScaleWarning) as caught:
        warn_statement_scale(backend, "x" * 201, 101)
    assert len(caught) == 1
    message = str(caught[0].message)
    assert "101 bound parameter" in message and "201 character" in message
    assert "advice, not a refusal" in message


def test_within_declared_scales_is_silent():
    backend = _Backend(_LimitsDialect(LIMITS))
    with _no_warnings():
        warn_statement_scale(backend, "SELECT 1", 100)
        warn_statement_scale(backend, "x" * 200, 0)


def test_undeclared_dimensions_never_warn():
    """None means not statically stateable -- nothing to warn against."""
    backend = _Backend(_LimitsDialect(BatchLimitsSuggestion()))
    with _no_warnings():
        warn_statement_scale(backend, "x" * 100000, 100000)


def test_structurally_absent_protocol_is_silent():
    backend = _Backend(_PlainDialect())
    with _no_warnings():
        warn_statement_scale(backend, "x" * 100000, 100000)
    assert not isinstance(_PlainDialect(), BatchLimitsSuggestionSupport)


def test_a_backend_without_a_dialect_is_silent():
    with _no_warnings():
        warn_statement_scale(object(), "x" * 10, 10)


@contextlib.contextmanager
def _no_warnings():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        yield
    assert not caught, f"unexpected warning(s): {[str(w.message) for w in caught]}"
