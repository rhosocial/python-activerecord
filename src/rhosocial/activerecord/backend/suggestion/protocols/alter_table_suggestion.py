# src/rhosocial/activerecord/backend/suggestion/protocols/alter_table_suggestion.py
"""AlterTableSuggestionSupport protocol.

One decision point: how does this backend transform a table from one declaration
into another?  The dialect answers with an ordered step plan (the consumer
materialises the statements from the declarations it holds), with a ready
statement chain, or with an explicit refusal naming the route it recommends.
A backend either implements this protocol or it does not; there is no third
state.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterTableRequest, AlterTableSuggestion


@runtime_checkable
class AlterTableSuggestionSupport(Protocol):
    """Answers how to spell ALTER TABLE for a declaration change."""

    def suggest_alter_table(self, request: "AlterTableRequest") -> AlterTableSuggestion:
        """Answer with an ordered plan, a statement chain, or a refusal."""
        ...  # pragma: no cover


__all__ = ["AlterTableSuggestionSupport"]
