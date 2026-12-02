# src/rhosocial/activerecord/backend/impl/dummy/mixins/transactional_d_d_l.py
"""Dummy runs DDL inside the surrounding transaction.

The generic answer is False, which is right for the engines whose DDL
autocommits. Dummy's True exercises the migration runner's atomic-group path --
the one where a failure part-way rolls the schema back with the data it touched.
"""


class DummyTransactionalDDLMixin:

    def supports_transactional_ddl(self) -> bool:
        """True so the atomic-migration path is under test."""
        return True
