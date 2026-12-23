# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/substitute_type_suggestion.py
"""SQLite's substitute-type table: core concepts the storage spells otherwise."""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    SubstituteTypeEntry,
    SubstituteTypeRequest,
    SubstituteTypeSuggestion,
    substitute_type_answer,
)

__all__ = ["SQLiteSubstituteTypeSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SUBSTITUTE_TYPE_REQUEST = SubstituteTypeRequest()

class SQLiteSubstituteTypeSuggestionMixin:
    """The mapping half of SQLite's type-substitution answer."""

    def suggest_substitute_types(
        self, request: SubstituteTypeRequest = _DEFAULT_SUBSTITUTE_TYPE_REQUEST
    ) -> SubstituteTypeSuggestion:
        """Cross-backend type-consistency suggestions for SQLite.

        Values are the suggested replacement DataType **classes**. Suggestions
        reflect SQLite's real storage model: ``uuid`` / ``enum`` / ``xml`` /
        ``array`` are stored as text, ``binary`` / ``varbinary`` as a blob.
        Types the type mixin does render are deliberately absent: suggested
        keys and supported keys are disjoint by contract.
        """
        from ..expression.types.types import SQLiteBlobType, SQLiteTextType

        classes = {
            "uuid": SQLiteTextType,
            "enum": SQLiteTextType,
            "xml": SQLiteTextType,
            "array": SQLiteTextType,
            "binary": SQLiteBlobType,
            "varbinary": SQLiteBlobType,
        }
        mapping = {
            concept: SubstituteTypeEntry.for_concept(concept, substitute)
            for concept, substitute in classes.items()
        }
        return substitute_type_answer(mapping, request)
