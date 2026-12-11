# docs/examples/migration/02_migrator_across_backends.py
"""One ActiveRecord, one migration manager, the same chain on every backend.

The model only declares facts.  ``Model.migrator(dialect=...)`` builds the
statements and the plan; the backend's suggestions decide the order, the
inline-vs-split layout and what a failure may promise.  Nothing here connects
to a server: the dialects are enough to plan, and the final block executes the
same plan on in-memory SQLite.

Run it with any set of installed backend packages; an uninstalled dialect is
skipped by name.
"""

from typing import Annotated, Optional

from rhosocial.activerecord.base import UseIndex
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.backend.impl.sqlite.config import SQLiteConnectionConfig
from rhosocial.activerecord.model import ActiveRecord


class DemoAccount(ActiveRecord):
    """The declared start point: one indexed column, one generated key."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: Annotated[str, UseIndex("ix_demo_accounts_name")]
    balance: float = 0.0


class DemoAccountV1(ActiveRecord):
    """The previous state: no email column."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: Annotated[str, UseIndex("ix_demo_accounts_name")]
    balance: float = 0.0


class DemoAccountV2(ActiveRecord):
    """The next state: adds the email column."""

    __primary_key__ = "id"

    @classmethod
    def table_name(cls) -> str:
        return "demo_accounts"

    id: Optional[int] = None
    name: Annotated[str, UseIndex("ix_demo_accounts_name")]
    balance: float = 0.0
    email: Optional[str] = None


DIALECTS = (
    ("SQLite", "sqlite", "SQLiteDialect"),
    ("MySQL", "mysql", "MySQLDialect"),
    ("MariaDB", "mariadb", "MariaDBDialect"),
    ("PostgreSQL", "postgres", "PostgresDialect"),
    ("Oracle", "oracle", "OracleDialect"),
    ("SQL Server", "sqlserver", "SQLServerDialect"),
    ("Firebird", "firebird", "FirebirdDialect"),
    ("ClickHouse", "clickhouse", "ClickHouseDialect"),
    ("BigQuery", "bigquery", "BigQueryDialect"),
    ("Snowflake", "snowflake", "SnowflakeDialect"),
)


def _dialect(module_name, class_name):
    module = __import__(
        f"rhosocial.activerecord.backend.impl.{module_name}.dialect",
        fromlist=[class_name],
    )
    return getattr(module, class_name)()


def _render(statement) -> str:
    """Render one planned statement, or show the backend's refusal."""
    try:
        return statement.to_sql()[0]
    except Exception as exc:
        first_line = str(exc).splitlines()[0] if str(exc) else ""
        return f"REFUSED ({type(exc).__name__}): {first_line}"


def _show(label, plan):
    print(f"  {label} roles   : {[role.value for role in plan.step_roles]}")
    print(f"  {label} policy  : {plan.failure_policy.value}")
    if plan.advisories:
        print(f"  {label} advisory: {[item.value for item in plan.advisories]}")
    for statement in plan.statements:
        print(f"    -> {_render(statement)}")


def main():
    print("=== Plan only: one declaration, one manager, ten dialects ===")
    for label, module_name, class_name in DIALECTS:
        try:
            dialect = _dialect(module_name, class_name)
        except Exception:
            print(f"\n== {label} == (backend package not installed; skipped)")
            continue

        print(f"\n== {label} ==")
        manager = DemoAccount.migrator(dialect=dialect)
        create = manager.create_table_plan()
        _show("create", create)

        drop = DemoAccount.migrator(dialect=dialect).drop_table_plan()
        _show("drop  ", drop)

        # The manager's model is the target; the argument is the source.
        alter = DemoAccountV2.migrator(dialect=dialect)
        change = alter.alter_table_plan(DemoAccountV1)
        print(f"  alter  statements: {len(change.statements)}")
        for statement in change.statements:
            print(f"    -> {_render(statement)}")
        try:
            executable = alter.alter_table_ddl_plan(DemoAccountV1)
        except Exception as exc:
            print(f"  alter  execution refused: {type(exc).__name__}")
            continue
        print(f"  alter  executable: {len(executable.statements)} statement(s)")

    print("\n=== Execute the same chain on in-memory SQLite ===")
    backend = SQLiteBackend(SQLiteConnectionConfig(database=":memory:"))
    backend.connect()
    try:
        created = DemoAccount.migrator(backend=backend).create_table()
        print(f"  create: {created.count} statement(s), {created.failure_policy.value}")
        altered = DemoAccountV2.migrator(backend=backend).alter_table(DemoAccountV1)
        print(f"  alter : {altered.count} statement(s)")
        dropped = DemoAccountV2.migrator(backend=backend).drop_table()
        print(f"  drop  : {dropped.count} statement(s)")
        print(
            f"  table exists afterwards: " f"{backend.introspector.table_exists('demo_accounts')}"
        )
    finally:
        backend.disconnect()


if __name__ == "__main__":
    main()
