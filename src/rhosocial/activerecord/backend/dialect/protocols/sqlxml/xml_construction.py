# src/rhosocial/activerecord/backend/dialect/protocols/sqlxmlconstructionsupport.py
"""SQLXMLConstructionSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.xml import (
        XMLAttributesExpression,
        XMLCommentExpression,
        XMLConcatExpression,
        XMLElementExpression,
        XMLForestExpression,
        XMLPIExpression,
        XMLRootExpression,
    )


@runtime_checkable
class SQLXMLConstructionSupport(Protocol):
    """Protocol for SQL/XML construction support."""
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlelement(self) -> bool:
        """Whether SQL/XML XMLELEMENT is supported."""
        ...  # pragma: no cover

    def supports_xmlattributes(self) -> bool:
        """Whether SQL/XML XMLATTRIBUTES is supported."""
        ...  # pragma: no cover

    def supports_xmlforest(self) -> bool:
        """Whether SQL/XML XMLFOREST is supported."""
        ...  # pragma: no cover

    def supports_xmlconcat(self) -> bool:
        """Whether SQL/XML XMLCONCAT is supported."""
        ...  # pragma: no cover

    def supports_xmlcomment(self) -> bool:
        """Whether SQL/XML XMLCOMMENT is supported."""
        ...  # pragma: no cover

    def supports_xmlpi(self) -> bool:
        """Whether SQL/XML XMLPI is supported."""
        ...  # pragma: no cover

    def supports_xmlroot(self) -> bool:
        """Whether SQL/XML XMLROOT is supported."""
        ...  # pragma: no cover

    def validate_xml_attributes(self, expr: "XMLAttributesExpression") -> bool:
        """One check: SQL/XML XMLATTRIBUTES is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_attributes_expression(self, expr: "XMLAttributesExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLATTRIBUTES clause."""
        ...  # pragma: no cover

    def validate_xml_element(self, expr: "XMLElementExpression") -> bool:
        """One check: SQL/XML XMLELEMENT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_element_expression(self, expr: "XMLElementExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLELEMENT expression."""
        ...  # pragma: no cover

    def validate_xml_forest(self, expr: "XMLForestExpression") -> bool:
        """One check: SQL/XML XMLFOREST is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_forest_expression(self, expr: "XMLForestExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLFOREST expression."""
        ...  # pragma: no cover

    def validate_xml_concat(self, expr: "XMLConcatExpression") -> bool:
        """One check: SQL/XML XMLCONCAT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_concat_expression(self, expr: "XMLConcatExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLCONCAT expression."""
        ...  # pragma: no cover

    def validate_xml_comment(self, expr: "XMLCommentExpression") -> bool:
        """One check: SQL/XML XMLCOMMENT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_comment_expression(self, expr: "XMLCommentExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLCOMMENT expression."""
        ...  # pragma: no cover

    def validate_xmlpi(self, expr: "XMLPIExpression") -> bool:
        """One check: SQL/XML XMLPI is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xmlpi_expression(self, expr: "XMLPIExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLPI expression."""
        ...  # pragma: no cover

    def validate_xml_root(self, expr: "XMLRootExpression") -> bool:
        """One check: SQL/XML XMLROOT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_root_expression(self, expr: "XMLRootExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLROOT expression."""
        ...  # pragma: no cover

    def format_xml_name(self, expr: str) -> str:
        ...  # pragma: no cover
