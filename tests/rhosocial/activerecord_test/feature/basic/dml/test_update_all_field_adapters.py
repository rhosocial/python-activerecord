# tests/rhosocial/activerecord_test/feature/basic/dml/test_update_all_field_adapters.py
"""``update_all`` runs its values through the model's field adapters.

A JSON list column must survive a bulk update exactly as it survives
``save()``: the value is converted by the adapter selected from the field
declaration (Python type plus a JSON-family ``UseSqlType``), never handed to
the driver in its Python container form.
"""

import json
from types import SimpleNamespace
from typing import ClassVar, List, Optional

import pytest
from typing_extensions import Annotated

from rhosocial.activerecord.backend.expression.types import JsonType
from rhosocial.activerecord.backend.impl.sqlite.backend import (
    AsyncSQLiteBackend,
    SQLiteBackend,
)
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.base import FieldProxy, UseColumn, UseSqlType
from rhosocial.activerecord.model import ActiveRecord, AsyncActiveRecord

_CREATE_TABLE = (
    "CREATE TABLE json_list_records ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "artifacts TEXT NOT NULL, "
    "items_json TEXT NOT NULL"
    ")"
)


class JsonListRecord(ActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "json_list_records"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""
    artifacts: Annotated[List[dict], UseSqlType(JsonType())] = []
    items: Annotated[List[dict], UseColumn("items_json"), UseSqlType(JsonType())] = []


class AsyncJsonListRecord(AsyncActiveRecord):
    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "json_list_records"

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Optional[int] = None
    name: str = ""
    artifacts: Annotated[List[dict], UseSqlType(JsonType())] = []
    items: Annotated[List[dict], UseColumn("items_json"), UseSqlType(JsonType())] = []


@pytest.fixture
def json_list_model(tmp_path):
    JsonListRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "json_list.db")), SQLiteBackend
    )
    JsonListRecord.backend().execute(_CREATE_TABLE)
    return JsonListRecord


@pytest.fixture
async def async_json_list_model(tmp_path):
    await AsyncJsonListRecord.configure(
        SQLiteConnectionConfig(database=str(tmp_path / "async_json_list.db")),
        AsyncSQLiteBackend,
    )
    await AsyncJsonListRecord.backend().execute(_CREATE_TABLE)
    try:
        yield AsyncJsonListRecord
    finally:
        await AsyncJsonListRecord.backend().disconnect()


class TestUpdateAllAdaptsJsonListColumn:
    def test_empty_list_is_written_and_read_back_as_list(self, json_list_model):
        record = json_list_model(
            name="run-1",
            artifacts=[{"name": "sheet"}],
            items=[{"name": "initial"}],
        )
        record.save()

        affected = (
            json_list_model.query()
            .where(json_list_model.c.name == "run-1")
            .update_all({"artifacts": []})
        )

        assert affected == 1
        loaded = json_list_model.query().where(json_list_model.c.name == "run-1").one()
        assert loaded.artifacts == []
        assert loaded.items == [{"name": "initial"}]

    def test_non_empty_list_replaces_the_previous_value(self, json_list_model):
        record = json_list_model(name="run-2", artifacts=[], items=[])
        record.save()

        json_list_model.query().where(json_list_model.c.name == "run-2").update_all(
            {
                "artifacts": [{"name": "sheet"}, {"name": "chart"}],
                "items": [{"name": "custom-column"}],
            }
        )

        loaded = json_list_model.query().where(json_list_model.c.name == "run-2").one()
        assert loaded.artifacts == [{"name": "sheet"}, {"name": "chart"}]
        assert loaded.items == [{"name": "custom-column"}]

    def test_sql_expression_values_are_not_run_through_the_adapter(self, json_list_model):
        record = json_list_model(name="run-3", artifacts=[{"name": "first"}], items=[])
        record.save()

        json_list_model.query().where(json_list_model.c.name == "run-3").update_all(
            {"name": json_list_model.c.name}
        )

        loaded = json_list_model.query().where(json_list_model.c.name == "run-3").one()
        assert loaded.name == "run-3"


class TestAsyncUpdateAllAdaptsJsonListColumn:
    @pytest.mark.asyncio
    async def test_empty_list_is_written_and_read_back_as_list(self, async_json_list_model):
        record = async_json_list_model(
            name="run-async",
            artifacts=[{"name": "sheet"}],
            items=[{"name": "initial"}],
        )
        await record.save()

        affected = (
            await async_json_list_model.query()
            .where(async_json_list_model.c.name == "run-async")
            .update_all({"artifacts": []})
        )

        assert affected == 1
        loaded = (
            await async_json_list_model.query()
            .where(async_json_list_model.c.name == "run-async")
            .one()
        )
        assert loaded.artifacts == []
        assert loaded.items == [{"name": "initial"}]

    @pytest.mark.asyncio
    async def test_non_empty_list_replaces_the_previous_value(self, async_json_list_model):
        record = async_json_list_model(name="run-async-2", artifacts=[], items=[])
        await record.save()

        await async_json_list_model.query().where(
            async_json_list_model.c.name == "run-async-2"
        ).update_all(
            {
                "artifacts": [{"name": "sheet"}],
                "items": [{"name": "custom-column"}],
            }
        )

        loaded = (
            await async_json_list_model.query()
            .where(async_json_list_model.c.name == "run-async-2")
            .one()
        )
        assert loaded.artifacts == [{"name": "sheet"}]
        assert loaded.items == [{"name": "custom-column"}]


class TestUpdateAllHandsAdaptedValuesToTheBackend:
    """What a JSON column rejects is the *shape*, not the stored text.

    SQLite keeps this column as ``TEXT``, so a Python list written where a
    JSON document belongs is still read back as text and the defect hides
    behind the storage type. Any backend with a real JSON column refuses the
    container instead, so the invariant under test is the payload
    ``update_all`` hands over: a driver-ready value, never the Python
    container. The backend call is intercepted, so the assertion holds for
    every backend and needs no engine.
    """

    def test_json_list_values_are_adapted_before_the_update(self, json_list_model, monkeypatch):
        backend = json_list_model.backend()
        captured = {}

        def capture(options):
            captured.update(options.data)
            return SimpleNamespace(affected_rows=1)

        monkeypatch.setattr(backend, "update", capture)

        json_list_model.query().where(json_list_model.c.name == "run-spy").update_all(
            {"artifacts": [], "items": [{"name": "custom-column"}]}
        )

        assert isinstance(captured["artifacts"], str)
        assert json.loads(captured["artifacts"]) == []
        # The statement carries the column name; the field name is not a key.
        assert "items" not in captured
        assert json.loads(captured["items_json"]) == [{"name": "custom-column"}]

    @pytest.mark.asyncio
    async def test_json_list_values_are_adapted_before_the_async_update(
        self, async_json_list_model, monkeypatch
    ):
        backend = async_json_list_model.backend()
        captured = {}

        async def capture(options):
            captured.update(options.data)
            return SimpleNamespace(affected_rows=1)

        monkeypatch.setattr(backend, "update", capture)

        await (
            async_json_list_model.query()
            .where(async_json_list_model.c.name == "run-spy-async")
            .update_all({"artifacts": [], "items": [{"name": "custom-column"}]})
        )

        assert isinstance(captured["artifacts"], str)
        assert json.loads(captured["artifacts"]) == []
        assert "items" not in captured
        assert json.loads(captured["items_json"]) == [{"name": "custom-column"}]
