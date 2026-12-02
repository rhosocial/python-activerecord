# src/rhosocial/activerecord/backend/impl/sqlite/mixins/database_assigned_column.py
"""Which side assigns the next value of an integer primary key.

The generic answer is ``False``: a framework that inserts rows itself leaves the
column out and reads the value back. SQLite is the other case for the column
spelling this framework recognises -- ``INTEGER PRIMARY KEY`` *is* the rowid
alias, so the engine assigns it, and a model that declares its key that way
needs no value supplied on insert.

The module name is the domain, so this answer lands in
``sqlite:database_assigned_column`` beside ``generic:database_assigned_column``
rather than on the dialect class, which is the composition skeleton and groups
everything declared there under ``sqlite:dialect``.
"""


class SQLiteDatabaseAssignedColumnMixin:

    def supports_database_assigned_integer_column(self) -> bool:
        """SQLite's ``INTEGER PRIMARY KEY`` is the rowid alias.

        Inserting without the column lets the engine take the next rowid, and
        ``last_insert_rowid()`` reads it back -- the same arrangement the
        identity/sequence engines provide, reached through a different spelling.
        """
        return True
