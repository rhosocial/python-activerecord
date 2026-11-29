# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/capabilities/test_cap_introspection_validators.py
"""The one-check validators are exercised with real expression instances."""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements.ddl_truncate import TruncateStatement
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

DIALECT = SQLiteDialect(version=(3, 53, 0))
TABLE = Table(DIALECT, "users")


def test_truncate_validators_refuse_real_statements():
    """SQLite has no TRUNCATE; each validator refuses a real statement by name."""
    plain = TruncateStatement(DIALECT, TABLE)
    with pytest.raises(UnsupportedFeatureError):
        DIALECT.validate_truncate_support(plain)

    with_restart = TruncateStatement(DIALECT, TABLE, restart_identity=True)
    with pytest.raises(UnsupportedFeatureError):
        DIALECT.validate_truncate_identity(with_restart)

    with_cascade = TruncateStatement(DIALECT, TABLE, cascade=True)
    with pytest.raises(UnsupportedFeatureError):
        DIALECT.validate_truncate_cascade(with_cascade)

    with_restrict = TruncateStatement(DIALECT, TABLE, restrict=True)
    with pytest.raises(UnsupportedFeatureError):
        DIALECT.validate_truncate_restrict(with_restrict)
