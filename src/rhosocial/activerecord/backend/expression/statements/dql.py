# src/rhosocial/activerecord/backend/expression/statements/dql.py
"""DQL (Data Query Language) statement expressions."""

from enum import Enum
from typing import TYPE_CHECKING, List, Optional, Sequence, Union

from ...schema import StatementType
from ..bases.bases import BaseExpression, SQLPredicate, SQLValue
from ..sources.subquery import Subquery
from ..bases.mixins import ArithmeticMixin, ComparisonMixin
from rhosocial.activerecord.backend.expression.objects.relation import Table
from ..query_parts.query_parts import (
    ForUpdateClause,
    GroupByHavingClause,
    LimitOffsetClause,
    OrderByClause,
    QualifyClause,
    WhereClause,
)
from ..sources.query_sources import LateralExpression, SetOperationKind
from rhosocial.activerecord.backend.expression.sources.base import TableSource
from ._types import FromSourceType

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


# region Query Statement
class SelectModifier(str, Enum):
    """
    Specifies the SELECT clause modifier to apply to the result set.

    This enumeration allows controlling duplicate row inclusion in query results.
    Note that ALL is often the default behavior in SQL and may be omitted in
    the generated SQL depending on the dialect's requirements.

    ``str`` so a member *is* the word it carries and the SQL keyword is written
    by the formatter. Being a plain ``Enum`` used to make this value unwritable:
    a ``QueryStatement`` carrying ``select_modifier`` raised from the artifact
    encoder, so ``SELECT DISTINCT`` -- one of the most ordinary queries there is
    -- could not be captured at all. The values are lowercase words for the same
    reason :class:`~..query_parts.JoinType` has them: the artifact is
    language-neutral and the keyword belongs to the dialect.
    """

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    DISTINCT = "distinct"
    ALL = "all"

    @property
    def keyword(self) -> str:
        """The SQL keyword this modifier writes. Never in the artifact."""
        return self.value.upper()


class QueryStatement(ArithmeticMixin, ComparisonMixin, SQLValue):
    """
    Represents a complete SELECT query expression with all clauses supported by the framework.

    This class encapsulates a full SQL SELECT statement structure, offering comprehensive
    support for various SQL clauses including SELECT modifiers, complex FROM clauses with
    joins and subqueries, filtering, grouping, window functions, and locking mechanisms.

    The class validates inter-clause dependencies (e.g., HAVING requires GROUP BY) and
    delegates SQL generation to the configured dialect for database-specific syntax.

    Example Usage:
        # Basic SELECT query
        query = QueryStatement(
            dialect,
            select=[Column(dialect, "id"), Column(dialect, "name")],
            from_=NamedRelationRef(dialect, Table(dialect, "users")),
            where=WhereClause(dialect, condition=Column(dialect, "status") == Parameter(dialect, "active"))
        )

        # Scalar SELECT query - selecting constants or function results without FROM
        scalar_query = QueryStatement(
            dialect,
            select=[Parameter(dialect, 1)]  # Equivalent to SELECT 1;
        )

        now_query = QueryStatement(
            dialect,
            select=[FunctionCall(dialect, "NOW")]  # Equivalent to SELECT NOW();
        )

        # SELECT with DISTINCT and complex clauses
        query = QueryStatement(
            dialect,
            select=[Column(dialect, "category"), FunctionCall(dialect, "COUNT", Column(dialect, "id"))],
            from_=NamedRelationRef(dialect, Table(dialect, "products")),
            where=WhereClause(dialect, condition=Column(dialect, "price") > Parameter(dialect, 100)),
            group_by_having=GroupByHavingClause(
                dialect, group_by=[Column(dialect, "category")],
                having=FunctionCall(dialect, "COUNT", Column(dialect, "id")) > Parameter(dialect, 5)
            ),
            order_by=OrderByClause(dialect, expressions=[(Column(dialect, "category"), "ASC")]),
            limit_offset=LimitOffsetClause(dialect, limit=10),
            select_modifier=SelectModifier.DISTINCT
        )

        # Simple aggregate functions
        count_query = QueryStatement(
            dialect,
            select=[FunctionCall(dialect, "COUNT", Column(dialect, "id"))],  # COUNT(id)
            from_=NamedRelationRef(dialect, Table(dialect, "users"))
        )

        max_price_query = QueryStatement(
            dialect,
            select=[FunctionCall(dialect, "MAX", Column(dialect, "price"))],  # MAX(price)
            from_=NamedRelationRef(dialect, Table(dialect, "products"))
        )

        # Window functions using the window function classes
        # Example of using window functions - ROW_NUMBER() with PARTITION BY
        window_spec = WindowSpecification(
            dialect,
            partition_by=[Column(dialect, "department")],
            order_by=[(Column(dialect, "salary"), "DESC")]
        )
        window_func = FunctionCall(dialect, "ROW_NUMBER", window_spec=window_spec, alias="row_num")

        window_query = QueryStatement(
            dialect,
            select=[
                Column(dialect, "employee_name"),
                Column(dialect, "department"),
                Column(dialect, "salary"),
                window_func  # Window function call
            ],
            from_=NamedRelationRef(dialect, Table(dialect, "employees")),
            order_by=OrderByClause(
                dialect, expressions=[Column(dialect, "department"), (Column(dialect, "row_num"), "ASC")]
            )
        )

        # Query with FOR UPDATE clause
        lock_query = QueryStatement(
            dialect,
            select=[Column(dialect, "id"), Column(dialect, "status")],
            from_=NamedRelationRef(dialect, Table(dialect, "orders")),
            where=WhereClause(dialect, condition=Column(dialect, "status") == Parameter(dialect, "pending")),
            for_update=ForUpdateClause(
                dialect,
                of_columns=[Column(dialect, "id")],
                nowait=True
            )
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        select: List["BaseExpression"],  # SELECT clause - required, list of selected expressions
        from_: Optional[
            Union[  # FROM clause - optional, but determines the nature of the query
                FromSourceType,  # Single data source type
                # List of data source types (for comma-separated FROM clause - implicit CROSS JOIN)
                List[FromSourceType],
            ]
        ] = None,
        where: Optional[
            Union["SQLPredicate", "WhereClause"]
        ] = None,  # WHERE condition or clause object
        group_by_having: Optional[
            "GroupByHavingClause"
        ] = None,  # Combined GROUP BY/HAVING clause object
        order_by: Optional["OrderByClause"] = None,  # ORDER BY clause object
        qualify: Optional["QualifyClause"] = None,  # QUALIFY clause object
        limit_offset: Optional["LimitOffsetClause"] = None,  # Combined LIMIT/OFFSET clause object
        for_update: Optional["ForUpdateClause"] = None,  # FOR UPDATE clause object
        select_modifier: Optional[
            SelectModifier
        ] = None,  # SELECT modifier - DISTINCT|ALL, None means no modifier
    ):
        """
        Initialize a QueryStatement instance with the specified query components.

        This class provides a comprehensive implementation of SQL SELECT statements with support for
        all major SQL clauses through dedicated clause objects. This approach allows for better
        encapsulation and validation of clause-specific requirements (e.g. HAVING requiring GROUP BY).

        Args:
            dialect: The SQL dialect instance that determines query generation rules
            select: List of expressions to select (required). At least one expression must be provided.
            from_: Source of data for the query (optional). Can be a table, subquery, join, etc.
                   Note: When using a single source, pass the expression directly (e.g., NamedRelationRef).
                   When using multiple sources, you can either:
                   1. Pass a list of expressions (equivalent to comma-separated tables in
                      FROM clause, creates implicit CROSS JOIN)
                   2. Use JoinClause to explicitly define join conditions between tables
            where: WHERE clause object with the filtering condition (optional).
            group_by_having: Combined GROUP BY/HAVING clause object (optional). Handles validation
                           that HAVING requires GROUP BY within the clause object.
            order_by: ORDER BY clause object with the ordering specifications (optional).
            qualify: QUALIFY clause object with the filtering condition for window functions (optional).
            limit_offset: Combined LIMIT/OFFSET clause object (optional). Handles validation
                                that OFFSET requires LIMIT within the clause object.
            for_update: FOR UPDATE clause object with the locking specification (optional).
            select_modifier: Modifier for the SELECT clause (optional). Options: DISTINCT, ALL.

        Raises:
            ValueError: If HAVING is provided without GROUP BY (validated within GroupByHavingClause)
                      If OFFSET is provided without LIMIT (validated by dialect supports_offset_without_limit)
                      If assignments are empty (though not applicable to QueryStatement)
            TypeError: If from_ parameter is not one of the supported types

        Note:
            - Clause objects handle their own validation (e.g. GroupByHavingClause validates HAVING/GROUP BY dependency)
            - The select_modifier controls duplicate inclusion (DISTINCT removes duplicates, ALL keeps all rows)
            - All SQL clauses are represented by dedicated clause objects for better encapsulation
        """
        super().__init__(dialect)

        # Handle where parameter: accept either a predicate or a WhereClause object
        if where is not None:
            if isinstance(where, WhereClause):
                self.where = where  # Already a WhereClause object
            else:
                # Wrap a predicate in a WhereClause object
                self.where = WhereClause(dialect, condition=where)
        else:
            self.where = None

        # Store other clause objects directly
        self.group_by_having = group_by_having
        self.order_by = order_by
        self.qualify = qualify
        self.limit_offset = limit_offset
        self.for_update = for_update

        # Store basic parameters
        self.select = select or []  # List of expressions to be selected
        self.from_ = from_  # Source of query data (optional)
        self.select_modifier = select_modifier  # SELECT modifier (DISTINCT/ALL), optional

    def validate(self, strict: bool = True) -> None:
        """Validate QueryStatement parameters according to SQL standard.

        Args:
            strict: If True, perform strict validation that may impact performance.
                   If False, skip validation for performance optimization.

        Raises:
            TypeError: If validation fails with incorrect parameter types
        """
        if not strict:
            return

        # Validate select parameter
        if not isinstance(self.select, list):
            raise TypeError(f"select must be a list of expressions, got {type(self.select)}")

        # Validate from_ parameter - should be one of the allowed types
        def _is_valid_from_source(item):
            """Check if an item is a valid FROM source type.

            A ``Table`` is accepted and means the same as a ``NamedRelationRef``
            around it: the caller named an object and did not need an alias or a
            temporal clause. Everything else that yields rows derives from
            :class:`~...expression.sources.TableSource`, so one check covers the
            rest -- subqueries, set operations, joins, VALUES, table functions,
            LATERAL, graph tables and JSON_TABLE alike. A bare string is also a
            legal source, naming the engine's default schema.
            """
            return isinstance(item, (str, Table, Subquery, TableSource))

        if self.from_ is not None:
            if isinstance(self.from_, list):
                # If it's a list, validate each element in the list
                for i, item in enumerate(self.from_):
                    if not _is_valid_from_source(item):
                        raise TypeError(
                            f"from_ list item at index {i} must be one of: str, NamedRelationRef, "
                            f"Subquery, SetOperation, JoinClause, ValuesExpression, "
                            f"TableFunctionExpression, LateralExpression, GraphTableExpression, "
                            f"got {type(item)}"
                        )
            else:
                # For single values, validate using the same helper
                if not _is_valid_from_source(self.from_):
                    raise TypeError(
                        f"from_ must be one of: str, NamedRelationRef, Subquery, SetOperation, "
                        f"JoinClause, list, ValuesExpression, TableFunctionExpression, "
                        f"LateralExpression, GraphTableExpression, got {type(self.from_)}"
                    )
                if isinstance(self.from_, LateralExpression):
                    raise ValueError(
                        "A LATERAL source cannot be the only FROM source: "
                        "it has no left relation to be lateral to."
                    )
            if isinstance(self.from_, list) and self.from_:
                if isinstance(self.from_[0], LateralExpression):
                    raise ValueError(
                        "A LATERAL source cannot be the first item of a FROM list: "
                        "it has no left relation to be lateral to."
                    )

        # Validate where parameter
        if self.where is not None and not isinstance(self.where, (WhereClause, SQLPredicate)):
            raise TypeError(f"where must be WhereClause or SQLPredicate, got {type(self.where)}")

        # Validate group_by_having parameter
        if self.group_by_having is not None and not isinstance(
            self.group_by_having, GroupByHavingClause
        ):
            raise TypeError(
                f"group_by_having must be GroupByHavingClause, got {type(self.group_by_having)}"
            )

        # Validate order_by parameter
        if self.order_by is not None and not isinstance(self.order_by, OrderByClause):
            raise TypeError(f"order_by must be OrderByClause, got {type(self.order_by)}")

        # Validate qualify parameter
        if self.qualify is not None and not isinstance(self.qualify, QualifyClause):
            raise TypeError(f"qualify must be QualifyClause, got {type(self.qualify)}")

        # Validate limit_offset parameter
        if self.limit_offset is not None and not isinstance(self.limit_offset, LimitOffsetClause):
            raise TypeError(
                f"limit_offset must be LimitOffsetClause, got {type(self.limit_offset)}"
            )

        # Validate for_update parameter
        if self.for_update is not None and not isinstance(self.for_update, ForUpdateClause):
            raise TypeError(f"for_update must be ForUpdateClause, got {type(self.for_update)}")

        # Validate select_modifier parameter
        if self.select_modifier is not None and not isinstance(
            self.select_modifier, SelectModifier
        ):
            raise TypeError(
                f"select_modifier must be SelectModifier, got {type(self.select_modifier)}"
            )

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this query expression."""
        return StatementType.DQL

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_query_statement"


# endregion Query Statement


# region Set Operation Statement
class SetOperationStatement(ArithmeticMixin, ComparisonMixin, SQLValue):
    """A compound SELECT: several query parts joined by one set operator.

    The node exists because a ``UNION ALL`` over a column list the *dialect*
    does not know -- an introspection question that aggregates every column
    of a table, for instance -- has no other representation. Each part is a
    real :class:`QueryStatement`, so the projection, the relation, the
    predicates and the bind parameters of every arm are the formatters' to
    decide; this node carries no SQL text of its own beyond the single
    operator word the dialect maps out of ``op``.

    That word is deliberately *not* stored here. ``op`` is a
    :class:`~..query_sources.SetOperationKind` member -- a language-neutral
    word form, never a keyword -- and ``SET_OPERATION_KEYWORD`` on the
    set-operation mixin is the one place a spelling exists. A node carrying
    ``"UNION ALL"`` would put dialect text in the tree, which is the reverse
    of the direction information flows: the tree says what is meant, the
    dialect says how it is spelled.

    This is the *statement* half of the pair. Its sibling
    :class:`~..query_sources.SetOperation` is the *source* half: one binary
    operation that can sit in a FROM clause, nest, and be aliased. The two are
    not the same question. A source models ``FROM (a UNION ALL b) AS x`` --
    exactly two sides, each of which may itself be a set operation -- while a
    statement models an executable compound query whose parts are all queries
    of the same width. An introspector that must ask one question per column
    needs the second shape: folding three arms into two nested binary nodes
    would describe a tree nobody wrote, and would make the arms' order an
    artefact of how the nesting happened to be created.

    Ordering and row limiting of a compound query are statement-level clauses:
    this node carries optional ``order_by`` and ``limit_offset`` fields that
    format after the compound result, gated by the dialect's
    ``supports_set_operation_order_by`` / ``supports_set_operation_limit_offset``
    probes. A locking clause on an arm is governed by
    ``supports_set_operation_for_update`` and by whether the dialect can
    parenthesise compound arms: the formatter wraps the arm when both allow it
    and otherwise refuses with the arm index and the clause named
    (PostgreSQL forbids locking for a compound result and for its inputs).

    Example Usage:
        >>> from rhosocial.activerecord.backend.expression import (
        ...     Column, QueryStatement, SetOperationStatement,
        ... )
        >>> from rhosocial.activerecord.backend.expression.sources.query_sources import (
        ...     SetOperationKind,
        ... )
        >>> parts = [
        ...     QueryStatement(dialect, select=[Column(dialect, "a")]),
        ...     QueryStatement(dialect, select=[Column(dialect, "b")]),
        ...     QueryStatement(dialect, select=[Column(dialect, "c")]),
        ... ]
        >>> SetOperationStatement(
        ...     dialect, op=SetOperationKind.UNION_ALL, parts=parts
        ... ).to_sql()
        ('SELECT "a" UNION ALL SELECT "b" UNION ALL SELECT "c"', ())
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        op: SetOperationKind,
        parts: Sequence["QueryStatement"] = (),
        order_by: Optional[OrderByClause] = None,
        limit_offset: Optional[LimitOffsetClause] = None,
    ):
        """Initialize a set-operation statement.

        Args:
            dialect: The SQL dialect to use for formatting.
            op: The compound operation, as a
                :class:`~..query_sources.SetOperationKind` member. A bare word
                is accepted and parsed, so a caller reading SQL-ish text
                ("union_all") gets the same node one writing the member does.
            parts: The query parts, in the order the operator joins them. Two
                at least for a real compound query; one is legal and formats
                that query alone, and an empty sequence formats nothing -- the
                caller that has nothing to ask should not create the node.
            order_by: Optional ORDER BY clause applied to the compound result.
            limit_offset: Optional LIMIT/OFFSET clause applied to the compound
                result.

        Raises:
            ValueError: If ``op`` is not one of the four word forms.
        """
        super().__init__(dialect)
        self.op = (
            SetOperationKind(op) if isinstance(op, SetOperationKind) else SetOperationKind.parse(op)
        )
        self.parts: List["QueryStatement"] = list(parts)
        self.order_by = order_by
        self.limit_offset = limit_offset

    def validate(self, strict: bool = True) -> None:
        """Validate the parts and statement-level clauses of this compound.

        Args:
            strict: If True, check that every part is a query statement and
                that the optional trailing clauses are the clause types the
                dialect formatter expects. An introspector creates arms in a
                loop, so a part that is not one is a defect worth naming
                rather than a format that quietly spells something else.

        Raises:
            TypeError: If a part is not a :class:`QueryStatement`, or a
                trailing clause is of the wrong type.
        """
        if not strict:
            return
        for index, part in enumerate(self.parts):
            if not isinstance(part, QueryStatement):
                raise TypeError(
                    f"parts[{index}] must be a QueryStatement, got {type(part).__name__}"
                )
        if self.order_by is not None and not isinstance(self.order_by, OrderByClause):
            raise TypeError(
                f"order_by must be OrderByClause, got {type(self.order_by).__name__}"
            )
        if self.limit_offset is not None and not isinstance(
            self.limit_offset, LimitOffsetClause
        ):
            raise TypeError(
                f"limit_offset must be LimitOffsetClause, "
                f"got {type(self.limit_offset).__name__}"
            )

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this query expression."""
        return StatementType.DQL

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_set_operation_statement"


# endregion Set Operation Statement
