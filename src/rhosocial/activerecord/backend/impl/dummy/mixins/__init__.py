# src/rhosocial/activerecord/backend/impl/dummy/mixins/__init__.py
"""The domains where Dummy's answer differs from the generic default.

Dummy is the maximal-capability dialect the test suites drive, so for most
questions it says yes where the generic layer says no. An answer that differs
belongs in the domain it is an answer about -- a module whose leaf spells that
domain -- so the group forms and holds the answer.

Stating these on the dialect class instead put them in ``dummy:dialect``,
the composition skeleton's group, which is the same misattribution that made
SQL Server's type and partition groups invisible.
"""

from .ddl_sequence import DummySequenceMixin
from .database_assigned_column import DummyDatabaseAssignedColumnMixin
from .ilike import DummyILIKEMixin
from .transactional_d_d_l import DummyTransactionalDDLMixin

__all__ = [
    "DummySequenceMixin",
    "DummyDatabaseAssignedColumnMixin",
    "DummyILIKEMixin",
    "DummyTransactionalDDLMixin",
]
