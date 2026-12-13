# src/rhosocial/activerecord/backend/dialect/protocols/graphtablesupport.py
"""GraphTableSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression import (
        AlterPropertyGraphStatement,
        ColumnsClause,
        CreatePropertyGraphStatement,
        DropPropertyGraphStatement,
        EdgeTableDefinition,
        GraphTableExpression,
        TablePropertiesClause,
        VertexTable,
    )


@runtime_checkable
class GraphTableSupport(Protocol):
    """Protocol for GRAPH_TABLE query expression support (SQL/PGQ)."""
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "graph"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_graph_table(self) -> bool:
        """Whether GRAPH_TABLE expression is supported."""
        ...  # pragma: no cover

    def validate_graph_table_support(self, expr: "GraphTableExpression") -> bool:
        """One check: GRAPH_TABLE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_graph_table_expression(self, expr: "GraphTableExpression") -> Tuple[str, tuple]:
        """
        Formats a GRAPH_TABLE expression.

        Args:
            expr: GraphTableExpression object.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expression.
        """
        ...  # pragma: no cover

    def validate_graph_columns_clause_support(self, expr: "ColumnsClause") -> bool:
        """One check: GRAPH_TABLE COLUMNS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_graph_columns_clause(self, expr: "ColumnsClause") -> Tuple[str, tuple]:
        """
        Formats a GRAPH_TABLE COLUMNS clause.

        Args:
            expr: ColumnsClause object.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted clause.
        """
        ...  # pragma: no cover

    def validate_table_properties_clause_support(self, expr: "TablePropertiesClause") -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_table_properties_clause(self, expr: "TablePropertiesClause") -> Tuple[str, tuple]:
        """
        Formats a PROPERTIES expr for vertex/edge table definitions.

        Args:
            expr: TablePropertiesClause object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover

    def validate_vertex_table_support(self, expr: "VertexTable") -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_vertex_table(self, expr: "VertexTable") -> Tuple[str, tuple]:
        """
        Formats a vertex table definition for CREATE PROPERTY GRAPH.

        Args:
            expr: VertexTable object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover

    def validate_edge_table_definition_support(self, expr: "EdgeTableDefinition") -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_edge_table_definition(self, expr: "EdgeTableDefinition") -> Tuple[str, tuple]:
        """
        Formats an edge table definition for CREATE PROPERTY GRAPH.

        Args:
            expr: EdgeTableDefinition object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover

    def validate_create_property_graph_statement_support(
        self, expr: "CreatePropertyGraphStatement"
    ) -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_property_graph_statement(self, expr: "CreatePropertyGraphStatement") -> Tuple[str, tuple]:
        """
        Formats a CREATE PROPERTY GRAPH statement.

        Args:
            expr: CreatePropertyGraphStatement object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover

    def validate_drop_property_graph_statement_support(
        self, expr: "DropPropertyGraphStatement"
    ) -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_drop_property_graph_statement(self, expr: "DropPropertyGraphStatement") -> Tuple[str, tuple]:
        """
        Formats a DROP PROPERTY GRAPH statement.

        Args:
            expr: DropPropertyGraphStatement object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover

    def validate_alter_property_graph_statement_support(
        self, expr: "AlterPropertyGraphStatement"
    ) -> bool:
        """One check: property graph tables are supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_alter_property_graph_statement(self, expr: "AlterPropertyGraphStatement") -> Tuple[str, tuple]:
        """
        Formats an ALTER PROPERTY GRAPH statement.

        Args:
            expr: AlterPropertyGraphStatement object.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...  # pragma: no cover
