# src/rhosocial/activerecord/backend/impl/dummy/suggestion/create_table_suggestion.py
"""Dummy's inline CREATE TABLE suggestion."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import create_table_answer


class DummyCreateTableSuggestionMixin:
    """Dummy exercises the generic inline, transactional-DDL answer."""

    def suggest_create_table(self, request):
        return create_table_answer(self, request)


__all__ = ["DummyCreateTableSuggestionMixin"]
