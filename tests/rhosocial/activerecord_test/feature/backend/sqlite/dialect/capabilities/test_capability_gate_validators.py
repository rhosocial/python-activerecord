# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/capabilities/test_capability_gate_validators.py
"""The one-check SQLite gate validators, open and closed.

The expression-dialect layer is held to full line and branch coverage, so each
validator's refusing arm needs a caller that reaches it. A probe that depends on
a compile option (FTS5, R-Tree, Geopoly) cannot be forced closed through the real
dialect on every build, so these tests put the call on a stand-in that answers
for itself. ``SQLiteDialect`` supplies the open answer where the build allows it.
"""

from __future__ import annotations

from typing import Callable

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.impl.sqlite.mixins.database_assigned_column import (
    SQLiteDatabaseAssignedColumnMixin,
)
from rhosocial.activerecord.backend.impl.sqlite.mixins.fts5 import SQLiteFTS5Mixin
from rhosocial.activerecord.backend.impl.sqlite.mixins.geopoly import SQLiteGeopolyMixin
from rhosocial.activerecord.backend.impl.sqlite.mixins.reindex import SQLiteReindexMixin
from rhosocial.activerecord.backend.impl.sqlite.mixins.rtree import SQLiteRTreeMixin
from rhosocial.activerecord.backend.impl.sqlite.mixins.transactional_d_d_l import (
    SQLiteTransactionalDDLMixin,
)

pytestmark = [pytest.mark.feature]

VALIDATORS = (
    (SQLiteFTS5Mixin.validate_fts5_gate, "supports_fts5", "FTS5"),
    (SQLiteGeopolyMixin.validate_geopoly_gate, "supports_geopoly", "Geopoly"),
    (SQLiteRTreeMixin.validate_rtree_gate, "supports_rtree", "R-Tree"),
    (SQLiteReindexMixin.validate_reindex_gate, "supports_reindex", "REINDEX"),
    (
        SQLiteTransactionalDDLMixin.validate_transactional_ddl_gate,
        "supports_transactional_ddl",
        "transactional DDL",
    ),
    (
        SQLiteDatabaseAssignedColumnMixin.validate_database_assigned_integer_column_gate,
        "supports_database_assigned_integer_column",
        "database-assigned integer column",
    ),
)


class _Standin:
    """A stand-in whose one probe answers the value it was built with."""

    name = "standin"


def _standin(switch: str, value: bool) -> _Standin:
    probe = _Standin()
    setattr(probe, switch, lambda: value)
    return probe


@pytest.mark.parametrize("validator, switch, label", VALIDATORS)
def test_a_closed_gate_refuses(validator: Callable, switch: str, label: str):
    """The refusing arm names the capability it could not express."""
    with pytest.raises(UnsupportedFeatureError) as raised:
        validator(_standin(switch, False), None)

    assert raised.value.feature_name == label


@pytest.mark.parametrize("validator, switch, label", VALIDATORS)
def test_an_open_gate_accepts(validator: Callable, switch: str, label: str):
    """The accepting arm returns ``True`` and raises nothing."""
    assert validator(_standin(switch, True), None) is True


def test_the_sqlite_dialect_reaches_its_own_plain_gates():
    """SQLite's unconditional answers accept without a build-dependent probe."""
    dialect = SQLiteDialect()

    assert SQLiteReindexMixin.validate_reindex_gate(dialect, None) is True
    assert SQLiteTransactionalDDLMixin.validate_transactional_ddl_gate(dialect, None) is True
    assert (
        SQLiteDatabaseAssignedColumnMixin.validate_database_assigned_integer_column_gate(
            dialect, None
        )
        is True
    )
