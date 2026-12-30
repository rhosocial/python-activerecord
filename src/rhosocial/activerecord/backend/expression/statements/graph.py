# src/rhosocial/activerecord/backend/expression/graph.py
"""
SQL Graph Query (MATCH) expression building blocks.

Implements SQL/PGQ (Property Graph Query) standard as defined in
SQL 2023 (ISO/IEC 9075-16:2023) for querying property graphs.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple, Union, TYPE_CHECKING

from ..bases.bases import BaseExpression
from .executable import DDLStatement
from rhosocial.activerecord.backend.expression.objects.relation import EdgeTable
from rhosocial.activerecord.backend.expression.objects.relation import Table
from rhosocial.activerecord.backend.expression.objects.graph import PropertyGraph
from rhosocial.activerecord.backend.expression.objects.relation import NodeTable
from rhosocial.activerecord.backend.expression.sources.base import TableSource

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase
    from ..query_parts.query_parts import WhereClause


class GraphEdgeDirection(str, Enum):
    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__
    """Specifies the direction of an edge in a graph pattern according to SQL 2023 standard."""

    LEFT = "<-"  # Left-directed: <-[edge]-
    RIGHT = "->"  # Right-directed: -[edge]->
    ANY = "<->"  # Bidirectional: <-[edge]->
    NONE = "-"  # Undirected: -[edge]-


class GraphVertex(BaseExpression):
    """Represents a vertex in a graph pattern according to SQL 2023 standard."""

    #: An anonymous vertex has no variable name; ``None`` is that value, not a
    #: missing field.
    NULLABLE_REQUIRED = frozenset({"variable"})

    def __init__(self, dialect: "SQLDialectBase", variable: Optional[str],
                 table: "NodeTable",
                 where: Optional["WhereClause"] = None):

        super().__init__(dialect)
        self.variable = variable
        self.table = table
        self.where = where

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_graph_vertex"


class GraphEdge(BaseExpression):
    """Represents an edge in a graph pattern."""

    def __init__(self, dialect: "SQLDialectBase",
                 variable: Optional[str] = None,
                 table: Optional["EdgeTable"] = None,
                 direction: GraphEdgeDirection = GraphEdgeDirection.RIGHT):

        super().__init__(dialect)
        self.variable = variable
        self.table = table
        self.direction = direction

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_graph_edge"


class QuantifiedPath(BaseExpression):
    """A variable-length (quantified) graph edge path pattern.

    Represents SQL/PGQ quantified path patterns such as:
    - ``-[e IS "label"]+``  (one or more)
    - ``-[e IS "label"]*``  (zero or more)
    - ``-[e IS "label"]{2,5}``  (between 2 and 5)

    Not all SQL dialects support quantified paths; they are a SQL/PGQ
    standard feature.  Dialects that implement this capability must
    override :meth:`format_quantified_path`.
    """

    def __init__(self, dialect: "SQLDialectBase",
                 edge: "GraphEdge",
                 min_repeats: Optional[int] = None,
                 max_repeats: Optional[int] = None):

        super().__init__(dialect)
        self.edge = edge
        self.min_repeats = min_repeats
        self.max_repeats = max_repeats

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_quantified_path"


class PathPattern(BaseExpression):
    """A single graph path pattern within a MATCH clause.

    Wraps a sequence of vertices, edges, and quantified paths into one
    logical pattern.  When a :class:`MatchClause` holds multiple
    ``PathPattern`` instances they are rendered as comma-separated
    patterns (``MATCH p1, p2``).

    .. code-block:: python

        p1 = PathPattern(dialect, a, e1, b)
        p2 = PathPattern(dialect, b, e2, c)
        match = MatchClause(dialect, p1, p2)
        # -> MATCH (a)-[e1]->(b), (b)-[e2]->(c)
    """

    def __init__(self, dialect: "SQLDialectBase",
                 *path: Union["GraphVertex", "GraphEdge", "QuantifiedPath"]):

        super().__init__(dialect)
        self.path = list(path)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_path_pattern"


class MatchClause(BaseExpression):
    """Represents a MATCH clause with one or more path patterns.

    Accepts either a flat sequence of vertices/edges (legacy single-path
    API) or one or more explicit :class:`PathPattern` instances for
    comma-separated multi-pattern support.

    .. code-block:: python

        # Single path (legacy API)
        MatchClause(dialect, a, e, b)
        # -> MATCH (a)-[e]->(b)

        # Multiple comma-separated patterns
        MatchClause(dialect, PathPattern(dialect, a, e, b),
                           PathPattern(dialect, b, f, c))
        # -> MATCH (a)-[e]->(b), (b)-[f]->(c)
    """

    def __init__(self, dialect: "SQLDialectBase",
                 *args: Union["PathPattern", "GraphVertex", "GraphEdge", "QuantifiedPath"]):

        super().__init__(dialect)
        # Keep the raw constructor arguments so that the introspection-based
        # get_params() (and therefore serialization round-trip) can rebuild
        # an equivalent instance.
        self.args = list(args)
        if len(args) > 0 and isinstance(args[0], PathPattern):
            self.patterns = list(args)
        else:
            self.patterns = [PathPattern(dialect, *args)]

    @property
    def path(self) -> List[Union["GraphVertex", "GraphEdge", "QuantifiedPath"]]:
        """Backward-compatible access to the first (or only) pattern's elements.

        For single-pattern ``MatchClause`` instances this returns the flat
        element list as the previous ``.path`` attribute did.  Raises
        ``ValueError`` when multiple patterns are present.
        """
        if len(self.patterns) != 1:
            raise ValueError(
                "MatchClause.path is ambiguous when multiple patterns exist; "
                "use MatchClause.patterns instead."
            )
        return self.patterns[0].path

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_match_clause"


@dataclass
class GraphColumn:
    """A single column definition in a GRAPH_TABLE COLUMNS clause.

    A value object rather than an expression: it does not render, it names a
    property of a graph variable. It is a dataclass so the serializer can see its
    fields -- a plain class serializes to ``null``, which empties the whole
    COLUMNS clause on a JSON round-trip without complaining.
    """

    variable: str
    property_name: str
    alias: Optional[str] = None


class ColumnsClause(BaseExpression):
    """Represents the COLUMNS clause in a GRAPH_TABLE expression."""

    def __init__(self, dialect: "SQLDialectBase", *columns: GraphColumn):

        super().__init__(dialect)
        self.columns = list(columns)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_graph_columns_clause"


class GraphTableExpression(TableSource, BaseExpression):
    """Represents a GRAPH_TABLE (graph MATCH ... COLUMNS (...)) expression.

    Acts as a FROM clause item, producing a tabular result set from graph pattern matching."""

    def __init__(self, dialect: "SQLDialectBase", graph: "PropertyGraph",
                 match: MatchClause, columns: ColumnsClause,
                 alias: Optional[str] = None):

        super().__init__(dialect)
        self.graph = graph
        self.match = match
        self.columns = columns
        self.alias = alias

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_graph_table_expression"


class TablePropertiesClause(BaseExpression):
    """Represents the PROPERTIES clause in a vertex/edge table definition.

    Renders: PROPERTIES (columns) | PROPERTIES ALL COLUMNS | PROPERTIONS NONE

    When columns is None, renders PROPERTIES ALL COLUMNS.
    When columns is an empty list, renders PROPERTIES NONE.
    When columns is a non-empty list, renders PROPERTIES (col1, col2, ...)."""

    def __init__(self, dialect: "SQLDialectBase",
                 columns: Optional[List[str]] = None):

        super().__init__(dialect)
        self.columns = columns  # None = ALL COLUMNS, [] = NONE, [...] = specific

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_table_properties_clause"


class VertexTable(BaseExpression):
    """Represents a vertex table definition in CREATE PROPERTY GRAPH.

    Renders: table [AS alias] [LABEL l1 [LABEL l2 ...]] [KEY (cols)] [PROPERTIES ...]"""

    def __init__(self, dialect: "SQLDialectBase", table: "NodeTable",
                 labels: Optional[List[str]] = None,
                 key_columns: Optional[List[str]] = None,
                 properties: Optional["TablePropertiesClause"] = None,
                 alias: Optional[str] = None):

        super().__init__(dialect)
        self.table = table
        self.labels = labels
        self.key_columns = key_columns
        self.properties = properties
        self.alias = alias

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_vertex_table"


class EdgeTableDefinition(BaseExpression):
    """Represents an edge table definition in CREATE PROPERTY GRAPH.

    Renders: table [AS alias] [KEY (cols)] SOURCE KEY (cols) [REFERENCES t (c)]
            DESTINATION KEY (cols) [REFERENCES t (c)] [LABEL ...] [PROPERTIES ...]

    Named ``...Definition`` because it is the definition, not the table: the
    table it names is a relation object (:class:`~..objects.relation.EdgeTable`,
    a sibling of ``Table``), and the two were previously both called
    ``EdgeTable`` — one name, two contracts, and therefore one derived kind for
    two different things (§4.11.1)."""

    def __init__(self, dialect: "SQLDialectBase", table: "EdgeTable",
                 source_key: List[str], destination_key: List[str],
                 key_columns: Optional[List[str]] = None,
                 references_source: Optional[Tuple[Table, List[str]]] = None,
                 references_destination: Optional[Tuple[Table, List[str]]] = None,
                 labels: Optional[List[str]] = None,
                 properties: Optional["TablePropertiesClause"] = None,
                 alias: Optional[str] = None):

        super().__init__(dialect)
        self.table = table
        self.source_key = source_key
        self.destination_key = destination_key
        self.key_columns = key_columns
        for reference in (references_source, references_destination):
            if reference is None:
                continue
            if (
                not isinstance(reference, tuple)
                or len(reference) != 2
                or not isinstance(reference[0], Table)
                or not isinstance(reference[1], (list, tuple))
            ):
                raise TypeError(
                    "EdgeTableDefinition references must be a (Table, columns) "
                    f"pair, got {reference!r}"
                )
        self.references_source = references_source
        self.references_destination = references_destination
        self.labels = labels
        self.properties = properties
        self.alias = alias

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_edge_table_definition"


class CreatePropertyGraphStatement(DDLStatement):
    """Represents a CREATE PROPERTY GRAPH DDL statement."""

    def __init__(self, dialect: "SQLDialectBase", graph: "PropertyGraph",
                 vertex_tables: List[VertexTable],
                 edge_tables: Optional[List[EdgeTableDefinition]] = None,
                 if_not_exists: bool = False,
                 ):
        super().__init__(dialect)
        self.graph = graph
        self.vertex_tables = vertex_tables
        self.edge_tables = edge_tables or []
        self.if_not_exists = if_not_exists

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_create_property_graph_statement"


class DropPropertyGraphStatement(DDLStatement):
    """Represents a DROP PROPERTY GRAPH DDL statement."""

    def __init__(self, dialect: "SQLDialectBase", graph: "PropertyGraph",
                 if_exists: bool = False, cascade: bool = False,
                 ):
        super().__init__(dialect)
        self.graph = graph
        self.if_exists = if_exists
        self.cascade = cascade

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_drop_property_graph_statement"


class AlterPropertyGraphAction(str, Enum):
    """The verb of an ``ALTER PROPERTY GRAPH`` statement."""

    __str__ = str.__str__

    ADD = "ADD"
    DROP = "DROP"


class AlterPropertyGraphTarget(str, Enum):
    """Which table role an ``ALTER PROPERTY GRAPH`` statement addresses."""

    __str__ = str.__str__

    TABLES = "TABLES"
    VERTEX_TABLES = "VERTEX TABLES"
    EDGE_TABLES = "EDGE TABLES"


class AlterPropertyGraphStatement(DDLStatement):
    """Represents an ALTER PROPERTY GRAPH DDL statement."""

    def __init__(self, dialect: "SQLDialectBase", graph: "PropertyGraph",
                 action: Union[AlterPropertyGraphAction, str],
                 target: Union[AlterPropertyGraphTarget, str],
                 vertex_tables: Optional[List[VertexTable]] = None,
                 edge_tables: Optional[List[EdgeTableDefinition]] = None,
                 ):
        super().__init__(dialect)
        try:
            self.action = AlterPropertyGraphAction(str(action).upper())
        except ValueError as exc:
            raise ValueError(f"Invalid ALTER PROPERTY GRAPH action: {action!r}") from exc
        try:
            self.target = AlterPropertyGraphTarget(str(target).upper())
        except ValueError as exc:
            raise ValueError(f"Invalid ALTER PROPERTY GRAPH target: {target!r}") from exc
        self.graph = graph
        self.vertex_tables = vertex_tables or []
        self.edge_tables = edge_tables or []

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_alter_property_graph_statement"
