# src/rhosocial/activerecord/backend/impl/sqlite/mixins/transactional_d_d_l.py
"""Whether DDL runs inside a transaction.

The generic answer is ``False``, which is right for the engines whose DDL
autocommits and cannot be rolled back. SQLite is the other case: schema changes
are ordinary statements in the same transaction as the data they accompany, so a
migration that fails halfway is rolled back whole rather than left half-applied.

The group is addressed by the probe's name rather than by the module leaf: the
SQLite group is ``sqlite:transactional_ddl`` beside ``generic:transactional_ddl``
rather than the spelling the file would produce.
"""


class SQLiteTransactionalDDLMixin:
    
    #: The group is addressed by the capability the probe names, not by the module spelling.
    __capability_group__ = "transactional_ddl"
    #: The group's master gate is the probe whose name spells the group.
    __capability_gate__ = True


    def supports_transactional_ddl(self) -> bool:
        """SQLite runs DDL inside the surrounding transaction.

        ``CREATE``, ``ALTER`` and ``DROP`` are ordinary statements the engine
        executes in the open transaction, so a failed migration rolls back with
        the data it touched. This is also why the framework's migration runner
        can treat a SQLite migration as one atomic group.
        """
        return True

    def validate_transactional_ddl_gate(self, expr: object) -> bool:
        """One check: DDL participates in the surrounding transaction."""
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        if not self.supports_transactional_ddl():
            raise UnsupportedFeatureError(self.name, "transactional DDL")
        return True
