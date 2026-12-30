# src/rhosocial/activerecord/backend/dialect/mixins/xml.py
"""SQL/XML expression formatting for the dialect layer.

Provides capability probes and SQL formatting for the SQL/XML standard,
covering parsing, serialization, construction, aggregation, and querying.
"""
from typing import Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError
from ...textscan import is_identifier

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.xml import (
        PassingClause,
        XMLAggExpression,
        XMLAttributesExpression,
        XMLCommentExpression,
        XMLConcatExpression,
        XMLElementExpression,
        XMLExistsPredicate,
        XMLForestExpression,
        XMLParseExpression,
        XMLPIExpression,
        XMLQueryExpression,
        XMLRootExpression,
        XMLSerializeExpression,
        XMLTableExpression,
    )


class SQLXMLParsingMixin:
    """Mixin providing SQL/XML XMLPARSE support."""
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "xml_parsing"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlparse(self) -> bool:
        """Whether SQL/XML XMLPARSE is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def validate_xml_parse(self, expr: "XMLParseExpression") -> bool:
        """One check: SQL/XML XMLPARSE is supported. Returns True or raises."""
        if not self.supports_xmlparse():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLPARSE")
        return True

    def format_xml_parse_expression(
        self,
        expr: "XMLParseExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLPARSE expression.

        Args:
            expr: XMLParseExpression exposing ``content``, ``document_type``,
                and ``whitespace_option``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLPARSE is unsupported.
        """
        self.validate_xml_parse(expr)
        content_sql, params = expr.content.to_sql()
        sql = f"XMLPARSE({expr.document_type.value} {content_sql}"
        if expr.whitespace_option is not None:
            sql += f" {expr.whitespace_option.value}"
        return f"{sql})", params


class SQLXMLSerializationMixin:
    """Mixin providing SQL/XML XMLSERIALIZE support."""
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "xml_serialization"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlserialize(self) -> bool:
        """Whether SQL/XML XMLSERIALIZE is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def validate_xml_serialize(self, expr: "XMLSerializeExpression") -> bool:
        """One check: SQL/XML XMLSERIALIZE is supported. Returns True or raises."""
        if not self.supports_xmlserialize():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLSERIALIZE")
        return True

    def format_xml_serialize_expression(
        self,
        expr: "XMLSerializeExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLSERIALIZE expression.

        Args:
            expr: XMLSerializeExpression exposing ``content``,
                ``document_type``, ``target_type``, and
                ``whitespace_option``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLSERIALIZE is unsupported.
        """
        self.validate_xml_serialize(expr)
        target_sql, _ = expr.target_type.to_sql()
        content_sql, params = expr.content.to_sql()
        parts = [expr.document_type.value, content_sql, "AS", target_sql]
        if expr.whitespace_option is not None:
            parts.append(expr.whitespace_option.value)
        return f"XMLSERIALIZE({' '.join(parts)})", params


class SQLXMLConstructionMixin:
    """Mixin providing SQL/XML construction support.

    Covers XMLELEMENT, XMLATTRIBUTES, XMLFOREST, XMLCONCAT, XMLCOMMENT,
    XMLPI, and XMLROOT.
    """
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "xml_construction"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlelement(self) -> bool:
        """Whether SQL/XML XMLELEMENT is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlattributes(self) -> bool:
        """Whether SQL/XML XMLATTRIBUTES is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlforest(self) -> bool:
        """Whether SQL/XML XMLFOREST is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlconcat(self) -> bool:
        """Whether SQL/XML XMLCONCAT is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlcomment(self) -> bool:
        """Whether SQL/XML XMLCOMMENT is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlpi(self) -> bool:
        """Whether SQL/XML XMLPI is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlroot(self) -> bool:
        """Whether SQL/XML XMLROOT is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def validate_xml_attributes(self, expr: "XMLAttributesExpression") -> bool:
        """One check: SQL/XML XMLATTRIBUTES is supported. Returns True or raises."""
        if not self.supports_xmlattributes():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLATTRIBUTES")
        return True

    def format_xml_attributes_expression(
        self,
        expr: "XMLAttributesExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLATTRIBUTES clause.

        Args:
            expr: XMLAttributesExpression exposing ``attributes``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLATTRIBUTES is unsupported.
        """
        self.validate_xml_attributes(expr)
        parts = []
        all_params = []
        for attribute in expr.attributes:
            value_sql, value_params = attribute.value.to_sql()
            part = value_sql
            if attribute.name is not None:
                part += f" AS {self.format_xml_name(attribute.name)}"
            parts.append(part)
            all_params.extend(value_params)
        return f"XMLATTRIBUTES({', '.join(parts)})", tuple(all_params)

    def validate_xml_element(self, expr: "XMLElementExpression") -> bool:
        """One check: SQL/XML XMLELEMENT is supported. Returns True or raises."""
        if not self.supports_xmlelement():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLELEMENT")
        return True

    def format_xml_element_expression(
        self,
        expr: "XMLElementExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLELEMENT expression.

        Args:
            expr: XMLElementExpression exposing ``name``, ``attributes``,
                and ``content``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLELEMENT is unsupported.
        """
        self.validate_xml_element(expr)
        parts = [f"NAME {self.format_xml_name(expr.name)}"]
        all_params = []
        if expr.attributes is not None:
            attributes_sql, attributes_params = expr.attributes.to_sql()
            parts.append(attributes_sql)
            all_params.extend(attributes_params)
        for item in expr.content:
            item_sql, item_params = item.to_sql()
            parts.append(item_sql)
            all_params.extend(item_params)
        return f"XMLELEMENT({', '.join(parts)})", tuple(all_params)

    def validate_xml_forest(self, expr: "XMLForestExpression") -> bool:
        """One check: SQL/XML XMLFOREST is supported. Returns True or raises."""
        if not self.supports_xmlforest():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLFOREST")
        return True

    def format_xml_forest_expression(
        self,
        expr: "XMLForestExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLFOREST expression.

        Args:
            expr: XMLForestExpression exposing ``items``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLFOREST is unsupported.
        """
        self.validate_xml_forest(expr)
        parts = []
        all_params = []
        for item in expr.items:
            value_sql, value_params = item.value.to_sql()
            part = value_sql
            if item.name is not None:
                part += f" AS {self.format_xml_name(item.name)}"
            parts.append(part)
            all_params.extend(value_params)
        return f"XMLFOREST({', '.join(parts)})", tuple(all_params)

    def validate_xml_concat(self, expr: "XMLConcatExpression") -> bool:
        """One check: SQL/XML XMLCONCAT is supported. Returns True or raises."""
        if not self.supports_xmlconcat():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLCONCAT")
        return True

    def format_xml_concat_expression(
        self,
        expr: "XMLConcatExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLCONCAT expression.

        Args:
            expr: XMLConcatExpression exposing ``parts``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLCONCAT is unsupported.
        """
        self.validate_xml_concat(expr)
        parts = []
        all_params = []
        for part in expr.parts:
            part_sql, part_params = part.to_sql()
            parts.append(part_sql)
            all_params.extend(part_params)
        return f"XMLCONCAT({', '.join(parts)})", tuple(all_params)

    def validate_xml_comment(self, expr: "XMLCommentExpression") -> bool:
        """One check: SQL/XML XMLCOMMENT is supported. Returns True or raises."""
        if not self.supports_xmlcomment():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLCOMMENT")
        return True

    def format_xml_comment_expression(
        self,
        expr: "XMLCommentExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLCOMMENT expression.

        Args:
            expr: XMLCommentExpression exposing ``content``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLCOMMENT is unsupported.
        """
        self.validate_xml_comment(expr)
        content_sql, params = expr.content.to_sql()
        return f"XMLCOMMENT({content_sql})", params

    def validate_xmlpi(self, expr: "XMLPIExpression") -> bool:
        """One check: SQL/XML XMLPI is supported. Returns True or raises."""
        if not self.supports_xmlpi():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLPI")
        return True

    def format_xmlpi_expression(self, expr: "XMLPIExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLPI expression.

        Args:
            expr: XMLPIExpression exposing ``target`` and ``content``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLPI is unsupported.
        """
        self.validate_xmlpi(expr)
        sql = f"XMLPI(NAME {self.format_xml_name(expr.target)}"
        if expr.content is None:
            return f"{sql})", ()
        content_sql, params = expr.content.to_sql()
        return f"{sql}, {content_sql})", params

    def validate_xml_root(self, expr: "XMLRootExpression") -> bool:
        """One check: SQL/XML XMLROOT is supported. Returns True or raises."""
        if not self.supports_xmlroot():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLROOT")
        return True

    def format_xml_root_expression(
        self,
        expr: "XMLRootExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLROOT expression.

        Args:
            expr: XMLRootExpression exposing ``content``, ``version``, and
                ``standalone``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLROOT is unsupported.
        """
        self.validate_xml_root(expr)
        content_sql, all_params = expr.content.to_sql()
        parts = [content_sql]
        params = list(all_params)
        if expr.version is not None:
            version_sql, version_params = expr.version.to_sql()
            parts.append(f"VERSION {version_sql}")
            params.extend(version_params)
        if expr.standalone is not None:
            parts.append(f"STANDALONE {expr.standalone.value}")
        return f"XMLROOT({', '.join(parts)})", tuple(params)

    def format_xml_name(self, expr: str) -> str:
        """Validate and format an SQL/XML expr token.

        Args:
            expr: Name token to validate.

        Returns:
            The validated expr unchanged.

        Raises:
            ValueError: If the expr is not a valid SQL/XML identifier.
        """
        if not is_identifier(expr, extra=".:-"):
            raise ValueError(f"Invalid SQL/XML expr: {expr}")
        return expr


class SQLXMLAggregationMixin:
    """Mixin providing SQL/XML aggregation support (XMLAGG)."""
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "xml_aggregation"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlagg(self) -> bool:
        """Whether SQL/XML XMLAGG is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def validate_xml_agg(self, expr: "XMLAggExpression") -> bool:
        """One check: SQL/XML XMLAGG is supported. Returns True or raises."""
        if not self.supports_xmlagg():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLAGG")
        return True

    def format_xml_agg_expression(self, expr: "XMLAggExpression") -> Tuple[str, tuple]:
        """Format a SQL/XML XMLAGG expression.

        Args:
            expr: XMLAggExpression exposing ``expression`` and ``order_by``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLAGG is unsupported.
        """
        self.validate_xml_agg(expr)
        expression_sql, params = expr.expression.to_sql()
        sql = expression_sql
        all_params = list(params)
        if expr.order_by is not None:
            order_sql, order_params = expr.order_by.to_sql()
            sql = f"{sql} {order_sql}"
            all_params.extend(order_params)
        return f"XMLAGG({sql})", tuple(all_params)


class SQLXMLQueryingMixin:
    """Mixin providing SQL/XML querying support.

    Covers XMLQUERY, XMLEXISTS, and XMLTABLE.
    """
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "xml_querying"
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_xmlquery(self) -> bool:
        """Whether SQL/XML XMLQUERY is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmlexists(self) -> bool:
        """Whether SQL/XML XMLEXISTS is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def supports_xmltable(self) -> bool:
        """Whether SQL/XML XMLTABLE is supported.

        Defaults to False; dialects that support it override this.
        """
        return False

    def format_passing_clause(self, expr: "PassingClause") -> Tuple[str, tuple]:
        """Format a SQL/XML ``PASSING`` expr.

        Public and overridable: the expr is a node all three querying XML
        expressions carry, so a backend that spells ``PASSING`` differently
        overrides this one formatter instead of the three that compose
        around it.

        Args:
            expr: The ``PassingClause`` carrying the expressions to pass
                and the optional mechanism (``BY VALUE`` / ``BY REF``).

        Returns:
            Tuple of (SQL string, parameters tuple); empty when the expr
            carries no expressions.
        """
        if not expr.expressions:
            return "", ()
        all_params = []
        parts = []
        for expression in expr.expressions:
            expr_sql, expr_params = expression.to_sql()
            parts.append(expr_sql)
            all_params.extend(expr_params)
        prefix = "PASSING"
        if expr.mechanism is not None:
            prefix += f" {expr.mechanism.value}"
        return f"{prefix} {', '.join(parts)}", tuple(all_params)

    def validate_xml_query(self, expr: "XMLQueryExpression") -> bool:
        """One check: SQL/XML XMLQUERY is supported. Returns True or raises."""
        if not self.supports_xmlquery():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLQUERY")
        return True

    def format_xml_query_expression(
        self,
        expr: "XMLQueryExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLQUERY expression.

        Args:
            expr: XMLQueryExpression exposing ``query``, ``passing_clause``,
                ``returning_content``, and ``empty_handling``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLQUERY is unsupported.
        """
        self.validate_xml_query(expr)
        query_sql, query_params = expr.query.to_sql()
        parts = [query_sql]
        all_params = list(query_params)
        if expr.passing_clause is not None:
            passing_sql, passing_params = expr.passing_clause.to_sql()
            if passing_sql:
                parts.append(passing_sql)
                all_params.extend(passing_params)
        if expr.returning_content:
            parts.append("RETURNING CONTENT")
        if expr.empty_handling is not None:
            parts.append(expr.empty_handling.value)
        return f"XMLQUERY({' '.join(parts)})", tuple(all_params)

    def validate_xmlexists(self, expr: "XMLExistsPredicate") -> bool:
        """One check: SQL/XML XMLEXISTS is supported. Returns True or raises."""
        if not self.supports_xmlexists():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLEXISTS")
        return True

    def format_xmlexists_predicate(
        self,
        expr: "XMLExistsPredicate",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLEXISTS predicate.

        Args:
            expr: XMLExistsPredicate exposing ``query`` and ``passing_clause``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLEXISTS is unsupported.
        """
        self.validate_xmlexists(expr)
        query_sql, query_params = expr.query.to_sql()
        parts = [query_sql]
        all_params = list(query_params)
        if expr.passing_clause is not None:
            passing_sql, passing_params = expr.passing_clause.to_sql()
            if passing_sql:
                parts.append(passing_sql)
                all_params.extend(passing_params)
        return f"XMLEXISTS({' '.join(parts)})", tuple(all_params)

    def validate_xmltable(self, expr: "XMLTableExpression") -> bool:
        """One check: SQL/XML XMLTABLE is supported. Returns True or raises."""
        if not self.supports_xmltable():
            raise UnsupportedFeatureError(self.name, "SQL/XML XMLTABLE")
        return True

    def format_xml_table_expression(
        self,
        expr: "XMLTableExpression",
    ) -> Tuple[str, tuple]:
        """Format a SQL/XML XMLTABLE expression.

        Args:
            expr: XMLTableExpression exposing ``row_pattern``,
                ``passing_clause``, and ``columns``.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: If XMLTABLE is unsupported.
            ValueError: If a column data type is invalid.
        """
        self.validate_xmltable(expr)
        row_sql, row_params = expr.row_pattern.to_sql()
        parts = [row_sql]
        all_params = list(row_params)
        if expr.passing_clause is not None:
            passing_sql, passing_params = expr.passing_clause.to_sql()
            if passing_sql:
                parts.append(passing_sql)
                all_params.extend(passing_params)
        column_parts = []
        for column in expr.columns:
            from ...expression.types import DataType

            column_type_sql, _ = DataType.as_type(self, column.data_type).to_sql()
            column_sql = f"{self.format_identifier(column.name)} {column_type_sql}"
            if column.path is not None:
                path_sql, path_params = column.path.to_sql()
                column_sql += f" PATH {path_sql}"
                all_params.extend(path_params)
            if column.default is not None:
                default_sql, default_params = column.default.to_sql()
                column_sql += f" DEFAULT {default_sql}"
                all_params.extend(default_params)
            column_parts.append(column_sql)
        parts.append(f"COLUMNS ({', '.join(column_parts)})")
        return f"XMLTABLE({' '.join(parts)})", tuple(all_params)


class SQLXMLMixin(
    SQLXMLParsingMixin,
    SQLXMLSerializationMixin,
    SQLXMLConstructionMixin,
    SQLXMLAggregationMixin,
    SQLXMLQueryingMixin,
):
    """Mixin combining all SQL/XML standard capability mixins."""
    
    #: Aggregates finer domains; it answers no single capability question.
    __capability_kind__ = "container"

