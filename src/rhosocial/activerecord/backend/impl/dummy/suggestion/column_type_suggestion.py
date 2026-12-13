# src/rhosocial/activerecord/backend/impl/dummy/suggestion/column_type_suggestion.py
"""Dummy's answer to "which column class does this annotation mean here".

The Python-type -> column-class table itself is data and stays in
``rhosocial.activerecord.backend.impl.dummy.column_type``; this module holds
only the suggestion answer, in the fixed suggestion namespace.

The empty half of the answer lives in :mod:`.specific_column_type_suggestion`;
this mixin inherits it so the pair stays one cohesive advice.
"""
from rhosocial.activerecord.backend.suggestion.definitions import ColumnTypeSuggestion

from .specific_column_type_suggestion import DummySpecificColumnTypeSuggestionMixin

__all__ = ["DummyColumnTypeSuggestionMixin"]


class DummyColumnTypeSuggestionMixin(DummySpecificColumnTypeSuggestionMixin):
    """The dialect-less baseline table, for tests to read."""

    def suggest_column_types(self) -> ColumnTypeSuggestion:
        # Read lazily: the data table lives in the mixin module, and a
        # module-level import would close a cycle through ``dummy.mixins``.
        from ..column_type import DUMMY_COLUMN_TYPES

        return ColumnTypeSuggestion(table=dict(DUMMY_COLUMN_TYPES))
