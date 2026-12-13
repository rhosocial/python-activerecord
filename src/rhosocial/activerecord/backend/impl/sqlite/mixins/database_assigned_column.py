# src/rhosocial/activerecord/backend/impl/sqlite/mixins/database_assigned_column.py
"""Which side assigns the next value of an integer primary key.

The generic answer is ``False``: a framework that inserts rows itself leaves the
column out and reads the value back. SQLite is the other case for the column
spelling this framework recognises -- ``INTEGER PRIMARY KEY`` *is* the rowid
alias, so the engine assigns it, and a model that declares its key that way
needs no value supplied on insert.

The module name is the domain, and the group is addressed by the probe it
answers: ``sqlite:database_assigned_integer_column`` beside
``generic:database_assigned_integer_column`` rather than on the dialect class,
which is the composition skeleton and groups everything declared there under
``sqlite:dialect``.
"""


class SQLiteDatabaseAssignedColumnMixin:
    
    #: The group is addressed by the capability the probe names, not by the module spelling.
    __capability_group__ = "database_assigned_integer_column"
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_database_assigned_integer_column(self) -> bool:
        """SQLite's ``INTEGER PRIMARY KEY`` is the rowid alias.

        Inserting without the column lets the engine take the next rowid, and
        ``last_insert_rowid()`` reads it back -- the same arrangement the
        identity/sequence engines provide, reached through a different spelling.
        """
        return True

    def validate_database_assigned_integer_column_gate(self, expr: object) -> bool:
        """One check: the engine assigns the integer primary key. Returns True or raises."""
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        if not self.supports_database_assigned_integer_column():
            raise UnsupportedFeatureError(self.name, "database-assigned integer column")
        return True
