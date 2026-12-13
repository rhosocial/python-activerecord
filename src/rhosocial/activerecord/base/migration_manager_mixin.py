# src/rhosocial/activerecord/base/migration_manager_mixin.py
"""Model access to the table migration manager, the ``ActiveQuery`` analogue.

A model *declares*; the manager *operates*.  ``migrator()`` returns a fresh
manager bound to the model (mirroring ``query()``), so a model that overrides
``__migration_manager_class__`` changes how its DDL and partition operations
are performed, while a model that sets it to ``None`` simply has no manager --
and remains a valid declaration counterpart for another model's alter plan.
"""

from __future__ import annotations

from typing import Any

__all__ = ["MigrationManagerMixin", "AsyncMigrationManagerMixin"]

#: Sentinel: "use the built-in manager", resolved lazily to avoid an import
#: cycle between ``base`` and ``migration``.
_USE_DEFAULT = object()


class _MigrationManagerAccess:
    """The ``migrator()`` entry point shared by sync and async models."""

    #: Override to supply a custom manager class; set to ``None`` to remove it.
    #: The sentinel default resolves to the built-in manager for this model kind.
    __migration_manager_class__: Any = _USE_DEFAULT

    @classmethod
    def _default_migration_manager_class(cls) -> Any:
        raise NotImplementedError("a model kind must resolve its default manager")

    @classmethod
    def migrator(
        cls,
        *,
        backend: Any = None,
        dialect: Any = None,
    ) -> Any:
        """Return a migration manager bound to this model.

        ``backend`` selects the execution target; ``dialect`` alone is enough
        to build statements and plans (offline rendering, tests, docs).  With
        neither, the model's configured backend is used at operation time.
        """
        manager_class = cls.__migration_manager_class__
        if manager_class is None:
            from ..migration.manager import MigrationManagerDisabledError

            raise MigrationManagerDisabledError(cls)
        if manager_class is _USE_DEFAULT:
            manager_class = cls._default_migration_manager_class()
        return manager_class(cls, backend=backend, dialect=dialect)


class MigrationManagerMixin(_MigrationManagerAccess):
    """Synchronous models resolve the synchronous manager."""

    @classmethod
    def _default_migration_manager_class(cls) -> Any:
        from ..migration.manager import TableMigrationManager

        return TableMigrationManager


class AsyncMigrationManagerMixin(_MigrationManagerAccess):
    """Asynchronous models resolve the asynchronous manager."""

    @classmethod
    def _default_migration_manager_class(cls) -> Any:
        from ..migration.manager import AsyncTableMigrationManager

        return AsyncTableMigrationManager
