# src/rhosocial/activerecord/backend/dialect/protocols/graphsupport.py
"""GraphSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression import (
        GraphEdge,
        GraphVertex,
        MatchClause,
        PathPattern,
        QuantifiedPath,
    )


@runtime_checkable
class GraphSupport(Protocol):
    """Protocol for graph query (MATCH) support."""

    def supports_graph_match(self) -> bool:
        """Whether graph query MATCH clause is supported."""
        ...  # pragma: no cover

    def supports_quantified_path(self) -> bool:
        """Whether variable-length (quantified) path patterns are supported.

        Quantified paths use ``+``, ``*``, or ``{n,m}`` quantifiers on
        edges, e.g. ``-[e IS "knows"]+``.
        """
        ...  # pragma: no cover

    def supports_comma_separated_patterns(self) -> bool:
        """Whether multiple comma-separated patterns in a single MATCH
        clause are supported.

        When ``True`` the dialect accepts ``MATCH (a)->(b), (b)->(c)``.
        """
        ...  # pragma: no cover

    def validate_graph_vertex_support(self, expr: "GraphVertex") -> bool:
        """One check: graph MATCH is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_graph_vertex(self, expr: "GraphVertex") -> Tuple[str, tuple]:
        """
        Formats a graph expr expression.

        Args:
            expr: GraphVertex object.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expression.
        """
        ...  # pragma: no cover

    def validate_graph_edge_support(self, expr: "GraphEdge") -> bool:
        """One check: graph MATCH is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_graph_edge(self, expr: "GraphEdge") -> Tuple[str, tuple]:
        """
        Formats a graph expr expression.

        Args:
            expr: GraphEdge object.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expression.
        """
        ...  # pragma: no cover

    def validate_quantified_path_support(self, expr: "QuantifiedPath") -> bool:
        """One check: quantified paths are supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_quantified_repeats_non_negative(self, expr: "QuantifiedPath") -> bool:
        """One check: repeat bounds are non-negative integers. Returns True or raises."""
        ...  # pragma: no cover

    def validate_quantified_max_requires_min(self, expr: "QuantifiedPath") -> bool:
        """One check: a maximum repeat requires a minimum. Returns True or raises."""
        ...  # pragma: no cover

    def validate_quantified_min_not_exceeds_max(self, expr: "QuantifiedPath") -> bool:
        """One check: minimum repeats do not exceed maximum. Returns True or raises."""
        ...  # pragma: no cover

    def validate_quantified_edge_no_params(self, expr: "QuantifiedPath") -> bool:
        """One check: a quantified edge renders without parameters. Returns True or raises."""
        ...  # pragma: no cover

    def format_quantified_path(self, expr: "QuantifiedPath") -> Tuple[str, tuple]:
        """Formats a expr (variable-length) path pattern."""
        ...  # pragma: no cover

    def validate_path_pattern_support(self, expr: "PathPattern") -> bool:
        """One check: graph MATCH is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_path_pattern(self, expr: "PathPattern") -> Tuple[str, tuple]:
        """Formats a single path expr (sequence of vertices & edges)."""
        ...  # pragma: no cover

    def validate_graph_match(self, expr: "MatchClause") -> bool:
        """One check: graph MATCH is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_comma_separated_patterns(self, expr: "MatchClause") -> bool:
        """One check: multiple comma-separated patterns are accepted here."""
        ...  # pragma: no cover

    def format_match_clause(self, expr: "MatchClause") -> Tuple[str, tuple]:
        """
        Formats a MATCH expr with one or more patterns.

        Args:
            expr: MatchClause object.

        Returns:
            Tuple of (SQL string, parameters tuple) for the formatted expr.
        """
        ...  # pragma: no cover
