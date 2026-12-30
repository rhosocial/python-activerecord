# tests/rhosocial/activerecord_test/feature/basic/upsert/test_upsert_sqlite_async.py
"""The async track of the model-level upsert: same policy, same answers."""

from typing import ClassVar, Optional

import pytest

from rhosocial.activerecord.base import ConflictPolicy, UpsertStatus
from rhosocial.activerecord.base.field_proxy import FieldProxy
from rhosocial.activerecord.backend.impl.sqlite.backend import AsyncSQLiteBackend
from rhosocial.activerecord.model import AsyncActiveRecord


class AsyncUpsertItem(AsyncActiveRecord):
    """Async counterpart of the sync upsert model."""

    __primary_key__ = "id"

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls):
        return "async_upsert_items"

    id: Optional[int] = None
    owner: str = ""
    item_key: str = ""
    expires_at: int = 0
    note: str = ""


DDL = (
    "DROP TABLE IF EXISTS async_upsert_items; "
    "CREATE TABLE async_upsert_items ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "owner TEXT NOT NULL, "
    "item_key TEXT NOT NULL, "
    "expires_at INTEGER NOT NULL DEFAULT 0, "
    "note TEXT NOT NULL DEFAULT ''); "
    "CREATE UNIQUE INDEX ux_async_upsert_items_owner_key "
    "ON async_upsert_items(owner, item_key)"
)


@pytest.fixture
def async_upsert_tables():
    backend = AsyncSQLiteBackend(database=":memory:")
    return backend, AsyncUpsertItem


@pytest.mark.asyncio
async def test_async_do_nothing_and_do_update_match_the_sync_track(async_upsert_tables):
    backend, model = async_upsert_tables
    model.__backend__ = backend

    await backend.connect()
    try:
        await backend.executescript(DDL)

        first = model(owner="o", item_key="k", expires_at=10, note="first")
        assert await first.save() == 1

        duplicate = model(owner="o", item_key="k", expires_at=20, note="second")
        ignored_rows = await duplicate.save(
            on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key"))
        )
        assert ignored_rows == 0
        ignored = duplicate.upsert_outcome
        assert ignored is not None
        assert ignored.status is UpsertStatus.IGNORED
        assert ignored.affected_rows == 0
        assert ignored.record_is_new is True
        assert duplicate.is_new_record is True

        overwrite = model(owner="o", item_key="k", expires_at=20, note="second")
        written_rows = await overwrite.save(
            on_conflict=ConflictPolicy.do_update(
                target=("owner", "item_key"), update_columns=("expires_at",)
            )
        )
        assert written_rows >= 1
        written = overwrite.upsert_outcome
        assert written is not None
        assert written.status is UpsertStatus.WRITTEN
        assert written.affected_rows >= 1
        assert written.record_is_new is False

        stored = await model.query().where(model.c.owner == "o").one()
        assert stored is not None
        assert stored.expires_at == 20
        assert stored.note == "first"
    finally:
        await backend.disconnect()
