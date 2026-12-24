# tests/rhosocial/activerecord_test/feature/backend/core/test_catalog_view.py
"""The compact catalog projection: lossy on purpose, deterministic, typed.

The projection exists so a prompt can carry a schema's *queryable shape* instead
of a full snapshot. These tests are pure -- no database, no HTTP, no browser --
and pin four properties:

* the fields it keeps (names, declared types, nullability, primary keys, index
  key columns, foreign-key column lists, comments) are preserved exactly;
* the fields it drops stay dropped, and no ``extra`` smuggles one back;
* order and text are deterministic regardless of the snapshot's mapping order;
* an ordinary eight-table schema renders inside the documented prompt budget.
"""

import dataclasses
import json
from datetime import datetime, timezone

import pytest

from rhosocial.activerecord.backend.expression.types import VarCharType
from rhosocial.activerecord.backend.introspection.types import (
    ColumnNullable,
    IndexColumnInfo,
    IndexInfo,
    IndexType,
    IntrospectionColumnInfo,
    IntrospectionDatabaseInfo,
    IntrospectionForeignKeyInfo,
    IntrospectionTableInfo,
    ReferentialAction,
    TableType,
)
from rhosocial.activerecord.backend.schema import (
    CatalogColumn,
    CatalogForeignKey,
    CatalogIndex,
    CatalogTable,
    CatalogView,
    SchemaSnapshot,
)

#: The documented budget, restated here so a change to the constant is a
#: deliberate change to the promise rather than a silent widening.
PROMPT_BUDGET = 4096


def make_column(
    name,
    position,
    data_type,
    nullable=ColumnNullable.NULLABLE,
    primary_key=False,
    comment=None,
    **dropped,
):
    """A column carrying every ``dropped`` flag, to prove the projection loses them."""
    return IntrospectionColumnInfo(
        name=name,
        table_name="t",
        ordinal_position=position,
        data_type=data_type,
        nullable=nullable,
        is_primary_key=primary_key,
        comment=comment,
        **dropped,
    )


def make_table(name, kind, columns, indexes=(), foreign_keys=(), comment=None, **dropped):
    """A table carrying every ``dropped`` fact the projection promises to lose."""
    return IntrospectionTableInfo(
        name=name,
        table_type=kind,
        columns=list(columns),
        indexes=list(indexes),
        foreign_keys=list(foreign_keys),
        comment=comment,
        **dropped,
    )


def make_snapshot(tables, schema_name="shop"):
    return SchemaSnapshot(
        dialect_class="test.EmptyDialect",
        captured_at=datetime(2026, 6, 20, 17, 0, 0, tzinfo=timezone.utc),
        database_info=IntrospectionDatabaseInfo(
            name="shopdb",
            version="16.0",
            version_tuple=(16, 0, 0),
            vendor="generic",
            size_bytes=99,
            table_count=len(tables),
        ),
        tables=tables,
        schema_name=schema_name,
        extra={"captured_by": "fixture"},
    )


@pytest.fixture
def snapshot():
    """Three tables and one view, each loaded with facts the projection drops."""
    accounts = make_table(
        "accounts",
        TableType.BASE_TABLE,
        [
            make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True),
            make_column("balance", 2, "DECIMAL(12,2)", ColumnNullable.NOT_NULL),
        ],
        indexes=[
            IndexInfo(
                name="pk_accounts",
                table_name="accounts",
                is_primary=True,
                is_unique=True,
                index_type=IndexType.BTREE,
                columns=[IndexColumnInfo("id")],
            )
        ],
    )
    customers = make_table(
        "customers",
        TableType.BASE_TABLE,
        [
            make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True),
            make_column(
                "email",
                2,
                "VARCHAR(255)",
                ColumnNullable.NOT_NULL,
                comment="login name",
                data_type_full="character varying(255)",
                parsed_data_type=VarCharType(None, 255),
                default_value="''",
                is_unique=True,
                is_auto_increment=False,
                character_maximum_length=255,
                charset="utf8mb4",
                collation="utf8mb4_bin",
            ),
            make_column(
                "nickname",
                3,
                "VARCHAR(64)",
                ColumnNullable.UNKNOWN,
                is_generated=True,
                generated_expression="lower(email)",
                numeric_precision=None,
            ),
            make_column("note", 4, "TEXT"),
        ],
        indexes=[
            IndexInfo(
                name="ix_customers_name",
                table_name="customers",
                index_type=IndexType.BTREE,
                columns=[
                    IndexColumnInfo("last_name", is_descending=True),
                    IndexColumnInfo("first_name", prefix_length=8),
                    IndexColumnInfo("id", is_included=True),
                ],
            ),
            IndexInfo(
                name="ux_customers_email",
                table_name="customers",
                is_unique=True,
                filter_condition="email IS NOT NULL",
                size_bytes=4096,
                is_visible=False,
                columns=[IndexColumnInfo("email")],
            ),
            IndexInfo(
                name="ix_customers_lower_email",
                table_name="customers",
                columns=[IndexColumnInfo("lower(email)", expression="lower(email)")],
            ),
        ],
        foreign_keys=[
            IntrospectionForeignKeyInfo(
                name="fk_customers_account",
                table_name="customers",
                columns=["tenant_id", "account_id"],
                referenced_table="accounts",
                referenced_columns=["tenant_id", "id"],
                on_delete=ReferentialAction.CASCADE,
                on_update=ReferentialAction.RESTRICT,
                deferrable=True,
                deferred=False,
            )
        ],
        comment='Retail "buyers"',
        row_count=1200,
        size_bytes=819200,
        data_size_bytes=409600,
        index_size_bytes=409600,
        auto_increment=7,
        create_time="2026-01-02T03:04:05Z",
        extra={"tablespace": "fast"},
    )
    orders = make_table(
        "orders",
        TableType.BASE_TABLE,
        [
            make_column("id", 1, "BIGINT", ColumnNullable.NOT_NULL, True),
            make_column("customer_id", 2, "INTEGER", ColumnNullable.NOT_NULL),
            make_column("placed_at", 3, "TIMESTAMP WITH TIME ZONE", ColumnNullable.NOT_NULL),
        ],
        indexes=[
            IndexInfo(
                name="ix_orders_customer",
                table_name="orders",
                columns=[IndexColumnInfo("customer_id"), IndexColumnInfo("placed_at")],
            )
        ],
        foreign_keys=[
            IntrospectionForeignKeyInfo(
                name="fk_orders_customer",
                table_name="orders",
                columns=["customer_id"],
                referenced_table="customers",
                referenced_columns=["id"],
            )
        ],
        comment="Purchases",
        row_count=5000,
    )
    customer_names = make_table(
        "customer_names",
        TableType.VIEW,
        [
            make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True),
            make_column("display_name", 2, "TEXT"),
        ],
        comment="Cases of a customer name",
        extra={"definition": "SELECT id, lower(email) FROM customers"},
    )
    return make_snapshot(
        {
            "customers": customers,
            "orders": orders,
            "accounts": accounts,
            "customer_names": customer_names,
        }
    )


@pytest.fixture
def catalog(snapshot):
    return CatalogView.from_snapshot(snapshot)


def table_by_name(catalog, name):
    for relation in catalog.tables + catalog.views:
        if relation.name == name:
            return relation
    raise AssertionError(f"{name} is not in the projection")


def test_projection_preserves_names_types_nullability_and_keys(catalog):
    customers = table_by_name(catalog, "customers")
    assert [column.name for column in customers.columns] == ["id", "email", "nickname", "note"]
    assert [column.data_type for column in customers.columns] == [
        "INTEGER",
        "VARCHAR(255)",
        "VARCHAR(64)",
        "TEXT",
    ]
    assert [column.nullable for column in customers.columns] == [False, False, None, True]
    assert [column.primary_key for column in customers.columns] == [True, False, False, False]
    assert customers.columns[1].comment == "login name"
    assert customers.columns[2].comment is None
    assert customers.comment == 'Retail "buyers"'
    assert customers.kind == TableType.BASE_TABLE.value


def test_columns_keep_declared_order_not_insertion_order(snapshot):
    shuffled = dict(snapshot.tables)
    shuffled["customers"] = IntrospectionTableInfo(
        name="customers",
        table_type=TableType.BASE_TABLE,
        columns=list(reversed(list(shuffled["customers"].columns))),
        indexes=shuffled["customers"].indexes,
        foreign_keys=shuffled["customers"].foreign_keys,
        comment=shuffled["customers"].comment,
    )
    projection = CatalogView.from_snapshot(make_snapshot({**shuffled}))
    assert [column.name for column in table_by_name(projection, "customers").columns] == [
        "id",
        "email",
        "nickname",
        "note",
    ]


def test_indexes_keep_plain_key_columns_in_declared_order(catalog):
    customers = table_by_name(catalog, "customers")
    by_name = {index.name: index for index in customers.indexes}
    assert set(by_name) == {"ix_customers_name", "ux_customers_email"}
    composite = by_name["ix_customers_name"]
    assert composite.columns == ("last_name", "first_name")  # order is the key's shape
    assert composite.unique is False and composite.primary is False
    unique = by_name["ux_customers_email"]
    assert unique.columns == ("email",)
    assert unique.unique is True and unique.primary is False
    # An index whose key is an expression has no column name to ground a query
    # against: it is omitted rather than projected as a keyless index.
    assert "ix_customers_lower_email" not in by_name
    accounts = table_by_name(catalog, "accounts")
    assert accounts.indexes[0].primary is True


def test_foreign_keys_keep_the_two_column_lists(catalog):
    customers = table_by_name(catalog, "customers")
    assert len(customers.foreign_keys) == 1
    foreign_key = customers.foreign_keys[0]
    assert foreign_key.columns == ("tenant_id", "account_id")
    assert foreign_key.referred_table == "accounts"
    assert foreign_key.referred_columns == ("tenant_id", "id")
    orders = table_by_name(catalog, "orders")
    assert orders.foreign_keys[0].columns == ("customer_id",)


def test_views_are_separated_from_tables(catalog):
    assert [table.name for table in catalog.tables] == ["accounts", "customers", "orders"]
    assert [view.name for view in catalog.views] == ["customer_names"]
    assert catalog.views[0].kind == TableType.VIEW.value
    assert catalog.schema_name == "shop"


def test_dropped_facts_stay_dropped(catalog):
    """The dict form carries exactly the projected fields, at every level."""
    document = catalog.to_dict()
    assert set(document) == {"schema_name", "tables", "views"}
    for relation in document["tables"] + document["views"]:
        assert set(relation) == {"name", "kind", "comment", "columns", "indexes", "foreign_keys"}
        for column in relation["columns"]:
            assert set(column) == {"name", "data_type", "nullable", "primary_key", "comment"}
        for index in relation["indexes"]:
            assert set(index) == {"name", "unique", "primary", "columns"}
        for foreign_key in relation["foreign_keys"]:
            assert set(foreign_key) == {
                "columns",
                "referred_table",
                "referred_columns",
            }
    serialized = json.dumps(document)
    for dropped in (
        "row_count",
        "size_bytes",
        "data_size_bytes",
        "index_size_bytes",
        "auto_increment",
        "create_time",
        "captured_by",
        "dialect_class",
        "captured_at",
        "parsed_data_type",
        "character_maximum_length",
        "default_value",
        "generated_expression",
        "is_visible",
        "filter_condition",
        "BTREE",
        "CASCADE",
        "RESTRICT",
        "deferrable",
        "is_included",
        "prefix_length",
        "is_descending",
        "lower(email)",
        "definition",
    ):
        assert dropped not in serialized, dropped


def test_ordering_is_deterministic_across_runs_and_insertion_orders(snapshot):
    first = CatalogView.from_snapshot(snapshot)
    second = CatalogView.from_snapshot(snapshot)
    assert first == second
    assert first.to_dict() == second.to_dict()
    assert first.to_prompt_text() == second.to_prompt_text()

    reordered = make_snapshot(dict(reversed(list(snapshot.tables.items()))))
    assert CatalogView.from_snapshot(reordered) == first
    assert CatalogView.from_snapshot(reordered).to_prompt_text() == first.to_prompt_text()


def test_dict_round_trip(catalog):
    assert CatalogView.from_dict(catalog.to_dict()) == catalog
    assert CatalogView.from_dict(json.loads(json.dumps(catalog.to_dict()))).to_prompt_text() == (
        catalog.to_prompt_text()
    )


def test_prompt_text_is_compact_and_renders_nothing_but_the_catalog(catalog):
    text = catalog.to_prompt_text()
    lines = text.split("\n")
    assert lines[0] == "catalog schema=shop tables=3 views=1"
    assert 'table customers [BASE_TABLE] comment="Retail \\"buyers\\""' in lines
    assert "  id | INTEGER | NOT NULL | PK" in lines
    assert "  nickname | VARCHAR(64) | UNKNOWN" in lines
    assert "  index ix_customers_name (last_name, first_name)" in lines
    assert "  index ux_customers_email [UNIQUE] (email)" in lines
    assert "  fk (tenant_id, account_id) -> accounts (tenant_id, id)" in lines
    assert any(line.startswith("view customer_names [VIEW]") for line in lines)
    assert not text.endswith("\n")
    for sql_word in ("SELECT ", "CREATE ", "ALTER ", "DROP ", "INSERT "):
        assert sql_word not in text


def test_a_comment_cannot_forge_a_schema_record():
    table = make_table(
        "notes",
        TableType.BASE_TABLE,
        [make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True)],
        comment='ok\n  table evil [BASE_TABLE]\nquote " and \\ tab\there',
    )
    text = CatalogView.from_snapshot(
        make_snapshot({"notes": table}, schema_name=None)
    ).to_prompt_text()
    lines = text.split("\n")
    assert lines[0] == "catalog schema=- tables=1 views=0"
    assert not any(line == "  table evil [BASE_TABLE]" for line in lines)
    assert len(lines) == 3  # header, table record, one column -- the comment added no line
    assert "\\n" in lines[1] and '\\"' in lines[1] and "\\\\" in lines[1]


def eight_table_catalog():
    """An ordinary eight-table schema: a budget fixture, not a stress fixture.

    One tenant directory plus seven tenant-owned tables, so the foreign keys
    resolve inside the fixture and the count is exactly eight.
    """
    tables = {}
    tables["tenants"] = make_table(
        "tenants",
        TableType.BASE_TABLE,
        [
            make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True),
            make_column("code", 2, "VARCHAR(40)", ColumnNullable.NOT_NULL, comment="short code"),
        ],
        indexes=[
            IndexInfo(
                name="ux_tenants_code",
                table_name="tenants",
                is_unique=True,
                columns=[IndexColumnInfo("code")],
            )
        ],
        comment="Tenant directory",
    )
    for index in range(1, 8):
        name = f"table_{index}"
        columns = [
            make_column("id", 1, "INTEGER", ColumnNullable.NOT_NULL, True),
            make_column("tenant_id", 2, "INTEGER", ColumnNullable.NOT_NULL),
            make_column("name", 3, "VARCHAR(120)", ColumnNullable.NULLABLE, comment="display name"),
            make_column("amount", 4, "DECIMAL(12,2)", ColumnNullable.NOT_NULL),
            make_column("created_at", 5, "TIMESTAMP WITH TIME ZONE", ColumnNullable.NOT_NULL),
            make_column("updated_at", 6, "TIMESTAMP WITH TIME ZONE"),
        ]
        indexes = [
            IndexInfo(
                name=f"ix_{name}_tenant_name",
                table_name=name,
                columns=[IndexColumnInfo("tenant_id"), IndexColumnInfo("name")],
            ),
            IndexInfo(
                name=f"ux_{name}_tenant_id",
                table_name=name,
                is_unique=True,
                columns=[IndexColumnInfo("tenant_id", is_descending=False), IndexColumnInfo("id")],
            ),
        ]
        foreign_keys = [
            IntrospectionForeignKeyInfo(
                name=f"fk_{name}_tenant",
                table_name=name,
                columns=["tenant_id"],
                referenced_table="tenants",
                referenced_columns=["id"],
            )
        ]
        tables[name] = make_table(
            name,
            TableType.BASE_TABLE,
            columns,
            indexes=indexes,
            foreign_keys=foreign_keys,
            comment=f"Rows owned by a tenant ({index})",
        )
    return CatalogView.from_snapshot(make_snapshot(tables))


def test_eight_table_prompt_text_fits_the_documented_budget():
    catalog = eight_table_catalog()
    text = catalog.to_prompt_text()
    size = len(text.encode("utf-8"))
    assert size <= PROMPT_BUDGET
    assert size <= CatalogView.PROMPT_TEXT_MAX_CHARS
    assert size > 0
    assert len(catalog.tables) == 8
    assert CatalogView.from_dict(catalog.to_dict()) == catalog


def test_projected_types_are_the_documented_value_objects(catalog):
    """The projection is typed, frozen values -- not dicts and not the snapshot."""
    customers = table_by_name(catalog, "customers")
    assert isinstance(customers, CatalogTable)
    assert all(isinstance(column, CatalogColumn) for column in customers.columns)
    assert all(isinstance(index, CatalogIndex) for index in customers.indexes)
    assert all(isinstance(foreign_key, CatalogForeignKey) for foreign_key in customers.foreign_keys)
    with pytest.raises(dataclasses.FrozenInstanceError):
        customers.name = "renamed"  # frozen: a projection is a value
