# src/rhosocial/activerecord/backend/impl/dummy/mixins/database_assigned_column.py
"""Dummy lets the engine assign the key, so the insert-without-key path runs.

The generic answer is False: a framework that inserts rows itself supplies the
value. Dummy's True exercises the other branch -- omit the column, read it back
-- which is what the engines with IDENTITY or sequence-backed keys do.
"""


class DummyDatabaseAssignedColumnMixin:

    def supports_database_assigned_integer_column(self) -> bool:
        """True so the omit-then-read-back path is under test."""
        return True
