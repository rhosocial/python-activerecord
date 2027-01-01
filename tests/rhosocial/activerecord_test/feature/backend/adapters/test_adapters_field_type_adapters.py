# tests/rhosocial/activerecord_test/feature/backend/adapters/test_adapters_field_type_adapters.py
"""Selection logic for ``ActiveRecord.get_field_type_adapters()`` (DB-free)."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from typing_extensions import Annotated

from rhosocial.activerecord.base.fields import UseAdapter, UseSqlType
from rhosocial.activerecord.backend.adapters.geometry import Geometry
from rhosocial.activerecord.backend.expression.types import ArrayType, JsonBType, JsonType, TextType, VarCharType
from rhosocial.activerecord.backend.impl.dummy.backend import DummyBackend
from rhosocial.activerecord.backend.impl.sqlite.adapters import SQLiteGeometryAdapter, SQLiteJSONAdapter
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.backend.suggestion.definitions import (
    DataAdapterEntry,
    DataAdapterRequest,
    data_adapter_answer,
)
from rhosocial.activerecord.backend.type_adapter import (
    ArrayAdapter,
    BaseSQLTypeAdapter,
    DateTimeAdapter,
    DecimalAdapter,
    JSONAdapter,
    UUIDAdapter,
)
from rhosocial.activerecord.model import ActiveRecord


class UpperAdapter(BaseSQLTypeAdapter):
    """A custom adapter that is not part of any backend inventory."""

    def _do_to_database(self, value, target_type, options=None):
        return value.upper()

    def _do_from_database(self, value, target_type, options=None):
        return value.lower()


class DefaultModel(ActiveRecord):
    __primary_key__ = "id"
    """Uses only the framework/backend default suggestions."""

    @classmethod
    def table_name(cls) -> str:
        return "default_adapter_models"

    id: Optional[int] = None
    plain_text: str
    payload: dict
    tags: List[str]
    optional_tags: Optional[List[str]] = None
    created_at: datetime
    birthday: date
    alarm: time
    amount: Decimal
    token: UUID
    raw: bytes
    shape: Optional[Geometry] = None


def test_dummy_backend_uses_core_defaults():
    DefaultModel.configure(SQLiteConnectionConfig(database=":memory:"), DummyBackend)

    adapters = DefaultModel.get_field_type_adapters()

    assert isinstance(adapters["payload"][0], JSONAdapter)
    assert adapters["payload"][1] is str
    assert isinstance(adapters["tags"][0], JSONAdapter)
    assert adapters["tags"][1] is str
    assert isinstance(adapters["optional_tags"][0], JSONAdapter)
    assert isinstance(adapters["created_at"][0], DateTimeAdapter)
    assert adapters["created_at"][1] is str
    assert isinstance(adapters["amount"][0], DecimalAdapter)
    assert adapters["amount"][1] is float
    assert isinstance(adapters["token"][0], UUIDAdapter)
    assert adapters["token"][1] is str
    # Types the driver binds natively are passed through untouched.
    assert adapters["plain_text"] is None
    assert adapters["raw"] is None
    # Neutral families are backend-owned: the dummy backend has no adapter.
    assert adapters["shape"] is None


def test_field_with_declared_custom_adapter_uses_it_verbatim():
    class DeclaredModel(ActiveRecord):
        @classmethod
        def table_name(cls) -> str:
            return "declared_adapter_models"

        id: Optional[int] = None
        notes: Annotated[str, UseAdapter(UpperAdapter(), int)] = ""

    DeclaredModel.configure(SQLiteConnectionConfig(database=":memory:"), DummyBackend)

    adapter, target = DeclaredModel.get_field_type_adapters()["notes"]
    assert isinstance(adapter, UpperAdapter)
    assert target is int


def test_multiple_declarations_prefer_the_one_in_backend_inventory():
    first = UpperAdapter()
    second = SQLiteGeometryAdapter()

    class MultiDeclarationModel(ActiveRecord):
        @classmethod
        def table_name(cls) -> str:
            return "multi_declaration_models"

        id: Optional[int] = None
        shape: Annotated[Geometry, UseAdapter(first, str), UseAdapter(second, str)]

    MultiDeclarationModel.configure(SQLiteConnectionConfig(database=":memory:"), SQLiteBackend)

    adapter, _ = MultiDeclarationModel.get_field_type_adapters()["shape"]
    assert adapter is second


def test_multiple_declarations_fall_back_to_first_when_inventory_is_empty():
    first = UpperAdapter()
    second = SQLiteGeometryAdapter()

    class EmptyInventoryModel(ActiveRecord):
        @classmethod
        def table_name(cls) -> str:
            return "empty_inventory_models"

        id: Optional[int] = None
        shape: Annotated[Geometry, UseAdapter(first, str), UseAdapter(second, str)]

    EmptyInventoryModel.configure(SQLiteConnectionConfig(database=":memory:"), DummyBackend)

    adapter, _ = EmptyInventoryModel.get_field_type_adapters()["shape"]
    assert adapter is first


def test_sqlite_backend_overrides_core_defaults():
    DefaultModel.configure(SQLiteConnectionConfig(database=":memory:"), SQLiteBackend)

    adapters = DefaultModel.get_field_type_adapters()

    assert isinstance(adapters["payload"][0], SQLiteJSONAdapter)
    # SQLite has no blob suggestion, so bytes still pass through.
    assert adapters["raw"] is None
    # The neutral families SQLite carries as TEXT are selected by default.
    assert isinstance(adapters["shape"][0], SQLiteGeometryAdapter)


class ArrayOrJsonBackend(DummyBackend):
    """A backend that routes ``list`` to an array adapter and ``dict`` to JSON."""

    def suggest_data_adapters(self, request=None):
        return data_adapter_answer(
            {
                list: DataAdapterEntry.valued(ArrayAdapter(), list),
                dict: DataAdapterEntry.valued(JSONAdapter(), str),
            },
            request or DataAdapterRequest(),
        )


class JsonDeclaredModel(ActiveRecord):
    """``list`` fields whose JSON-family ``UseSqlType`` must select JSON."""

    @classmethod
    def table_name(cls) -> str:
        return "json_declared_models"

    id: Optional[int] = None
    plain_tags: List[str]
    text_declared_tags: Annotated[List[str], UseSqlType(TextType())]
    json_tags: Annotated[List[str], UseSqlType(JsonType())]
    jsonb_objects: Annotated[List[dict], UseSqlType(JsonBType())]
    optional_jsonb_objects: Annotated[Optional[List[dict]], UseSqlType(JsonBType())] = None


def test_json_sql_type_selects_json_adapter_for_list_fields():
    JsonDeclaredModel.configure(
        SQLiteConnectionConfig(database=":memory:"), ArrayOrJsonBackend
    )

    adapters = JsonDeclaredModel.get_field_type_adapters()

    # No JSON declaration: the backend's list suggestion wins (the array adapter).
    assert isinstance(adapters["plain_tags"][0], ArrayAdapter)
    assert adapters["plain_tags"][1] is list
    # A non-JSON UseSqlType does not take part in adapter selection either.
    assert isinstance(adapters["text_declared_tags"][0], ArrayAdapter)
    # JsonType / JsonBType declarations route list fields to the JSON adapter.
    for field_name in ("json_tags", "jsonb_objects", "optional_jsonb_objects"):
        assert isinstance(adapters[field_name][0], JSONAdapter), field_name
        assert adapters[field_name][1] is str


class JsonSqlTypeWithExplicitAdapterModel(ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "json_sql_type_explicit_adapter_models"

    id: Optional[int] = None
    payloads: Annotated[
        List[str],
        UseSqlType(JsonType()),
        UseAdapter(UpperAdapter(), int),
    ] = []


def test_explicit_adapter_declaration_wins_over_json_sql_type():
    JsonSqlTypeWithExplicitAdapterModel.configure(
        SQLiteConnectionConfig(database=":memory:"), ArrayOrJsonBackend
    )

    adapter, target = JsonSqlTypeWithExplicitAdapterModel.get_field_type_adapters()["payloads"]

    assert isinstance(adapter, UpperAdapter)
    assert target is int


class ArrayWithJsonFallbackModel(ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "array_with_json_fallback_models"

    id: Optional[int] = None
    tags: Annotated[
        List[str],
        UseSqlType(ArrayType(element_type=VarCharType(length=32)), JsonType()),
    ] = []


def test_array_type_with_json_fallback_keeps_array_adapter():
    """JSON fallback in a DDL candidate list must not force the JSON adapter.

    The field is array-shaped (ArrayType is declared); JsonType is a portable
    fallback candidate for DDL, not a request to store the value as a JSON
    document.
    """
    ArrayWithJsonFallbackModel.configure(
        SQLiteConnectionConfig(database=":memory:"), ArrayOrJsonBackend
    )

    adapter, target = ArrayWithJsonFallbackModel.get_field_type_adapters()["tags"]

    assert isinstance(adapter, ArrayAdapter)
    assert target is list
