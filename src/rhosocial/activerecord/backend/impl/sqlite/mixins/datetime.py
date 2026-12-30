# src/rhosocial/activerecord/backend/impl/sqlite/mixins/datetime.py
"""
SQLite-specific Datetime implementation.

This module provides the SQLiteDateTimeMixin class.
"""

from typing import Tuple, TYPE_CHECKING
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.bases import AliasableMixin
from rhosocial.activerecord.backend.textscan import is_identifier

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression import bases
    from rhosocial.activerecord.backend.expression.functions import CollateFunction


class SQLiteDateTimeMixin:
    """SQLite-specific date/time expression formatting."""
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    _DATETIME_EXTRACT_FORMATS = {
        "year": "%Y",
        "month": "%m",
        "week": "%W",
        "day": "%d",
        "hour": "%H",
        "minute": "%M",
        "second": "%S",
        "dow": "%w",
        "doy": "%j",
    }

    _DATETIME_TRUNC_FORMATS = {
        "hour": "%Y-%m-%d %H:00:00",
        "minute": "%Y-%m-%d %H:%M:00",
        "second": "%Y-%m-%d %H:%M:%S",
    }

    def apply_alias(self, sql: str, params: tuple, expr) -> Tuple[str, tuple]:
        """Append ``AS alias`` when the expression carries an alias."""
        if isinstance(expr, AliasableMixin) and expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, params

    def format_extract_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format datetime field extraction for SQLite."""
        source_sql, source_params = expr.source.to_sql()
        field = expr.field.value
        fmt = self._DATETIME_EXTRACT_FORMATS.get(field)
        if fmt is None:
            raise UnsupportedFeatureError(self.name, f"EXTRACT({field})")
        sql = f"CAST(strftime('{fmt}', {source_sql}) AS INTEGER)"
        return self.apply_alias(sql, source_params, expr)

    def format_date_part_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format date_part using SQLite strftime."""
        return self.format_extract_expression(expr)

    def format_date_trunc_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format date_trunc using SQLite datetime/strftime functions."""
        source_sql, source_params = expr.source.to_sql()
        field = expr.field.value
        if field in {"year", "month", "day"}:
            sql = f"datetime({source_sql}, 'start of {field}')"
        elif field in self._DATETIME_TRUNC_FORMATS:
            fmt = self._DATETIME_TRUNC_FORMATS[field]
            sql = f"strftime('{fmt}', {source_sql})"
        else:
            raise UnsupportedFeatureError(self.name, f"DATE_TRUNC({field})")
        return self.apply_alias(sql, source_params, expr)

    def format_interval_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """SQLite has no standalone interval literal."""
        raise UnsupportedFeatureError(
            self.name,
            "standalone INTERVAL literal",
            "Use date_add/date_sub so SQLite can format the interval as a datetime modifier.",
        )

    @staticmethod
    def _format_sqlite_interval_modifier(expr, sign: str) -> str:
        value = expr.value * 7 if expr.unit.value == "week" else expr.value
        unit = "day" if expr.unit.value == "week" else expr.unit.value
        return f"{sign}{value:g} {unit}"

    def format_datetime_add_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format datetime interval addition using SQLite modifiers."""
        source_sql, source_params = expr.source.to_sql()
        modifier = self._format_sqlite_interval_modifier(expr.interval, "+")
        sql = f"datetime({source_sql}, {self.p()})"
        return self.apply_alias(sql, source_params + (modifier,), expr)

    def format_datetime_subtract_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format datetime interval subtraction using SQLite modifiers."""
        source_sql, source_params = expr.source.to_sql()
        modifier = self._format_sqlite_interval_modifier(expr.interval, "-")
        sql = f"datetime({source_sql}, {self.p()})"
        return self.apply_alias(sql, source_params + (modifier,), expr)

    def format_datetime_diff_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format datetime difference using SQLite julianday."""
        start_sql, start_params = expr.start.to_sql()
        end_sql, end_params = expr.end.to_sql()
        field = expr.unit.value
        multipliers = {
            "day": "1",
            "hour": "24",
            "minute": "1440",
            "second": "86400",
        }
        multiplier = multipliers.get(field)
        if multiplier is None:
            raise UnsupportedFeatureError(self.name, f"date_diff({field})")
        base_sql = f"(julianday({end_sql}) - julianday({start_sql}))"
        sql = base_sql if multiplier == "1" else f"({base_sql} * {multiplier})"
        return self.apply_alias(sql, start_params + end_params, expr)

    def format_seconds_between_expression(self, expr: "bases.BaseExpression") -> Tuple[str, Tuple]:
        """Format signed seconds between two instants using SQLite julianday.

        ``julianday`` is a real number, so the difference keeps the sub-second
        part that ``strftime('%s', ...)`` drops. Dates before 1970 are below
        the julianday origin too, so the negative direction needs no special
        case: ``end`` before ``start`` simply subtracts to a negative number.

        The formatting writes ``end`` first, so its parameters are collected
        first as well -- bind order follows the SQL, not the constructor's
        argument order.
        """
        start_sql, start_params = expr.start.to_sql()
        end_sql, end_params = expr.end.to_sql()
        sql = f"((julianday({end_sql}) - julianday({start_sql})) * 86400.0)"
        return self.apply_alias(sql, end_params + start_params, expr)

    def supports_collate_expression(self) -> bool:
        """SQLite supports expression-level COLLATE."""
        return True

    def validate_collation_name(self, expr: "CollateFunction") -> bool:
        """One check: SQLite rejects schema-qualified and non-identifier names."""
        if expr.schema is not None:
            raise UnsupportedFeatureError(self.name, "schema-qualified COLLATE")
        if not is_identifier(expr.collation_name):
            raise ValueError(f"Unsupported SQLite collation: {expr.collation_name!r}")
        return True

    def format_collation_name(self, expr: "CollateFunction") -> str:
        """Spell the SQLite collation name as written."""
        return expr.collation_name


# =============================================================================
# SQLiteDDLColumnMixin — column constraint and column definition formatting
# =============================================================================

