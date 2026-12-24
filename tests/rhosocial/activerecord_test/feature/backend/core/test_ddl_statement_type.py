# tests/rhosocial/activerecord_test/feature/backend/core/test_ddl_statement_type.py
"""A DDL statement node reports ``DDL``, and the registry proves it does.

A DDL named query has to be executable on its own: the named-expression CLI
refuses any expression that is not ``Executable`` and classifies the rest as
clauses. The answer belongs to the statement family rather than to each class,
so the claim is checked against every kind the artifact registry publishes:
a DDL node added without the family base fails here instead of printing
"(not executable)" in the field.
"""

import importlib
import pkgutil
import sys
import types

import pytest

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    CreateTableStatement,
    DDLStatement,
    Executable,
    QueryStatement,
)
from rhosocial.activerecord.backend.expression.types import VarCharType
from rhosocial.activerecord.backend.expression_registry import CORE_EXPRESSION_REGISTRY
from rhosocial.activerecord.backend.named_expression.resolver import (
    NamedExpressionResolver,
    _classify,
)
from rhosocial.activerecord.backend.schema import StatementType

pytestmark = [pytest.mark.feature, pytest.mark.backend]

STATEMENTS = "rhosocial.activerecord.backend.expression.statements"

#: A lower bound on the family, so a scan that stopped reaching the modules
#: cannot report "no offenders" and look clean.
MIN_DDL_STATEMENTS = 30


def _dummy_dialect():
    from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect

    return DummyDialect()


def _declared_formatter(cls):
    """The formatter a class declares for itself, or ``None``.

    A node ties itself to its category by the formatter it declares; a
    statement declares ``format_<verb>_statement``. Reading the declaration
    (rather than the class name) is what makes this a statement probe instead
    of a spelling guess.
    """
    attribute = cls.__dict__.get("format_method")
    if isinstance(attribute, property) and attribute.fget is not None:
        return attribute.fget(cls)
    return None


def _ddl_families():
    """Statement modules that may declare DDL vocabulary.

    A module qualifies when its leaf says ``ddl_`` -- the module name is the
    framework's own statement that this is DDL -- or when it already declares a
    member of the family (which is how the SQL/PGQ statements in ``graph`` are
    reached).
    """
    root = importlib.import_module(STATEMENTS)
    found = []
    for _, name, _ in pkgutil.iter_modules(root.__path__, STATEMENTS + "."):
        module = importlib.import_module(name)
        leaf = name.rsplit(".", 1)[-1]
        declares_family = any(
            isinstance(value, type)
            and value is not DDLStatement
            and issubclass(value, DDLStatement)
            and value.__module__ == name
            for value in vars(module).values()
        )
        if leaf.startswith("ddl_") or declares_family:
            found.append(name)
    return found


def _ddl_statement_candidates():
    """Classes those modules declare as standalone statements."""
    candidates = []
    for name in _ddl_families():
        module = importlib.import_module(name)
        for value in vars(module).values():
            if not isinstance(value, type) or value.__module__ != name:
                continue
            if value is DDLStatement or getattr(value, "__abstractmethods__", None):
                continue
            formatter = _declared_formatter(value)
            if formatter is None or not formatter.endswith("_statement"):
                continue
            candidates.append(value)
    return candidates


def test_the_scan_reaches_the_ddl_statements():
    """An empty candidate list would make every claim below vacuous."""
    candidates = _ddl_statement_candidates()
    assert len(candidates) >= MIN_DDL_STATEMENTS, sorted(c.__name__ for c in candidates)


def test_every_registered_ddl_kind_reports_ddl():
    """Read off the registry: a DDL kind's class answers ``DDL``."""
    registry = CORE_EXPRESSION_REGISTRY
    ddl_classes = [
        registry.resolve_node(kind)
        for kind in registry.node_kinds()
        if issubclass(registry.resolve_node(kind), DDLStatement)
    ]
    assert len(ddl_classes) >= MIN_DDL_STATEMENTS
    for cls in ddl_classes:
        assert cls.statement_type is StatementType.DDL, cls.__name__


def test_no_statement_in_a_ddl_family_misses_the_family():
    """A new DDL statement cannot silently stay a clause.

    Every registered node a DDL module declares as a statement must be that
    module's kind of node: a member of the family, answering ``DDL``.
    """
    registry = CORE_EXPRESSION_REGISTRY
    offenders = []
    for cls in _ddl_statement_candidates():
        if cls.kind() not in registry.node_kinds():
            continue
        if not issubclass(cls, DDLStatement):
            offenders.append(f"{cls.__module__}.{cls.__name__} is not a DDLStatement")
        elif cls.statement_type is not StatementType.DDL:
            offenders.append(f"{cls.__name__} reports {cls.statement_type.name}")
    assert not offenders, "\n".join(offenders)


def test_a_ddl_statement_satisfies_the_executable_protocol():
    dialect = _dummy_dialect()
    statement = CreateTableStatement(dialect, Table(dialect, "users"), [])
    assert isinstance(statement, Executable)
    assert statement.statement_type is StatementType.DDL
    sql, params = statement.to_sql()
    assert sql.startswith("CREATE TABLE")
    assert params == ()


def test_a_ddl_fragment_is_still_a_clause():
    """Only standalone statements are executable; clauses stay fragments."""
    dialect = _dummy_dialect()
    fragment = ColumnDefinition(dialect, "name", VarCharType(dialect, 255))
    assert not isinstance(fragment, Executable)
    assert _classify(fragment) == ["CLAUSE"]


def test_a_dql_node_still_reports_dql():
    from rhosocial.activerecord.backend.expression import Parameter

    dialect = _dummy_dialect()
    query = QueryStatement(dialect, [Parameter(dialect, 1)])
    assert isinstance(query, Executable)
    assert query.statement_type is StatementType.DQL
    assert _classify(query) == ["DQL"]


def test_a_ddl_named_query_resolves_and_classifies_as_ddl(monkeypatch):
    module = types.ModuleType("ddl_statement_type_fixture")

    def create_users(dialect):
        """Create the users table."""
        return CreateTableStatement(dialect, Table(dialect, "users"), [])

    module.create_users = create_users
    monkeypatch.setitem(sys.modules, "ddl_statement_type_fixture", module)

    dialect = _dummy_dialect()
    expression = (
        NamedExpressionResolver("ddl_statement_type_fixture.create_users")
        .load()
        .execute(dialect, {})
    )
    assert isinstance(expression, Executable)
    assert _classify(expression) == ["DDL"]
    sql, _params = expression.to_sql()
    assert sql.startswith("CREATE TABLE")
