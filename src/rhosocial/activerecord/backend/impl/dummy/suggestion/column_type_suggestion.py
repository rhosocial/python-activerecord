# src/rhosocial/activerecord/backend/impl/dummy/suggestion/column_type_suggestion.py
"""Dummy's answer to "which column class does this annotation mean here".

The Python-type -> column-class table itself is data and stays in
``rhosocial.activerecord.backend.impl.dummy.column_type``; this module turns it
into entries, so a key with no class becomes an explicit refusal instead of a
bare ``None``.

The empty half of the answer lives in :mod:`.specific_column_type_suggestion`;
this mixin inherits it so the pair stays one cohesive advice.
"""

from rhosocial.activerecord.backend.suggestion.definitions.column_types import (
    ColumnTypeEntry,
    ColumnTypeRequest,
    ColumnTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    TypeFallback,
    type_property_reports,
)

from .specific_column_type_suggestion import DummySpecificColumnTypeSuggestionMixin

__all__ = ["DummyColumnTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_TYPE_REQUEST = ColumnTypeRequest()

class DummyColumnTypeSuggestionMixin(DummySpecificColumnTypeSuggestionMixin):
    """The dialect-less baseline table, for tests to read."""

    def suggest_column_types(
        self, request: ColumnTypeRequest = _DEFAULT_COLUMN_TYPE_REQUEST
    ) -> ColumnTypeSuggestion:
        # Read lazily: the data table lives in the mixin module, and a
        # module-level import would close a cycle through ``dummy.mixins``.
        from ..column_type import DUMMY_COLUMN_TYPES

        entries = {}
        for python_type, column_class in DUMMY_COLUMN_TYPES.items():
            if column_class is None:
                entries[python_type] = ColumnTypeEntry.refused(
                    (TypeFallback.SUPPLY_DECLARATION, TypeFallback.TEXT_CARRIER),
                    "the dummy dialect has no column class for this annotation; "
                    "supply one with UseColumnType",
                )
            else:
                entries[python_type] = ColumnTypeEntry.valued(column_class)
        reports = type_property_reports(request.requested, request.requested)
        return ColumnTypeSuggestion.from_table(entries, request, reports)
