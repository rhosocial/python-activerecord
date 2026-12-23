# src/rhosocial/activerecord/backend/suggestion/protocols/create_table_layout_suggestion.py
"""CreateTableLayoutSuggestionSupport -- how a backend lays out CREATE TABLE.

A backend answer is a value (frozen dataclass), pure and zero-I/O: it reports
whether indexes and comments can be inlined into a single CREATE TABLE
statement or must be emitted as separate statements. The caller owns the plan.
"""

from typing import Protocol, runtime_checkable

from ..definitions.create_table_layout import (
    CreateTableLayoutRequest,
    CreateTableLayoutSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_CREATE_TABLE_LAYOUT_REQUEST = CreateTableLayoutRequest()

@runtime_checkable
class CreateTableLayoutSuggestionSupport(Protocol):
    """A dialect's preferred CREATE TABLE statement layout."""

    def suggest_create_table_layout(
        self, request: CreateTableLayoutRequest = _DEFAULT_CREATE_TABLE_LAYOUT_REQUEST
    ) -> CreateTableLayoutSuggestion:
        """Return the inline/split layout this backend can render."""
        ...  # pragma: no cover
