# src/rhosocial/activerecord/backend/dialect/protocols/sqlxml/xml_aggregation.py
"""SQLXMLAggregationSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.xml import XMLAggExpression


@runtime_checkable
class SQLXMLAggregationSupport(Protocol):
    """Protocol for SQL/XML aggregation support."""
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlagg(self) -> bool:
        """Whether SQL/XML XMLAGG is supported."""
        ...  # pragma: no cover

    def validate_xml_agg(self, expr: "XMLAggExpression") -> bool:
        """One check: SQL/XML XMLAGG is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_agg_expression(self, expr: "XMLAggExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLAGG expression."""
        ...  # pragma: no cover
