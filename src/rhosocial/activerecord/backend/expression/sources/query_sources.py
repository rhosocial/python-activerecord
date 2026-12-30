# src/rhosocial/activerecord/backend/expression/query_sources.py
"""
Data source expressions for SQL queries like VALUES, table functions, lateral joins, and CTEs.

These expression classes represent different types of data sources that can be used
in the FROM clause of a query, including constructed values, table-valued functions,
lateral expressions, and common table expressions.
"""

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, List, Optional, Tuple, Union

from ..bases.bases import BaseExpression, SQLQueryAndParams, SQLValue
from ..sources.subquery import Subquery as Subquery
from ..bases.mixins import ArithmeticMixin, ComparisonMixin
from rhosocial.activerecord.backend.expression.sources.base import TableSource

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase
    from ..types import DataType


class SetOperationKind(str, Enum):
    """The compound-SELECT word forms. The whole legal set, closed.

    ``str`` as the base so a member *is* its word: the word form is the wire
    contract for ``SetOperation.op``, and a member compares and serialises as
    the plain string it is, so nothing downstream has to unwrap it.

    The SQL keyword is **not** here. A keyword is a dialect-layer product and
    the node never carries one; the dialect maps these members onto whatever it
    spells them with.
    """

    UNION = "union"
    UNION_ALL = "union_all"
    INTERSECT = "intersect"
    EXCEPT = "except"

    #: A member *is* the word it carries: str() and f-string interpolation must
    #: yield the value, not ``ClassName.MEMBER``, or the formatted SQL and the
    #: artifact would carry the Python spelling. ``(str, Enum)`` alone does not
    #: give that -- ``Enum.__str__`` wins -- so it is stated here once.
    __str__ = str.__str__

    @classmethod
    def parse(cls, word: str) -> "SetOperationKind":
        """The member for *word*, raising ``ValueError`` if it is not one.

        Case and surrounding space are accepted because a caller writing SQL-ish
        text should not have to know the canonical spelling to get it right; the
        stored form is always the member.
        """
        try:
            return cls(word.strip().lower())
        except ValueError:
            raise ValueError(
                f"op must be one of {', '.join(m.value for m in cls)} (word forms), "
                f"got {word!r}"
            ) from None


class SetOperation(TableSource, BaseExpression):
    """A set operation (UNION, INTERSECT, EXCEPT) between two query sides.

    The node is exactly the wire contract: ``op`` + ``left`` + ``right``.
    ``op`` carries the **word form** of the operation (``union`` / ``union_all``
    / ``intersect`` / ``except``) — SQL symbols are dialect-layer products and
    never enter the node; the ``all_``/``distinct`` flag pair of the former
    ``SetOperationStatement`` is folded into the ``union_all`` word form. The
    dialect formatter maps the word back to the spelling it gates behind the
    ``supports_union`` / ``supports_union_all`` / ``supports_intersect`` /
    ``supports_except`` probes.

    Ordering, row limiting and locking of a compound query belong to the
    statement-level clauses around the set operation, not to this node — the
    former trailing-clause parameters are gone.

    Example Usage:
        # Basic UNION operation
        union_expr = SetOperation(
            dialect,
            op=SetOperationKind.UNION,
            left=QueryStatement(
                dialect,
                select=[Column(dialect, "id"), Column(dialect, "name")],
                from_=NamedRelationRef(dialect, Table(dialect, "users"))
            ),
            right=QueryStatement(
                dialect,
                select=[Column(dialect, "id"), Column(dialect, "name")],
                from_=NamedRelationRef(dialect, Table(dialect, "customers"))
            ),
        )

        # Recursive CTE example using UNION ALL (essential for iterative algorithms like Sudoku solver)
        # Initial query part - base case for recursion
        initial_query = QueryStatement(
            dialect,
            select=[
                Column(dialect, "id"),
                Column(dialect, "parent_id"),
                Column(dialect, "name"),
                Parameter(dialect, 0).as_("level"),  # Starting level
                FunctionCall(
                    dialect, "ARRAY_APPEND", Parameter(dialect, []), Column(dialect, "id")
                ).as_("path")  # Track path
            ],
            from_=NamedRelationRef(dialect, Table(dialect, "nodes")),
            where=ComparisonPredicate(
                dialect,
                "=",
                Column(dialect, "parent_id"),
                Parameter(dialect, None),
            ),  # Root nodes
        )

        # Recursive query part - self-referencing query
        recursive_query = QueryStatement(
            dialect,
            select=[
                Column(dialect, "n.id"),
                Column(dialect, "n.parent_id"),
                Column(dialect, "n.name"),
                FunctionCall(dialect, "+", Column(dialect, "r.level"), Parameter(dialect, 1)).as_("level"),
                FunctionCall(dialect, "ARRAY_APPEND", Column(dialect, "r.path"), Column(dialect, "n.id")).as_("path")
            ],
            from_=[
                NamedRelationRef(dialect, Table(dialect, "nodes"), alias="n"),
                JoinClause(
                    dialect,
                    left_table=NamedRelationRef(dialect, Table(dialect, "recursive_result"), alias="r"),
                    right_table=NamedRelationRef(dialect, Table(dialect, "nodes"), alias="n"),
                    join_type="INNER JOIN",
                    condition=ComparisonPredicate(dialect, "=", Column(dialect, "r.id"), Column(dialect, "n.parent_id"))
                )
            ],
            where=ComparisonPredicate(dialect, "<", Column(dialect, "r.level"), Parameter(dialect, 10))  # Limit depth
        )

        # Combine initial and recursive parts with UNION ALL for recursive CTE
        recursive_union = SetOperation(
            dialect,
            op=SetOperationKind.UNION_ALL,
            left=initial_query,
            right=recursive_query,
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        op: SetOperationKind,
        left: "BaseExpression",
        right: "BaseExpression",
    ):
        """
        Initialize a SetOperation.

        Args:
            dialect: The SQL dialect to use for formatting
            op: The compound operation, as a :class:`SetOperationKind` member.
                A bare word is accepted and parsed; ``all_``/``distinct``
                variants are expressed by ``UNION_ALL``.
            left: The left-hand query expression
            right: The right-hand query expression

        Raises:
            ValueError: If ``op`` is not one of the four word forms.
        """
        super().__init__(dialect)
        self.op = (
            SetOperationKind(op) if isinstance(op, SetOperationKind) else SetOperationKind.parse(op)
        )
        self.left = left
        self.right = right

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_set_operation"


class CTEClause(BaseExpression):
    """Represents a Common Table Expression (CTE) expression (WITH ... AS ...).

    Common Table Expressions (CTEs) allow defining temporary result sets that can be referenced
    within a SELECT, INSERT, UPDATE, or DELETE statement. They are especially useful for
    recursive queries and simplifying complex queries.

    Example Usage:
        # Basic CTE
        cte = CTEClause(
            dialect,
            name="monthly_sales",
            query=QueryStatement(
                dialect,
                select=[Column(dialect, "month"), FunctionCall(dialect, "SUM", Column(dialect, "amount"))],
                from_=NamedRelationRef(dialect, Table(dialect, "sales")),
                group_by_having=GroupByHavingClause(dialect, group_by=[Column(dialect, "month")])
            ),
            columns=["month", "total_sales"]
        )

        # Recursive CTE (for hierarchical data or iterative algorithms like Sudoku solver)
        initial_values = ValuesExpression(
            dialect,
            values=[('1', 1)],  # Starting value
            alias="initial",
            column_names=["value", "level"]
        )

        recursive_query = QueryStatement(
            dialect,
            select=[
                FunctionCall(dialect, "CAST", Column(dialect, "value") + Parameter(dialect, 1), "TEXT"),
                Column(dialect, "level") + Parameter(dialect, 1)
            ],
            from_=[NamedRelationRef(dialect, Table(dialect, "counter"))],  # Reference to CTE itself in recursive case
            where=(Column(dialect, "level") < Parameter(dialect, 10))
        )

        # Combine using SetOperation for recursive CTE
        combined_query = SetOperation(
            dialect,
            op=SetOperationKind.UNION_ALL,
            left=initial_values,
            right=recursive_query,
        )

        # To create a recursive CTE, use WithStatement with recursive=True
        cte = CTEClause(
            dialect,
            name="counter",
            query=combined_query,
            columns=["next_value", "next_level"]
        )

        # Use WithStatement to create the recursive query
        recursive_query = WithStatement(
            dialect,
            query=QueryStatement(
                dialect,
                select=[Column(dialect, "next_value"), Column(dialect, "next_level")],
                from_=NamedRelationRef(dialect, Table(dialect, "counter"))
            ),
            ctes=[cte],
            recursive=True
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        name: str,
        query: Union["BaseExpression", "SQLQueryAndParams"],
        columns: Optional[List[str]] = None,
        materialized: bool = False,
        not_materialized: bool = False,
    ):
        """
        Initialize a CTEClause.

        Args:
            dialect: The SQL dialect to use for formatting
            name: The name of the CTE
            query: The query that defines the CTE. Can be:
                   - A BaseExpression instance (e.g., QueryStatement, Subquery)
                   - A tuple of (sql_string, params) where params can be a list or tuple,
                     though using a tuple is preferred (params will be converted to tuple if list)
            columns: Optional list of column names for the CTE
            materialized: Whether to spell the MATERIALIZED hint
            not_materialized: Whether to spell the NOT MATERIALIZED hint

        Raises:
            ValueError: If both ``materialized`` and ``not_materialized`` are set.
        """
        super().__init__(dialect)
        if materialized and not_materialized:
            raise ValueError("materialized and not_materialized are mutually exclusive options")
        self.name = name
        self.query = query
        self.columns = columns
        self.materialized = materialized
        self.not_materialized = not_materialized

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_cte_clause"


class WithStatement(ArithmeticMixin, ComparisonMixin, SQLValue):
    """A query with a ``WITH`` clause: ``WITH [RECURSIVE] cte [, ...] query``.

    The executable unit of the production -- what ``to_sql()`` yields can
    be sent to the database as is. The ``WITH`` keyword itself is grammar
    structure the formatter emits, not a node; the grammar's other half,
    the query the clause precedes, is :attr:`query`, a sibling expression
    formatted by its own formatter.

    The ``WITH`` side is held here rather than in a separate clause node:
    apart from ``ctes`` and ``recursive`` it has no state, lifecycle, or
    probe family of its own, so a clause node would only add an indirection
    over the same data. A single :class:`CTEClause` does earn a node -- it
    holds independent data (name, columns, materialization hints, its own
    query), consults its own probes, and formats on its own.

    Formatted by the dialect's public ``format_with_statement``, which
    gates on the ``supports_basic_cte`` / ``supports_recursive_cte`` probes
    where the construct is spelled instead of leaving them decorative. With
    no CTE definitions the statement formats the bare query, so a plain
    query needs no wrapper at all. The former ``WithQueryExpression`` --
    whose only difference was the class name -- is retired.

    The value protocols (``SQLValue`` and the arithmetic /
    comparison mixins) stay because a WITH query is still a query: it can
    be a set-operation operand or the body of another CTE.

    Example Usage:
        # Create multiple CTEs
        cte1 = CTEClause(
            dialect,
            name="users_with_orders",
            query=QueryStatement(
                dialect,
                select=[
                    Column(dialect, "u.id"),
                    Column(dialect, "u.name"),
                    FunctionCall(dialect, "COUNT", Column(dialect, "o.id")),
                ],
                from_=[NamedRelationRef(dialect, Table(dialect, "users"), alias="u")],
                where=ComparisonPredicate(
                    dialect, ">", FunctionCall(dialect, "COUNT", Column(dialect, "o.id")), Parameter(dialect, 0)
                ),
            ),
            columns=["user_id", "user_name", "order_count"]
        )

        cte2 = CTEClause(
            dialect,
            name="top_users",
            query=QueryStatement(
                dialect,
                select=[Column(dialect, "user_id"), Column(dialect, "user_name")],
                from_=[NamedRelationRef(dialect, Table(dialect, "users_with_orders"))],
                where=ComparisonPredicate(dialect, '>', Column(dialect, "order_count"), Parameter(dialect, 5))
            ),
            columns=["user_id", "name"]
        )

        # Main query that uses the CTEs
        main_query = QueryStatement(
            dialect,
            select=[Column(dialect, "tu.name"), Column(dialect, "uwo.order_count")],
            from_=[NamedRelationRef(dialect, Table(dialect, "top_users"), alias="tu")],
            where=ComparisonPredicate(dialect, '=', Column(dialect, "tu.user_id"), Column(dialect, "uwo.user_id"))
        )

        # Compose the CTE definitions with the query into one statement
        with_query = WithStatement(
            dialect,
            query=main_query,
            ctes=[cte1, cte2],
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        query: "BaseExpression",
        ctes: List[CTEClause] = (),
        recursive: bool = False,
    ):
        super().__init__(dialect)
        self.query = query
        self.ctes = list(ctes)
        self.recursive = recursive

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_with_statement"


class ValuesExpression(TableSource, BaseExpression):
    """Represents a VALUES clause (row constructor) as a data source.

    This class is commonly used for:
    1. Providing inline data in queries
    2. Creating temporary data sets for CTEs
    3. Inserting multiple rows with specific values
    4. Serving as input for recursive CTEs

    Example Usage:
        # Single row VALUES expression
        values_expr = ValuesExpression(
            dialect,
            values=[(1, "John Doe", "john@example.com")],
            alias="user_data",
            column_names=["id", "name", "email"]
        )

        # Multiple rows VALUES expression
        values_expr = ValuesExpression(
            dialect,
            values=[
                (1, "John Doe", "john@example.com"),
                (2, "Jane Smith", "jane@example.com"),
                (3, "Bob Johnson", "bob@example.com")
            ],
            alias="users",
            column_names=["id", "name", "email"]
        )

        # Using in a CTE (as initial data for recursive queries)
        initial_values = ValuesExpression(
            dialect,
            values=[('1', 1)],  # Starting value for counter
            alias="initial_counter",
            column_names=["value", "level"]
        )

        # Without alias (alias is optional)
        values_expr = ValuesExpression(
            dialect,
            values=[(1, "John Doe", "john@example.com")],
            column_names=["id", "name", "email"]
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        values: List[Tuple[Any, ...]],
        alias: Optional[str] = None,
        column_names: Optional[List[str]] = None,
    ):
        super().__init__(dialect)
        self.values, self.alias, self.column_names = values, alias, column_names

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_values_expression"


class TableFunctionExpression(TableSource, BaseExpression):
    """Represents a table-valued function or array expansion function (e.g., UNNEST, JSON_TABLE).

    Example Usage:
        # With alias
        table_func = TableFunctionExpression(
            dialect,
            "UNNEST",
            ArrayOperation(dialect, [1, 2, 3]),
            alias="numbers",
            column_names=["num"]
        )

        # Without alias (alias is optional)
        table_func = TableFunctionExpression(
            dialect,
            "UNNEST",
            ArrayOperation(dialect, [1, 2, 3]),
            column_names=["num"]
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        func_name: str,
        *args: "BaseExpression",
        alias: Optional[str] = None,
        column_names: Optional[List[str]] = None,
        column_types: Optional[List[str]] = None,
    ):
        super().__init__(dialect)
        self.func_name, self.args, self.alias, self.column_names = (
            func_name,
            list(args),
            alias,
            column_names,
        )
        # Set-returning functions declared as ``SETOF record`` (crosstab,
        # connectby, ...) cannot be typed from their signature. The server needs
        # ``AS alias(col TYPE, ...)``, so a column type list is part of the node
        # rather than a caller-side raw SQL string.
        self.column_types = list(column_types) if column_types else []
        if self.column_types and not self.column_names:
            raise ValueError("column_types requires column_names")

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_table_function_expression"


class LateralExpression(TableSource, BaseExpression):
    """A ``LATERAL`` table source: ``LATERAL <expression> [AS] <alias>``.

    The node is a plain row source. It carries no join phrase and no join
    type: the join around a lateral source belongs to the
    :class:`~...expression.query_parts.JoinClause` that places it on the
    right side (``CROSS JOIN LATERAL ...``, ``LEFT JOIN LATERAL ...`` and so
    on). Formatting the source on its own therefore yields only the ``LATERAL``
    marker, its wrapped expression and the source alias -- never a leading
    ``CROSS JOIN``.

    A lateral source cannot stand alone in a FROM clause, nor as the first
    item of a FROM list: it has no left relation to be lateral to.
    :class:`~...expression.statements.dql.QueryStatement` refuses that shape.

    Example Usage:
        lateral_expr = LateralExpression(
            dialect,
            Subquery(dialect, query_expr),
            alias="lateral_data",
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        expression: "BaseExpression",
        alias: Optional[str] = None,
        alias_need_quote: bool = True,
    ):
        super().__init__(dialect, alias=alias, alias_need_quote=alias_need_quote)
        if not isinstance(expression, BaseExpression):
            raise TypeError(
                "LateralExpression expression must be a BaseExpression, "
                f"got {type(expression).__name__}"
            )
        if getattr(expression, "alias", None) is not None:
            raise ValueError(
                "LateralExpression wraps an unaliased expression: "
                "give the alias to the LateralExpression"
            )
        self.expression = expression

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_lateral_expression"


@dataclass
class JSONTableColumn:
    """A single column of a JSON_TABLE COLUMNS clause (option value object).

    ``data_type`` is the column's type: a type node, or a type name, which
    the framework's name node claims and the grammar validates.  The option
    object itself does not format, but declares the expressions it holds so
    dialect propagation reaches them.
    """

    name: str
    data_type: "Union[str, DataType]"
    path: str

    def expression_children(self):
        """Option-object contract: expressions held by this value object."""
        if isinstance(self.data_type, BaseExpression):
            return [self.data_type]
        return []


class JSONTableExpression(TableSource):
    """Represents a JSON_TABLE function call.

    This is a row source with no catalogue identity: ``JSON_TABLE`` computes rows
    from a document and is never referred to by name again, so it belongs to the
    source tree directly rather than being a named relation. That is why it does
    not inherit :class:`~...expression.sources.NamedRelationRef`.

    Example Usage:
        # With alias
        json_table = JSONTableExpression(
            dialect,
            json_column="json_data",
            path="$[*]",
            columns=[JSONTableColumn("id", "INTEGER", "$.id"), JSONTableColumn("name", "TEXT", "$.name")],
            alias="parsed_json"
        )

        # Without alias (alias is optional)
        json_table = JSONTableExpression(
            dialect,
            json_column="json_data",
            path="$[*]",
            columns=[JSONTableColumn("id", "INTEGER", "$.id"), JSONTableColumn("name", "TEXT", "$.name")]
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        json_column: Union[str, "BaseExpression"],
        path: str,
        columns: List[JSONTableColumn],
        alias: Optional[str] = None,
    ):
        super().__init__(dialect, alias=alias)
        self.json_column, self.path, self.columns = json_column, path, columns

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_json_table_expression"

    @property
    def expression_children(self):
        """Child expressions: the JSON column (if an expression) and each
        column's DataType. JSONTableColumn is an option value object, so its
        held DataType is surfaced here."""
        children = []
        if isinstance(self.json_column, BaseExpression):
            children.append(self.json_column)
        for col in self.columns:
            if isinstance(col.data_type, BaseExpression):
                children.append(col.data_type)
        return children
