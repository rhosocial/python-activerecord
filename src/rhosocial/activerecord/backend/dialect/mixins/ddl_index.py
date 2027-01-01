# src/rhosocial/activerecord/backend/dialect/mixins/ddl_index.py
"""Index DDL: the capability switches, validators, and formatters of one domain."""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.bases import ToSQLProtocol
from rhosocial.activerecord.backend.expression.objects import Index, Table

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        CreateFulltextIndexStatement,
        CreateIndexStatement,
        DropFulltextIndexStatement,
        DropIndexStatement,
        FulltextMatch,
    )


class IndexMixin:
    __capability_kind__ = "container"

    def supports_create_index(self) -> bool:
        """Whether CREATE INDEX is supported.

        Defaults to True.
        """
        return True

    def supports_unique_index(self) -> bool:
        """Whether UNIQUE indexes are supported.

        Defaults to True.
        """
        return True

    def supports_create_index_schema_qualification(self) -> bool:
        """Whether ``CREATE INDEX`` accepts a schema-qualified index name.

        This is a per-statement-position answer: an index is created inside
        its table's schema, so ``CREATE INDEX schema.idx ON table`` is not
        accepted by most engines even where ``DROP INDEX schema.idx`` is.
        Defaults to ``False``; a dialect that genuinely accepts the qualified
        form in ``CREATE INDEX`` returns ``True``.
        """
        return False

    def supports_index_if_not_exists(self) -> bool:
        """Whether CREATE INDEX IF NOT EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_index_type(self) -> bool:
        """Whether index type specification is supported.

        Defaults to False.
        """
        return False

    def supports_partial_index(self) -> bool:
        """Whether partial indexes are supported.

        Defaults to False.
        """
        return False

    def supports_functional_index(self) -> bool:
        """Whether functional indexes are supported.

        Defaults to False.
        """
        return False

    def supports_index_include(self) -> bool:
        """Whether INCLUDE clause is supported.

        Defaults to False.
        """
        return False

    def supports_index_tablespace(self) -> bool:
        """Whether tablespace specification is supported.

        Defaults to False.
        """
        return False

    def supports_concurrent_index(self) -> bool:
        """Whether CREATE INDEX CONCURRENTLY is supported.

        Defaults to False.
        """
        return False

    def validate_create_index_unique_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: UNIQUE indexes are supported. Returns True or raises."""
        if expr.unique and not self.supports_unique_index():
            raise UnsupportedFeatureError(
                self.name, "CREATE UNIQUE INDEX", f"{self.name} does not support UNIQUE indexes."
            )
        return True

    def validate_create_index_concurrent_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: CREATE INDEX CONCURRENTLY is supported. Returns True or raises."""
        if expr.concurrent and not self.supports_concurrent_index():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX CONCURRENTLY",
                f"{self.name} does not support CREATE INDEX CONCURRENTLY.",
            )
        return True

    def validate_create_index_if_not_exists_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: CREATE INDEX IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_index_if_not_exists():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX IF NOT EXISTS",
                f"{self.name} does not support CREATE INDEX IF NOT EXISTS.",
            )
        return True

    def validate_create_index_type_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: CREATE INDEX USING <type> is supported. Returns True or raises."""
        if expr.index_type and not self.supports_index_type():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX USING <type>",
                f"{self.name} does not support index type specification.",
            )
        return True

    def validate_create_index_include_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: CREATE INDEX INCLUDE is supported. Returns True or raises."""
        if expr.include and not self.supports_index_include():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX INCLUDE",
                f"{self.name} does not support CREATE INDEX INCLUDE.",
            )
        return True

    def validate_create_index_partial_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: partial indexes are supported. Returns True or raises."""
        if expr.where and not self.supports_partial_index():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX ... WHERE (partial index)",
                f"{self.name} does not support partial indexes.",
            )
        return True

    def validate_create_index_tablespace_supported(self, expr: "CreateIndexStatement") -> bool:
        """One check: CREATE INDEX TABLESPACE is supported. Returns True or raises."""
        if expr.tablespace and not self.supports_index_tablespace():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE INDEX TABLESPACE",
                f"{self.name} does not support CREATE INDEX TABLESPACE.",
            )
        return True

    def format_create_index_name(self, expr: "CreateIndexStatement") -> str:
        """Format the index name in the CREATE INDEX position.

        When the dialect accepts a schema-qualified index name in this
        position (:meth:`supports_create_index_schema_qualification`), the
        index goes through its own object formatter. Otherwise a schema the
        caller supplied cannot be written on the index: if the table carries
        the same schema, ``ON <table>`` already places the index there and
        only the bare index name is formatted; any other schema is reported as
        unusable rather than silently dropped or emitted as invalid SQL.

        Args:
            expr: The CREATE INDEX statement whose index is being named.

        Returns:
            The formatted index name.

        Raises:
            UnsupportedFeatureError: The index carries a schema that this
                position cannot express and the table does not carry it.
        """
        index = expr.index
        if not index.schema_name or self.supports_create_index_schema_qualification():
            return index.to_sql()[0]
        if index.schema_name != expr.table.schema_name:
            raise UnsupportedFeatureError(
                self.name,
                "schema-qualified index name in CREATE INDEX",
                suggestion=(
                    "name the index bare; its schema is the table's "
                    f"(index schema_name={index.schema_name!r}, "
                    f"table schema_name={expr.table.schema_name!r})"
                ),
            )
        bare_index = Index(
            index.dialect,
            index.name,
            catalog_name=index.catalog_name,
            catalog_need_quote=index.catalog_need_quote,
            name_need_quote=index.name_need_quote,
        )
        return bare_index.to_sql()[0]

    def format_create_index_statement(self, expr: "CreateIndexStatement") -> Tuple[str, tuple]:
        """Format CREATE INDEX statement per SQL standard.

        Args:
            expr: CreateIndexStatement carrying the index definition,
                including optional unique, index type, include, where, and
                tablespace clauses.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateIndexStatement.index`` is not an Index. Another
            object kind would have had its own name formatted as the index's.
            TypeError: ``CreateIndexStatement.table`` is not a Table. Another
            object kind would have had its own name formatted as the table's.
            UnsupportedFeatureError: If the dialect does not support
                specific index options, or the index carries a schema that
                this CREATE INDEX position cannot express.
        """
        if not isinstance(expr.index, Index):
            raise TypeError(
                f"CreateIndexStatement.index must be an Index, " f"got {type(expr.index).__name__}"
            )

        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateIndexStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )
        all_params = []
        parts = ["CREATE"]

        if expr.unique:
            self.validate_create_index_unique_supported(expr)
            parts.append("UNIQUE")
        parts.append("INDEX")

        # CONCURRENTLY is a PostgreSQL extension gated by
        # supports_concurrent_index(); it follows the INDEX keyword
        # (``CREATE [UNIQUE] INDEX CONCURRENTLY ...``).
        if expr.concurrent:
            self.validate_create_index_concurrent_supported(expr)
            parts.append("CONCURRENTLY")

        if expr.if_not_exists:
            self.validate_create_index_if_not_exists_supported(expr)
            parts.append("IF NOT EXISTS")
        parts.append(self.format_create_index_name(expr))
        parts.append("ON")
        parts.append(expr.table.to_sql()[0])

        if expr.index_type:
            self.validate_create_index_type_supported(expr)
            parts.append(f"USING {expr.index_type}")

        col_parts = []
        for col in expr.columns:
            if isinstance(col, ToSQLProtocol):
                col_sql, col_params = col.to_sql()
                col_parts.append(col_sql)
                all_params.extend(col_params)
            else:
                col_parts.append(self.format_identifier(str(col)))
        parts.append(f"({', '.join(col_parts)})")

        if expr.include:
            self.validate_create_index_include_supported(expr)
            include_cols = ", ".join(self.format_identifier(c) for c in expr.include)
            parts.append(f"INCLUDE ({include_cols})")

        if expr.where:
            self.validate_create_index_partial_supported(expr)
            # The WHERE of a partial index is a DDL position: the condition
            # formats inline-only (its literals are lifted to the DDL
            # literal class by the condition preparer).
            where_sql, where_params = expr.where.to_sql()
            parts.append(f"WHERE {where_sql}")
            all_params.extend(where_params)

        if expr.tablespace:
            self.validate_create_index_tablespace_supported(expr)
            parts.append(f"TABLESPACE {self.format_identifier(expr.tablespace)}")

        return " ".join(parts), tuple(all_params)

    def supports_drop_index(self) -> bool:
        """Whether DROP INDEX is supported.

        Defaults to True.
        """
        return True

    def supports_index_if_exists(self) -> bool:
        """Whether DROP INDEX IF EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_drop_index_on_table(self) -> bool:
        """Whether DROP INDEX accepts/requires the ``ON <table>`` clause.

        MySQL/MariaDB/SQL Server use ``DROP INDEX name ON table``;
        PostgreSQL/SQLite/Oracle drop indexes by name without ``ON``.
        When False, the generic ``format_drop_index_statement`` omits the
        ``ON <table>`` suffix even if the expression carries a table name.

        Defaults to True.
        """
        return True

    def validate_drop_index_concurrent_supported(self, expr: "DropIndexStatement") -> bool:
        """One check: DROP INDEX CONCURRENTLY is supported. Returns True or raises."""
        if expr.concurrent and not self.supports_concurrent_index():
            raise UnsupportedFeatureError(
                self.name,
                "DROP INDEX CONCURRENTLY",
                f"{self.name} does not support DROP INDEX CONCURRENTLY.",
            )
        return True

    def validate_drop_index_if_exists_supported(self, expr: "DropIndexStatement") -> bool:
        """One check: DROP INDEX IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_index_if_exists():
            raise UnsupportedFeatureError(
                self.name,
                "DROP INDEX IF EXISTS",
                f"{self.name} does not support DROP INDEX IF EXISTS.",
            )
        return True

    def format_drop_index_statement(self, expr: "DropIndexStatement") -> Tuple[str, tuple]:
        """Format DROP INDEX statement per SQL standard.

        Args:
            expr: DropIndexStatement carrying the index name, optional
                ``if_exists`` flag, and optional table name.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``DropIndexStatement.index`` is not an Index. Another object
            kind would have had its own name formatted as the index's.
            TypeError: ``DropIndexStatement.table`` is not a Table. Another object
            kind would have had its own name formatted as the table's.
            UnsupportedFeatureError: If the dialect does not support
                DROP INDEX IF EXISTS.
        """
        if not isinstance(expr.index, Index):
            raise TypeError(
                f"DropIndexStatement.index must be an Index, " f"got {type(expr.index).__name__}"
            )

        if expr.table is not None and not isinstance(expr.table, Table):
            raise TypeError(
                f"DropIndexStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )
        self.validate_drop_index_concurrent_supported(expr)
        self.validate_drop_index_if_exists_supported(expr)
        parts = ["DROP INDEX"]
        if expr.concurrent:
            parts.append("CONCURRENTLY")
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.index.to_sql()[0])
        if expr.table and self.supports_drop_index_on_table():
            parts.append("ON")
            parts.append(expr.table.to_sql()[0])
        return " ".join(parts), ()

    def supports_fulltext_index(self) -> bool:
        """Whether MySQL-style ``CREATE FULLTEXT INDEX`` DDL is supported.

        This method reports the ability to issue a DDL statement that
        creates a dedicated fulltext index structure.  It does *not*
        indicate whether the dialect can perform full-text search queries
        — that is the responsibility of :meth:`supports_fulltext_search`.

        For most dialects index creation and query capability go hand in
        hand (MySQL, MariaDB, SQL Server) — creating a FULLTEXT index
        automatically enables ``MATCH ... AGAINST`` queries.  Dialects
        that provide full-text search through a *different* DDL mechanism
        (e.g. PostgreSQL ``GIN`` on ``to_tsvector``, SQLite ``FTS5``
        virtual tables) must override both methods independently.

        Defaults to False.
        """
        return False

    def supports_fulltext_search(self) -> bool:
        """Whether full-text search **querying** is supported.

        Separates query capability from DDL capability reported by
        :meth:`supports_fulltext_index`.  For dialects where the two
        are symmetric the default delegates to ``supports_fulltext_index()``.

        Dialects whose query-side full-text support works through a
        different indexing mechanism (PostgreSQL ``tsvector``/``tsquery``,
        SQLite ``FTS5``) **must** override this method to report their
        actual query capability, which may differ from the DDL-only
        ``supports_fulltext_index()``.
        """
        return self.supports_fulltext_index()

    def supports_fulltext_parser(self) -> bool:
        """Whether FULLTEXT parser plugin (``WITH PARSER``) is supported.

        Defaults to False.
        """
        return False

    def supports_fulltext_boolean_mode(self) -> bool:
        """Whether BOOLEAN MODE is supported.

        Defaults to the result of :meth:`supports_fulltext_index`.
        """
        return self.supports_fulltext_index()

    def supports_fulltext_query_expansion(self) -> bool:
        """Whether QUERY EXPANSION is supported.

        Defaults to the result of :meth:`supports_fulltext_index`.
        """
        return self.supports_fulltext_index()

    def format_create_fulltext_index_statement(
        self, expr: "CreateFulltextIndexStatement"
    ) -> Tuple[str, tuple]:
        """Format CREATE FULLTEXT INDEX statement from expression object.

        Args:
            expr: CreateFulltextIndexStatement carrying the index name, table
                name, columns, and optional parser.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateFulltextIndexStatement.index`` is not an Index.
            Another object kind would have had its own name formatted as the index's.
            TypeError: ``CreateFulltextIndexStatement.table`` is not a Table.
            Another object kind would have had its own name formatted as the table's.
            UnsupportedFeatureError: If the dialect does not support full-text
                indexing, or the index carries a schema this CREATE INDEX
                position cannot express.
        """
        if not isinstance(expr.index, Index):
            raise TypeError(
                f"CreateFulltextIndexStatement.index must be an Index, "
                f"got {type(expr.index).__name__}"
            )

        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateFulltextIndexStatement.table must be a Table, "
                f"got {type(expr.table).__name__}"
            )
        if not self.supports_fulltext_index():
            raise UnsupportedFeatureError(self.name, "FULLTEXT INDEX")

        parts = ["CREATE FULLTEXT INDEX"]
        if expr.if_not_exists:
            if not self.supports_index_if_not_exists():
                raise UnsupportedFeatureError(
                    self.name,
                    "CREATE INDEX IF NOT EXISTS",
                    f"{self.name} does not support CREATE INDEX IF NOT EXISTS.",
                )
            parts.append("IF NOT EXISTS")
        parts.append(self.format_create_index_name(expr))
        parts.append("ON")
        parts.append(expr.table.to_sql()[0])

        cols_str = ", ".join(self.format_identifier(c) for c in expr.columns)
        parts.append(f"({cols_str})")

        if expr.parser:
            if not self.supports_fulltext_parser():
                raise UnsupportedFeatureError(
                    self.name,
                    "FULLTEXT INDEX WITH PARSER",
                    f"{self.name} does not support FULLTEXT INDEX WITH PARSER.",
                )
            parts.append(f"WITH PARSER {self.format_identifier(expr.parser)}")

        return " ".join(parts), ()

    def format_drop_fulltext_index_statement(
        self, expr: "DropFulltextIndexStatement"
    ) -> Tuple[str, tuple]:
        """Format DROP FULLTEXT INDEX statement from expression object.

        Args:
            expr: DropFulltextIndexStatement carrying the index name, table
                name, and optional ``if_exists`` flag.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``DropFulltextIndexStatement.index`` is not an Index.
            Another object kind would have had its own name formatted as the index's.
            TypeError: ``DropFulltextIndexStatement.table`` is not a Table. Another
            object kind would have had its own name formatted as the table's.
            UnsupportedFeatureError: If the dialect does not support full-text
                indexing.
        """
        if not isinstance(expr.index, Index):
            raise TypeError(
                f"DropFulltextIndexStatement.index must be an Index, "
                f"got {type(expr.index).__name__}"
            )

        if not isinstance(expr.table, Table):
            raise TypeError(
                f"DropFulltextIndexStatement.table must be a Table, "
                f"got {type(expr.table).__name__}"
            )
        if not self.supports_fulltext_index():
            raise UnsupportedFeatureError(self.name, "FULLTEXT INDEX")

        parts = ["DROP INDEX"]
        if expr.if_exists:
            if not self.supports_index_if_exists():
                raise UnsupportedFeatureError(
                    self.name,
                    "DROP INDEX IF EXISTS",
                    f"{self.name} does not support DROP INDEX IF EXISTS.",
                )
            parts.append("IF EXISTS")
        parts.append(expr.index.to_sql()[0])
        parts.append("ON")
        parts.append(expr.table.to_sql()[0])

        return " ".join(parts), ()

    def format_fulltext_match(self, expr: "FulltextMatch") -> Tuple[str, tuple]:
        """Format MATCH ... AGAINST expression.

        Args:
            expr: FulltextMatch carrying the target ``columns``,
                ``search_term``, and optional ``mode``.

        Returns:
            Tuple of (SQL string, parameters tuple) for the MATCH expression.

        Raises:
            UnsupportedFeatureError: If the dialect does not support full-text
                indexing.
        """
        if not self.supports_fulltext_index():
            raise UnsupportedFeatureError(self.name, "FULLTEXT search")

        cols_str = ", ".join(self.format_identifier(c) for c in expr.columns)

        ph = self.get_parameter_placeholder()
        if expr.mode:
            mode_upper = expr.mode.upper()
            if mode_upper == "BOOLEAN":
                return f"MATCH({cols_str}) AGAINST({ph} IN BOOLEAN MODE)", (expr.search_term,)
            elif mode_upper in ("QUERY EXPANSION", "WITH QUERY EXPANSION"):
                return f"MATCH({cols_str}) AGAINST({ph} WITH QUERY EXPANSION)", (expr.search_term,)

        # Default: NATURAL LANGUAGE MODE
        return f"MATCH({cols_str}) AGAINST({ph} IN NATURAL LANGUAGE MODE)", (expr.search_term,)
