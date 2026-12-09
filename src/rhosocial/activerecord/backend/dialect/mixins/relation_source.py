# src/rhosocial/activerecord/backend/dialect/mixins/relation_source.py
"""
The ``FROM`` side of a statement: every row source a query can be built from.

:class:`~rhosocial.activerecord.backend.expression.sources.NamedRelationRef`
points a query at a relation and adds what the query needs and the object does
not have: an alias, and the engine-specific time-travel clause Snowflake spells
``AT`` / ``BEFORE``.

The name itself is not rendered here. ``ref.relation.to_sql()`` goes through the
relation's own ``format_table_object``, so a table, a view and a materialized
view are named by their own protocols and this method never needs to know which
kind it got. That is the separation the old ``NamedRelationRef`` lacked: it
rendered the name, the alias and the temporal clause from one class, which is
why an index could be spelled with a table expression.

The remaining row sources -- a derived table, a ``VALUES`` list, a table
function, ``GRAPH_TABLE``, ``JSON_TABLE``, ``XMLTABLE`` -- have no catalogue
identity at all, so there is nothing for a name protocol to render. Each one is
rendered here against generic SQL, and each one first asks whether this dialect
supports it at all: a derived table is universal SQL, whereas ``VALUES`` in a
``FROM`` clause, a table function, and the three SQL/XML-and-projection forms
are engine-specific and default to unsupported.
"""

from typing import Any, List, Tuple, Union, TYPE_CHECKING

from ...expression.bases.bases import BaseExpression
from ...expression.objects import RelationObject
from ...expression.sources.query_sources import JSONTableColumn
from .partition_selection import PartitionSelectionMixin

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.sources import (
        DerivedTableSource,
        GraphTableSource,
        JsonTableSource,
        NamedRelationRef,
        TableFunctionSource,
        TableSource,
        ValuesTableSource,
        XmlTableSource,
    )
    from ...expression.functions.xml import XMLTableColumn

__all__ = ["RelationSourceMixin"]


class RelationSourceMixin(PartitionSelectionMixin):
    """Renders a ``FROM`` clause reference to any kind of row source."""

    __capability_gate__ = False

    def supports_derived_table(self) -> bool:
        """Whether a parenthesised subquery is usable as a row source.

        Universal in SQL, so this defaults to True. A dialect overrides it only
        if its engines genuinely reject a subquery in ``FROM``.
        """
        return True

    def supports_values_table_constructor(self) -> bool:
        """Whether a literal row constructor is usable as a row source.

        Not universal -- SQL Server has no ``VALUES`` table source -- so this
        defaults to False and a dialect opts in. Named for the SQL standard's
        ``table value constructor``, which is the name MySQL gives this
        capability in its own probe.

        ClickHouse has a probe of the same name and answers False, and that
        is the measured answer: ClickHouse has a ``values`` *table function*,
        so ``SELECT * FROM VALUES(1, 2)`` is accepted there, but the SQL
        standard's spelling -- ``VALUES (1), (2)`` -- is a syntax error
        (26.7.3), and the framework renders the standard one. A different
        shape is a different capability.
        """
        return False

    def supports_table_function(self) -> bool:
        """Whether a function called for its rows is usable as a row source.

        Engines spell this differently enough that the spelling is the
        dialect's, but the capability is common, so it defaults to False and a
        dialect opts in.
        """
        return False

    def format_named_relation(self, expr: "NamedRelationRef") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.NamedRelationRef`.

        The relation's name comes from the relation itself; the temporal clause
        and the alias are the query's, and are the dialect's to spell.

        Args:
            expr: The reference being rendered.

        Returns:
            A ``(sql, params)`` tuple. ``params`` carries the temporal clause's
            parameters when there is one; a plain name binds nothing.

        Raises:
            TypeError: ``NamedRelationRef.relation`` is not a RelationObject. An
            index or a sequence cannot be read from, yet either would still have
            rendered its own name into the FROM clause.
        """
        if not isinstance(expr.relation, RelationObject):
            raise TypeError(
                f"NamedRelationRef.relation must be a RelationObject, "
                f"got {type(expr.relation).__name__}"
            )
        name_sql, params = expr.relation.to_sql()

        if expr.partition is not None:
            partition_sql, partition_params = self.format_select_partition_selection(
                expr.partition
            )
            name_sql = f"{name_sql} {partition_sql}"
            params += partition_params

        if expr.temporal_options:
            from ...expression.functions.datetime import TemporalOptionsExpression

            temporal = self.format_temporal_options_expression(
                TemporalOptionsExpression(self, expr.temporal_options)
            )
            if temporal is not None:
                temporal_sql, temporal_params = temporal
                name_sql = f"{name_sql} {temporal_sql}"
                params += temporal_params

        if expr.alias:
            name_sql = (
                f"{name_sql}{self.source_alias_separator()}"
                f"{self.format_identifier(expr.alias, expr.alias_need_quote)}"
            )

        return name_sql, params

    def source_alias_separator(self) -> str:
        """The token this dialect places before a row source's alias.

        Engines disagree about whether ``AS`` is written before a table alias, so
        the answer belongs here rather than on the source.
        """
        return " AS "

    def append_source_alias(self, sql: str, source: "TableSource") -> str:
        """Append *source*'s alias to already-rendered *sql*.

        Every row source carries an alias but none of them may decide how it is
        spelled: the separator before it and the quoting of the name are the
        dialect's answers, so each renderer hands its finished fragment here
        rather than repeating those two decisions.

        Args:
            sql: The rendered row source, without its alias.
            source: The source whose alias should be appended.

        Returns:
            *sql* unchanged when the source has no alias, otherwise *sql*
            followed by this dialect's separator and the quoted alias.
        """
        if source.alias is None:
            return sql
        return (
            f"{sql}{self.source_alias_separator()}"
            f"{self.format_identifier(source.alias, source.alias_need_quote)}"
        )

    def format_source_document(self, expr: Union[BaseExpression, str]) -> Tuple[str, tuple]:
        """Render the expr a projection row source reads.

        ``JSON_TABLE`` and ``XMLTABLE`` are handed either an expression
        producing the expr or the name of a column holding it, so this
        resolves the two forms in one place rather than in each renderer.

        Args:
            expr: A :class:`~...expression.bases.bases.BaseExpression`, or the
                name of a column holding the expr.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            TypeError: *expr* is neither an expression nor a column name.
        """
        if isinstance(expr, BaseExpression):
            return expr.to_sql()
        if isinstance(expr, str):
            return self.format_identifier(expr), ()
        raise TypeError(
            f"A row source's expr must be a BaseExpression or a column "
            f"name, got {type(expr).__name__}"
        )

    def format_derived_table(self, expr: "DerivedTableSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.DerivedTableSource`.

        Args:
            expr: The derived table, exposing ``query`` and an optional alias.

        Returns:
            A ``(sql, params)`` tuple: the query parenthesised so it reads as a
            row expr, followed by the alias when there is one.

        Raises:
            UnsupportedFeatureError: If this dialect rejects subqueries in FROM.
        """
        self.check_feature_support(
            "supports_derived_table", "derived table in FROM"
        )
        query_sql, params = expr.query.to_sql()
        return self.append_source_alias(f"({query_sql})", expr), params

    def format_values_table(self, expr: "ValuesTableSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.ValuesTableSource`.

        Each cell is either an expression, which is rendered in place, or a
        plain value, which becomes a bind parameter -- so a literal never binds
        itself as a parameter object.

        Args:
            expr: The row constructor, exposing ``rows``, optional
                ``column_names`` and an optional alias.

        Returns:
            A ``(sql, params)`` tuple. ``params`` carries the bound cells; the
            column names, being identifiers, bind nothing.

        Raises:
            UnsupportedFeatureError: If this dialect has no VALUES row expr.
        """
        self.check_feature_support(
            "supports_values_table_constructor", "VALUES row expr"
        )
        placeholder = self.get_parameter_placeholder()
        all_params: List[Any] = []
        rows_sql = []
        for row in expr.rows:
            cells_sql = []
            for cell in row:
                if isinstance(cell, BaseExpression):
                    cell_sql, cell_params = cell.to_sql()
                    all_params.extend(cell_params)
                    cells_sql.append(cell_sql)
                else:
                    all_params.append(cell)
                    cells_sql.append(placeholder)
            rows_sql.append(f"({', '.join(cells_sql)})")
        sql = f"(VALUES {', '.join(rows_sql)})"
        if expr.column_names:
            names = ", ".join(
                self.format_identifier(name) for name in expr.column_names
            )
            sql = f"{sql} ({names})"
        return self.append_source_alias(sql, expr), tuple(all_params)

    def format_table_function(self, expr: "TableFunctionSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.TableFunctionSource`.

        Args:
            expr: The call, exposing ``function_name``, optional ``args``,
                ``with_ordinality`` and an optional alias.

        Returns:
            A ``(sql, params)`` tuple carrying the arguments' parameters. The
            function name is an identifier, so it is rendered unquoted.

        Raises:
            UnsupportedFeatureError: If this dialect cannot call a function for
                its rows.
        """
        self.check_feature_support("supports_table_function", "table function")
        args_sql = []
        all_params: List[Any] = []
        for argument in expr.args or ():
            argument_sql, argument_params = argument.to_sql()
            args_sql.append(argument_sql)
            all_params.extend(argument_params)
        name = self.format_identifier(expr.function_name, need_quote=False)
        sql = f"{name}({', '.join(args_sql)})"
        if expr.with_ordinality:
            sql = f"{sql} WITH ORDINALITY"
        return self.append_source_alias(sql, expr), tuple(all_params)

    def format_graph_table(self, expr: "GraphTableSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.GraphTableSource`.

        Args:
            expr: The graph traversal, exposing ``query``, an optional
                ``columns_clause`` and an optional alias.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: If this dialect has no GRAPH_TABLE.
        """
        self.check_feature_support("supports_graph_table", "GRAPH_TABLE")
        query_sql, params = expr.query.to_sql()
        sql = f"GRAPH_TABLE({query_sql}"
        if expr.columns_clause is not None:
            columns_sql, columns_params = expr.columns_clause.to_sql()
            sql = f"{sql} {columns_sql}"
            params += columns_params
        return self.append_source_alias(f"{sql})", expr), params

    def format_json_table(self, expr: "JsonTableSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.JsonTableSource`.

        Args:
            expr: The projection, exposing ``expr`` (the document),
                ``path`` (the JSON path), ``columns`` and an optional alias.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: If this dialect has no JSON_TABLE.
            TypeError: A column entry declares neither a name nor a path.
        """
        self.check_feature_support("supports_json_table", "JSON_TABLE")
        document_sql, params = self.format_source_document(expr.source)
        path = self.escape_sql_string(expr.path)
        columns_sql, columns_params = self.join_source_columns(
            expr.columns, self.format_json_table_column
        )
        params += columns_params
        sql = f"JSON_TABLE({document_sql}, '{path}' COLUMNS({columns_sql}))"
        return self.append_source_alias(sql, expr), params

    def join_source_columns(self, columns: List[Any], render_column: Any) -> Tuple[str, tuple]:
        """Render a projection source's whole ``COLUMNS`` list.

        ``JSON_TABLE`` and ``XMLTABLE`` both take a list of column projections
        and both spell their entries differently, so only the joining and the
        parameter accumulation are shared.

        Args:
            columns: The column projections, in order.
            render_column: Callable rendering one entry to a
                ``(sql, params)`` tuple.

        Returns:
            A ``(sql, params)`` tuple: the comma-joined entries and the
            parameters every entry contributed, in order.
        """
        entries_sql = []
        all_params: List[Any] = []
        for column in columns:
            entry_sql, entry_params = render_column(column)
            entries_sql.append(entry_sql)
            all_params.extend(entry_params)
        return ", ".join(entries_sql), tuple(all_params)

    def format_json_table_column(self, expr: "JSONTableColumn") -> Tuple[str, tuple]:
        """Render one entry of a JSON_TABLE ``COLUMNS`` list.

        Args:
            expr: An entry exposing ``name``, ``path`` and ``data_type``.

        Returns:
            A ``(sql, params)`` tuple for the ``name type PATH 'path'``
            fragment; a JSON path is a literal, so it binds nothing and only the
            declared type can contribute a parameter.

        Raises:
            TypeError: *expr* is not a usable expr projection.
        """
        if not isinstance(expr, JSONTableColumn):
            raise TypeError(
                f"A JSON_TABLE expr must be a JSONTableColumn, "
                f"got {type(expr).__name__}"
            )
        name = expr.name
        path = expr.path
        type_sql, params = self.format_source_column_type(expr)
        escaped_path = self.escape_sql_string(path)
        sql = (
            f"{self.format_identifier(name)} {type_sql} PATH '{escaped_path}'"
        )
        return sql, params

    def format_source_column_type(self, expr: "JSONTableColumn | XMLTableColumn") -> Tuple[str, tuple]:
        """Render the declared result type of a projection expr.

        A expr's type is a clause of its own, so an expression type is asked
        to render.  A plain one is a name, and a name is claimed by the
        framework's name node -- whose name the grammar validates, because a
        type position cannot take a bound parameter.

        Args:
            expr: A expr projection exposing ``data_type``.

        Returns:
            A ``(sql, params)`` tuple; a type written as plain text binds
            nothing, while an expression type carries its own parameters.

        Raises:
            TypeError: *expr* declares no usable ``data_type``.
        """
        data_type = expr.data_type
        if data_type is None:
            raise TypeError(
                f"A {type(expr).__name__} must declare a data_type, "
                f"got {type(expr).__name__}"
            )
        if isinstance(data_type, BaseExpression):
            return data_type.to_sql()
        from ...expression.types import DataType

        type_sql, type_params = DataType.as_type(self, data_type).to_sql()
        return type_sql, type_params

    def format_xml_table(self, expr: "XmlTableSource") -> Tuple[str, tuple]:
        """Render a :class:`~...expression.sources.XmlTableSource`.

        SQL/XML XMLTABLE takes the context item, any ``PASSING`` bindings, the
        row pattern, and the column list, in that order.

        Args:
            expr: The projection, exposing ``expr`` (the document, or
                ``None`` when ``passing`` supplies it), ``row_path`` (the
                XPath), ``columns``, optional ``passing`` and an optional
                alias.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: If this dialect has no XMLTABLE.
            TypeError: No document is reachable -- neither ``expr`` nor
                ``passing`` supplies one.
        """
        self.check_feature_support("supports_xmltable", "XMLTABLE")
        parts: List[str] = []
        all_params: List[Any] = []
        if expr.source is not None:
            document_sql, document_params = self.format_source_document(expr.source)
            parts.append(document_sql)
            all_params.extend(document_params)
        elif not expr.passing:
            raise TypeError(
                "XmlTableSource needs a document: pass `expr`, or a "
                "`passing` binding that supplies one."
            )
        for binding in expr.passing or ():
            binding_sql, binding_params = self.format_source_document(binding)
            parts.append(f"PASSING {binding_sql}")
            all_params.extend(binding_params)
        row_path = self.escape_sql_string(expr.row_path)
        parts.append(f"PASSING '{row_path}'")
        columns_sql, columns_params = self.join_source_columns(
            expr.columns, self.format_xml_table_column
        )
        all_params.extend(columns_params)
        parts.append(f"COLUMNS({columns_sql})")
        sql = f"XMLTABLE({' '.join(parts)})"
        return self.append_source_alias(sql, expr), tuple(all_params)

    def format_xml_table_column(self, expr: "XMLTableColumn") -> Tuple[str, tuple]:
        """Render one entry of an XMLTABLE ``COLUMNS`` list.

        Args:
            expr: An entry exposing ``name`` and ``data_type``, and
                optionally ``path``, ``default`` and ``for_ordinality``.

        Returns:
            A ``(sql, params)`` tuple for this entry's fragment. Unlike a JSON
            path, an XML expr's ``PATH`` and ``DEFAULT`` are clauses that may
            bind, so their parameters are carried up.

        Raises:
            TypeError: *expr* exposes no usable ``name``.
        """
        if not isinstance(expr, XMLTableColumn):
            raise TypeError(
                f"An XMLTABLE expr must be an XMLTableColumn, "
                f"got {type(expr).__name__}"
            )
        name = expr.name
        type_sql, all_params = self.format_source_column_type(expr)
        fragment = f"{self.format_identifier(name)} {type_sql}"
        for spelling, value in (("PATH", expr.path), ("DEFAULT", expr.default)):
            if value is None:
                continue
            value_sql, value_params = self.format_source_document(value)
            fragment = f"{fragment} {spelling} {value_sql}"
            all_params += value_params
        return fragment, all_params
