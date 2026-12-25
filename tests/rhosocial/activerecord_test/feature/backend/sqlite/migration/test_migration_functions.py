# tests/rhosocial/activerecord_test/feature/backend/sqlite/migration/test_migration_functions.py
"""Function migrations: the decorator and the FQN resolver.

Migrations are module-level functions; execution lives in the group runner
(see ``test_migration_group.py``) and in each backend's own CLI commands.
"""

import pytest

from rhosocial.activerecord.backend.migration import (
    NamedMigration,
    resolve_migration_function,
)
from rhosocial.activerecord.backend.migration.functions import (
    MigrationFunctionError,
    migration,
)


@migration("v001_create_users")
def create_users(ctx):
    pass


@migration("v002_after_users", dependencies=("v001_create_users",))
def create_posts(ctx):
    pass


@migration("v005_module_function")
def module_function(ctx):
    pass


@migration("v006_paired", async_variant=f"{__name__}:async_variant")
def paired(ctx):
    pass


@migration("v006_paired_async")
async def async_variant(ctx):
    pass


def undecorated(ctx):  # pragma: no cover - only used for rejection
    pass


class NotAModel:
    @classmethod
    def bad(cls, ctx):  # pragma: no cover - only used for rejection
        pass


class LegacyMigration(NamedMigration):
    version = "v997_legacy"

    def up(self, ctx):
        pass

    def down(self, ctx):
        pass


def _fqn(name: str) -> str:
    return f"{__name__}:{name}"


def test_decorator_attaches_metadata():
    info = create_users.__migration__
    assert info.version == "v001_create_users"
    assert info.dependencies == ()


def test_decorator_defaults_version_to_function_name():
    info = module_function.__migration__
    assert info.version == "v005_module_function"


def test_migration_decorator_rejects_class_hosted_function():
    with pytest.raises(TypeError, match="module-level"):
        migration("v100_hosted")(
            classmethod(lambda cls, ctx: None)  # pragma: no cover - rejection path
        )


def test_resolver_accepts_module_level_function():
    ref = resolve_migration_function(_fqn("module_function"))
    assert ref.function.__name__ == "module_function"
    assert ref.info.version == "v005_module_function"
    assert ref.is_async is False


def test_resolver_accepts_async_function():
    ref = resolve_migration_function(_fqn("async_variant"))
    assert ref.is_async is True


def test_resolver_rejects_undecorated_function():
    with pytest.raises(MigrationFunctionError, match="not decorated"):
        resolve_migration_function(_fqn("undecorated"))


def test_resolver_rejects_class_hosted_function():
    with pytest.raises(MigrationFunctionError, match="module-level"):
        resolve_migration_function(_fqn("NotAModel.bad"))


def test_resolver_rejects_named_migration_class():
    with pytest.raises(MigrationFunctionError, match="NamedMigration"):
        resolve_migration_function(_fqn("LegacyMigration"))


def test_resolver_reports_missing_dependency_metadata_intact():
    ref = resolve_migration_function(_fqn("create_posts"))
    assert ref.info.dependencies == ("v001_create_users",)


def test_resolver_marks_declared_async_variant_pairing():
    ref = resolve_migration_function(_fqn("paired"))
    assert ref.info.async_variant == _fqn("async_variant")
    assert ref.is_async is False
