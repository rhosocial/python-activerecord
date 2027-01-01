# .../mixins/dql_order_mixin.py
"""Per-feature mixin for DqlOrderSupport. Members/order/signature mirror the protocol."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.query_parts.query_parts import NullsOrder, SortDirection


class DqlOrderMixin:
    __capability_gate__ = False

    def supports_nulls_first_last(self) -> bool:
            """Whether ``ORDER BY ... NULLS FIRST`` / ``NULLS LAST`` is supported.

            Defaults to False; dialects that accept explicit null ordering
            (PostgreSQL, Oracle, Snowflake, Firebird, ...) override to True.
            """
            return False

    def default_nulls_order(self, direction: "SortDirection") -> "NullsOrder":
            """The engine's default NULL placement for *direction*.

            Default assumes NULL is the smallest value (ASC -> FIRST,
            DESC -> LAST), which matches MySQL/MariaDB/SQLite/SQL Server/
            BigQuery/Firebird 2.0+. Backends with different semantics (e.g.
            PostgreSQL/Oracle/Snowflake: ASC -> LAST, DESC -> FIRST;
            ClickHouse: both LAST) must override.
            """
            from ...expression.query_parts.query_parts import NullsOrder, SortDirection

            direction = SortDirection(direction) if isinstance(direction, str) else direction
            return NullsOrder.LAST if direction == SortDirection.DESC else NullsOrder.FIRST

    def supports_fetch_with_ties(self) -> bool:
            """Whether ``FETCH FIRST n ROWS WITH TIES`` is supported.

            The default mirrors PostgreSQL's version gate (13+). Every other
            backend overrides this with its own real capability.
            """
            return self.version_at_least((13, 0, 0))

    def supports_offset_without_limit(self) -> bool:
            """Whether OFFSET may appear without LIMIT (defaults to False)."""
            return False
