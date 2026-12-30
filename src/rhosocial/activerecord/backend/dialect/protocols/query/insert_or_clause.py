# src/rhosocial/activerecord/backend/dialect/protocols/query/insert_or_clause.py
"""InsertOrClauseSupport protocol.

The two ``INSERT`` modifiers the core statement node declares are
``or_replace`` and ``or_ignore``. They are *spellings of a semantic*: "insert,
but replace an existing row" and "insert, but ignore a conflicting row".

A dialect that cannot spell one of them has no way to honour the request by
formatting a plain ``INSERT`` -- that would silently change the statement's
meaning. Such a dialect therefore declares ``False`` here and the formatter
refuses the statement instead of emitting it. A dialect that can spell it
declares ``True`` and formats its own form.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class InsertOrClauseSupport(Protocol):
    """Protocol for the ``INSERT OR REPLACE`` / ``INSERT OR IGNORE`` spellings."""

    __capability_group__ = "insert_or_clause"

    def supports_insert_or_ignore(self) -> bool:
        """Whether ``INSERT OR IGNORE`` can be spelled by this dialect."""
        ...  # pragma: no cover

    def supports_insert_or_replace(self) -> bool:
        """Whether ``INSERT OR REPLACE`` can be spelled by this dialect."""
        ...  # pragma: no cover
