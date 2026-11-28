# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/capabilities/test_cap_introspection_validators.py
"""The SQLite introspection validators refuse what the dialect cannot express."""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

DIALECT = SQLiteDialect(version=(3, 53, 0))

# validator name -> the switch it consults and the kind it accepts
CASES = [
    ("validate_database_info_support", "supports_database_info", "DatabaseInfoQueryStatement"),
    ("validate_table_introspection_support", "supports_table_introspection", "IntrospectionExpression"),
    ("validate_column_introspection_support", "supports_column_introspection", "ColumnInfoQueryStatement"),
    ("validate_index_introspection_support", "supports_index_introspection", "IndexInfoQueryStatement"),
    ("validate_foreign_key_introspection_support", "supports_foreign_key_introspection", "ForeignKeyQueryStatement"),
    ("validate_view_introspection_support", "supports_view_introspection", "IntrospectionExpression"),
    ("validate_trigger_introspection_support", "supports_trigger_introspection", "IntrospectionExpression"),
]


@pytest.mark.parametrize("validator,switch,kind", CASES)
def test_introspection_validator_rejects_when_switch_is_off(monkeypatch, validator, switch, kind):
    """Every validator raises when its capability is absent, and answers True otherwise."""
    monkeypatch.setattr(DIALECT, switch, lambda: False)
    with pytest.raises(UnsupportedFeatureError):
        getattr(DIALECT, validator)(None)


@pytest.mark.parametrize("validator,switch,kind", CASES)
def test_introspection_validator_accepts_when_switch_is_on(validator, switch, kind):
    """The success path answers True, the uniform validator contract."""
    assert getattr(DIALECT, validator)(None) is True
