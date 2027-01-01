# src/rhosocial/activerecord/backend/dialect/protocols/query/dql_order.py
"""Ordering and row-limiting a SELECT produces.

Whether ORDER BY accepts NULLS FIRST / NULLS LAST, whether FETCH WITH TIES
is spelled out, and whether OFFSET may appear without LIMIT are three
different questions an engine answers separately -- MySQL rejects the last
one, and no engine changes its mind about the first two on their account.
"""

from typing import Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.query_parts.query_parts import NullsOrder, SortDirection

@runtime_checkable
class DqlOrderSupport(Protocol):
    """Ordering and row-limiting switches."""

    def supports_nulls_first_last(self) -> bool:
        """Whether the engine accepts the form ``nulls_first_last``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def default_nulls_order(self, direction: "SortDirection") -> "NullsOrder":
        """The engine's default NULL placement for *direction* when none is stated.

        This is the placement the engine uses on its own; it is not an
        emulation. Callers use it to distinguish "caller asked for the
        engine's default" from "caller asked for the non-default placement".
        """
        ...  # pragma: no cover

    def supports_fetch_with_ties(self) -> bool:
        """Whether the engine accepts the form ``fetch_with_ties``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover

    def supports_offset_without_limit(self) -> bool:
        """Whether the engine accepts the form ``offset_without_limit``.

        Defaults to ``False``.
        """
        ...  # pragma: no cover
