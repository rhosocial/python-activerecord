# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/substitute_type_suggestion.py
"""SQLite's substitute-type table: core concepts the storage spells otherwise."""

from rhosocial.activerecord.backend.suggestion.definitions import SubstituteTypeSuggestion

__all__ = ["SQLiteSubstituteTypeSuggestionMixin"]


class SQLiteSubstituteTypeSuggestionMixin:
    """The mapping half of SQLite's type-substitution answer."""

    def suggest_substitute_types(self) -> SubstituteTypeSuggestion:
        """Cross-backend type-consistency suggestions for SQLite.

        Values are the suggested replacement DataType **classes** (same
        value type as :meth:`supports_data_types`). Suggestions reflect
        SQLite's real storage model:

        - ``uuid`` / ``enum`` / ``xml``: no native types, so ``uuid`` and ``enum``
          degrade to TEXT affinity, and SQLite stores an XML document as text
          with no validation, so all three are suggested as ``SQLiteTextType``.
        - ``binary`` / ``varbinary``: no fixed/variable-length byte-string
          types, so everything is BLOB affinity (the same mapping
          ``parse_type`` applies to ``BINARY`` / ``VARBINARY`` type
          strings), and the suggested replacement is ``SQLiteBlobType``.
        - ``array``: SQLite has no array type. An array column is stored as
          text (or as a JSON document in it), so ``SQLiteTextType`` is what
          this backend actually stores.

        Types the type mixin does render (``json``, ``jsonb``, ``varchar``,
        ``date``, ...) are deliberately absent: they already have a rendering
        path here, so there is nothing to suggest (suggested keys and
        supported keys are disjoint by contract).
        """
        from ..expression.types.types import SQLiteBlobType, SQLiteTextType

        return SubstituteTypeSuggestion(
            mapping={
                "uuid": SQLiteTextType,
                "enum": SQLiteTextType,
                "xml": SQLiteTextType,
                "array": SQLiteTextType,
                "binary": SQLiteBlobType,
                "varbinary": SQLiteBlobType,
            }
        )
