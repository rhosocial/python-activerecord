# src/rhosocial/activerecord/backend/dialect/protocols/xml_querying.py
"""SQL/XML querying support: XMLQUERY, XMLEXISTS, XMLTABLE.

Also home to :class:`SQLXMLSupport`, the aggregate of all five SQL/XML
protocols, because an engine that supports the whole standard needs to say so
once and inheriting the five peers by hand would let it implement only some of
them while claiming the aggregate.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

from .xml_parsing import SQLXMLParsingSupport
from .xml_serialization import SQLXMLSerializationSupport
from .xml_construction import SQLXMLConstructionSupport
from .xml_aggregation import SQLXMLAggregationSupport

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.functions.xml import (
        PassingClause,
        XMLExistsPredicate,
        XMLQueryExpression,
        XMLTableExpression,
    )


@runtime_checkable
class SQLXMLQueryingSupport(Protocol):
    """Protocol for SQL/XML querying support."""
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlquery(self) -> bool:
        """Whether SQL/XML XMLQUERY is supported."""
        ...  # pragma: no cover

    def supports_xmlexists(self) -> bool:
        """Whether SQL/XML XMLEXISTS is supported."""
        ...  # pragma: no cover

    def supports_xmltable(self) -> bool:
        """Whether SQL/XML XMLTABLE is supported."""
        ...  # pragma: no cover

    def format_passing_clause(self, expr: "PassingClause") -> Tuple[str, tuple]:
        """Format a SQL/XML ``PASSING`` expr.

        Public because all three querying expressions compose it: a backend
        that spells ``PASSING`` differently overrides this one formatter
        instead of the three that render around it.
        """
        ...  # pragma: no cover

    def validate_xml_query(self, expr: "XMLQueryExpression") -> bool:
        """One check: SQL/XML XMLQUERY is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_query_expression(self, expr: "XMLQueryExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLQUERY expression."""
        ...  # pragma: no cover

    def validate_xmlexists(self, expr: "XMLExistsPredicate") -> bool:
        """One check: SQL/XML XMLEXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xmlexists_predicate(self, expr: "XMLExistsPredicate") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLEXISTS predicate."""
        ...  # pragma: no cover

    def validate_xmltable(self, expr: "XMLTableExpression") -> bool:
        """One check: SQL/XML XMLTABLE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_xml_table_expression(self, expr: "XMLTableExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLTABLE expression."""
        ...  # pragma: no cover


@runtime_checkable
class SQLXMLSupport(
    SQLXMLParsingSupport,
    SQLXMLSerializationSupport,
    SQLXMLConstructionSupport,
    SQLXMLAggregationSupport,
    SQLXMLQueryingSupport,
    Protocol,
):
    """Aggregate protocol for complete SQL/XML standard support.

    SQL/XML is the one feature split across five protocols by operation --
    parse, serialize, construct, aggregate, query -- because an engine may
    support some without the others. A dialect that supports the whole standard
    mixes this one; a dialect that supports XML but only XMLPARSE mixes
    :class:`~...xml_parsing.SQLXMLParsingSupport` instead.
    """
