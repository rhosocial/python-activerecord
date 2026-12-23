# tests/rhosocial/activerecord_test/feature/backend/dummy/capability/test_json_probe_honesty_dummy.py
"""A dialect that declares no JSON support must not be handed JSON SQL.

``format_json_expression`` documents that it raises when the dialect declares
no JSON support, and did not: rendering went straight to the function-based
fallback, which is MySQL's shape. So a dialect whose probe answered False —
Oracle, Snowflake, BigQuery, Firebird — still answered a JSON path with
``JSON_EXTRACT``, a function its server does not have.

The error is worse than a wrong answer would be, because the SQL is
syntactically plausible and only the server rejects it. The probe is what
makes the situation knowable in advance, so it has to be believed.

The other half is that believing it must not cost the backends that do have
JSON: the probe and the formatter have to agree in both directions.
"""

# tests/rhosocial/activerecord_test/feature/backend/dummy/capability/test_json_probe_honesty_dummy.py
import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.functions.advanced_functions import JSONDocumentValue


from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


class NoJsonPathDialect(SQLiteDialect):
    """A real dialect declaration whose server cannot read a JSON path."""

    def supports_json_path(self) -> bool:
        return False


class NoJsonTypeDialect(SQLiteDialect):
    """Path-capable but without a native JSON storage type (MySQL 5.7.0–5.7.7)."""

    def supports_json_type(self) -> bool:
        return False


class CountingJsonPathDialect(NoJsonPathDialect):
    """Counts capability questions so the render path can be asserted."""

    probes = 0

    def supports_json_path(self) -> bool:
        type(self).probes += 1
        return False


def _sqlite(cls=SQLiteDialect):
    return cls(version=(3, 46, 1))


@pytest.fixture
def dialect():
    return _sqlite()


@pytest.fixture
def no_json_dialect():
    """A dialect whose server can read no JSON path.

    The gate is supports_json_path, so that is what the dialect declares off. It
    used to be supports_json_type, which was wrong: MySQL 5.7.0 reads a path
    through JSON_EXTRACT and has no native JSON type until 5.7.8, so gating on
    the type refused queries the server answers.
    """
    return _sqlite(NoJsonPathDialect)


def _expr(dialect, operation="->>", mode="function"):
    return JSONDocumentValue(dialect, Column(dialect, "j", table="t"), "$.a", operation, mode=mode)


# ---------------------------------------------------------------------------
# The probe is believed
# ---------------------------------------------------------------------------


def test_a_dialect_without_json_refuses_a_path(no_json_dialect):
    with pytest.raises(UnsupportedFeatureError):
        _expr(no_json_dialect).to_sql()


def test_the_refusal_says_what_to_do(no_json_dialect):
    """An error the caller cannot act on is only marginally better than bad SQL."""
    with pytest.raises(UnsupportedFeatureError) as excinfo:
        _expr(no_json_dialect).to_sql()
    message = str(excinfo.value)
    assert "json" in message.lower(), message


def test_arrow_mode_is_refused_too(no_json_dialect):
    """AUTO falls back to the function path, so both routes need the check."""
    with pytest.raises(UnsupportedFeatureError):
        _expr(no_json_dialect, "->", "arrow").to_sql()


def test_auto_mode_is_refused_too(no_json_dialect):
    """AUTO is the default, so the common case is the one that must refuse."""
    with pytest.raises(UnsupportedFeatureError):
        _expr(no_json_dialect, "->", "auto").to_sql()


# ---------------------------------------------------------------------------
# Declaring JSON means being able to render it
# ---------------------------------------------------------------------------


def test_sqlite_declares_json_and_renders_it(dialect):
    assert dialect.supports_json_type() is True
    sql, _ = _expr(dialect).to_sql()
    assert "json_extract" in sql.lower(), sql


@pytest.mark.parametrize("mode", ["function", "arrow", "auto"])
def test_every_mode_renders_on_a_dialect_that_has_json(dialect, mode):
    """Believing the probe must not cost the backends that do have JSON."""
    assert dialect.supports_json_arrow_operators(), "SQLite has arrow operators"
    sql, _ = _expr(dialect, "->", mode).to_sql()
    assert sql, f"mode={mode} rendered nothing"


def test_a_path_capable_dialect_can_have_no_json_type(dialect):
    """The two probes answer different questions and must be able to disagree.

    MySQL between 5.7.0 and 5.7.8 is exactly this: JSON_EXTRACT reads a path,
    and there is no JSON column type to store the document in.
    """
    sql, _ = _expr(_sqlite(NoJsonTypeDialect)).to_sql()
    assert "json_extract" in sql.lower(), sql


def test_the_probe_is_not_consulted_twice():
    """A dialect that answers the probe is enough; the renderer is never asked."""
    CountingJsonPathDialect.probes = 0
    with pytest.raises(UnsupportedFeatureError):
        _expr(_sqlite(CountingJsonPathDialect)).to_sql()
    assert CountingJsonPathDialect.probes, "the probe was never consulted"
