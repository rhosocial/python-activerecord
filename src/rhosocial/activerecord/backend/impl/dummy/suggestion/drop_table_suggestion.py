# src/rhosocial/activerecord/backend/impl/dummy/suggestion/drop_table_suggestion.py
"""Dummy's inline DROP TABLE suggestion."""

from rhosocial.activerecord.backend.suggestion.table_lifecycle import drop_table_answer


class DummyDropTableSuggestionMixin:
    """Dummy exercises the generic inline, transactional-DDL answer."""

    def suggest_drop_table(self, request):
        return drop_table_answer(self, request)


__all__ = ["DummyDropTableSuggestionMixin"]
