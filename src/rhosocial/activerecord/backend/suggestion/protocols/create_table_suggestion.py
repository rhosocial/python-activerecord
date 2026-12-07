# src/rhosocial/activerecord/backend/suggestion/protocols/create_table_suggestion.py
"""CreateTableSuggestionSupport protocol.

One decision point: how does this backend spell CREATE TABLE for a declaration?
The dialect answers whether it can inline the whole declaration in one statement
and whether its DDL is transactional, then returns the statement chain. A backend
either implements this protocol or it does not; there is no third state.
"""

from typing import Protocol, runtime_checkable

from ..definitions import CreateTableRequest, CreateTableSuggestion


@runtime_checkable
class CreateTableSuggestionSupport(Protocol):
    """The dialect's suggested statement chain for a CREATE TABLE declaration."""

    def suggest_create_table(self, request: "CreateTableRequest") -> CreateTableSuggestion:
        """Answer with a statement chain and the inline/transactional facts."""
        ...  # pragma: no cover
