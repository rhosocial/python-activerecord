"""Table DDL: the capability switches, validators, and formatters of one domain.

CREATE, DROP, ALTER and the SQL-standard CREATE TABLE variants (AS, LIKE, CLONE,
USING TEMPLATE) are one functional domain, so the group answers one capability
question whose master gate is ``supports_create_table``.
"""

from rhosocial.activerecord.backend.expression.statements import (
    TableCheckConstraint,
    TableForeignKeyConstraint,
)


from ...expression.statements.ddl_alter import (
    AlterTableAction,
)


from ...expression.objects import Table


from enum import Enum


from typing import Any, List, Tuple, TYPE_CHECKING


from ..exceptions import UnsupportedFeatureError


class TableMixin:
    __capability_kind__ = "container"

    def _ddl_bind_parameter_reason(self, feature: str) -> str:
        """Why this dialect does not carry bind parameters in a CTAS body.

        A backend that refuses them for a *measured* reason overrides this
        and quotes the engine's own answer, so the refusal says why rather
        than only that. This default names the fact and leaves it there.
        """
        return f"{self.name} does not carry bind parameters in a CTAS body."

    def supports_create_table(self) -> bool:
        """Whether CREATE TABLE is supported.

        Defaults to True.
        """
        return True

    def supports_temporary_table(self) -> bool:
        """Whether TEMPORARY tables are supported.

        Defaults to True.
        """
        return True

    def supports_if_not_exists_table(self) -> bool:
        """Whether CREATE TABLE IF NOT EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_create_or_replace_table(self) -> bool:
        """Whether ``CREATE OR REPLACE TABLE`` is supported.

        Defaults to ``False``; Snowflake/BigQuery/MariaDB override to True.
        """
        return False

    def supports_unlogged_table(self) -> bool:
        """Whether ``CREATE UNLOGGED TABLE`` is supported.

        Defaults to ``False``; PostgreSQL overrides to True.
        """
        return False

    def supports_transient_table(self) -> bool:
        """Whether ``CREATE TRANSIENT TABLE`` is supported.

        Defaults to ``False``; Snowflake overrides to True.
        """
        return False

    def supports_table_tablespace(self) -> bool:
        """Whether tablespace specification is supported.

        Defaults to False.
        """
        return False

    def supports_table_comment(self) -> bool:
        """Whether inline ``COMMENT 'text'`` on ``CREATE TABLE`` is supported.

        Defaults to ``False``; MySQL, MariaDB, and ClickHouse override to True.
        """
        return False

    def supports_inline_index(self) -> bool:
        """Whether CREATE TABLE accepts inline index definitions.

        Inline index clauses inside CREATE TABLE are a dialect convenience of
        MySQL/MariaDB/ClickHouse; the SQL-standard form is the standalone
        CREATE INDEX statement. The generic ``format_create_table_statement``
        raises UnsupportedFeatureError when an expression carries inline
        indexes but this switch is False.

        Defaults to False (SQL-standard behavior).
        """
        return False

    def supports_table_inheritance(self) -> bool:
        """Whether table inheritance (``INHERITS (parent, ...)``) is supported.

        Defaults to False; PostgreSQL (and compatible dialects) override to
        True. When a declaration carries ``inherits`` and this is False, the
        generic helper raises ``UnsupportedFeatureError`` instead of emitting
        a clause the database would reject.
        """
        return False

    def validate_create_table_temporary_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: TEMPORARY tables are supported. Returns True or raises."""
        if expr.temporary and not self.supports_temporary_table():
            raise UnsupportedFeatureError(
                self.name,
                "TEMPORARY TABLE",
                f"{self.name} does not support TEMPORARY tables.",
            )
        return True

    def validate_create_table_if_not_exists_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: CREATE TABLE IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_if_not_exists_table():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE TABLE IF NOT EXISTS",
                f"{self.name} does not support CREATE TABLE IF NOT EXISTS.",
            )
        return True

    def validate_create_table_tablespace_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: table TABLESPACE is supported. Returns True or raises."""
        if expr.tablespace and not self.supports_table_tablespace():
            raise UnsupportedFeatureError(
                self.name,
                "TABLESPACE",
                f"{self.name} does not support table tablespaces.",
            )
        return True

    def validate_create_table_inheritance_supported(self, expr: "CreateTableStatement") -> bool:
        """One check: table inheritance is supported. Returns True or raises."""
        if expr.inherits and not self.supports_table_inheritance():
            raise UnsupportedFeatureError(
                self.name,
                "INHERITS",
                f"{self.name} does not support table inheritance.",
            )
        return True

    def validate_create_table_options_or_replace_supported(
        self, expr: "CreateTableOptions"
    ) -> bool:
        """One check: CREATE OR REPLACE TABLE is supported. Returns True or raises."""
        if expr.or_replace and not self.supports_create_or_replace_table():
            raise UnsupportedFeatureError(self.name, "CREATE OR REPLACE TABLE")
        return True

    def validate_table_comment_supported(self, expr: "TableCommentClause") -> bool:
        """One check: inline table comments are supported. Returns True or raises."""
        if not self.supports_table_comment():
            raise UnsupportedFeatureError(
                self.name,
                "TABLE COMMENT",
                f"{self.name} does not support an inline table comment.",
            )
        return True

    def format_create_table_statement(self, expr: "CreateTableStatement") -> Tuple[str, tuple]:
        """Format CREATE TABLE statement (generic implementation).

        Handles the explicit-schema form only (columns, constraints, storage,
        table comment, tablespace, inherits, partition). CTAS / LIKE / CLONE
        have their own expressions and formatters -- this method does not
        touch them.

        The ``table_options.comment`` inline clause is rendered after the
        column list and storage options, before any PARTITION BY clause, and
        only on dialects whose :meth:`supports_table_comment` is True; on the
        others a declared comment raises ``UnsupportedFeatureError`` instead
        of being silently dropped.

        Args:
            expr: CreateTableStatement carrying the table reference, column
                definitions, constraints, and optional storage, table comment,
                tablespace, inherits, and partition clauses.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableStatement.table`` is not a Table. Another
            object kind would have had its own name rendered as the table's.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateTableStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )
        all_params: List[Any] = []
        options_part = ""
        table_options = expr.table_options
        if table_options is not None:
            options_sql, options_params = table_options.to_sql()
            if options_sql:
                options_part = options_sql + " "
            all_params.extend(options_params)
        self.validate_create_table_temporary_supported(expr)
        self.validate_create_table_if_not_exists_supported(expr)
        temp_part = "TEMPORARY " if expr.temporary else ""
        not_exists_part = "IF NOT EXISTS " if expr.if_not_exists else ""
        table_sql, table_params = expr.table.to_sql()
        all_params.extend(table_params)
        table_part = f"CREATE {options_part}{temp_part}TABLE {not_exists_part}{table_sql} "
        column_parts = []
        for col_def in expr.columns:
            col_sql, col_params = self.format_column_definition(col_def)
            column_parts.append(col_sql)
            all_params.extend(col_params)
        all_def_parts = [", ".join(column_parts)]
        from ...expression.statements import (
            ConstraintValidation,
        )

        for t_const in expr.table_constraints:
            # NOT VALID only means something when the constraint is *added*;
            # CREATE TABLE validates as it goes, so it is refused here. The
            # guard is about the trait alone: a constraint without one is
            # rendered like any other.
            if t_const.validation is not None and isinstance(
                t_const.branch, (TableCheckConstraint, TableForeignKeyConstraint)
            ):
                validation = t_const.validation
                value = (
                    validation.value if isinstance(validation, ConstraintValidation) else validation
                )
                if "".join(str(value).strip().upper().split()) in {"NOTVALID", "NOVALIDATE"}:
                    raise ValueError("NOT VALID is only valid when adding a constraint")
            const_sql, const_params = self.format_table_constraint(t_const)
            if const_sql:
                all_def_parts.append(const_sql)
                all_params.extend(const_params)
        full_column_def = "(" + ", ".join(all_def_parts) + ")"
        parts = [table_part + full_column_def]
        if expr.storage_options is not None:
            storage_sql, storage_params = expr.storage_options.to_sql()
            if storage_sql:
                parts.append(storage_sql)
                all_params.extend(storage_params)
        table_comment = table_options.comment if table_options is not None else None
        if table_comment is not None:
            comment_sql, comment_params = self.format_table_comment_clause(table_comment)
            parts.append(comment_sql)
            all_params.extend(comment_params)
        if expr.tablespace:
            self.validate_create_table_tablespace_supported(expr)
            parts.append(f" TABLESPACE {self.format_identifier(expr.tablespace)}")
        if expr.inherits:
            self.validate_create_table_inheritance_supported(expr)
            inherits_str = ", ".join(self.format_identifier(table) for table in expr.inherits)
            parts.append(f" INHERITS ({inherits_str})")
        if expr.partition is not None:
            partition_sql, partition_params = expr.partition.to_sql()
            if partition_sql:
                parts.append(partition_sql)
                all_params.extend(partition_params)
        if expr.indexes:
            raise UnsupportedFeatureError(
                self.name,
                "inline index in CREATE TABLE",
                f"{self.name} does not support inline index definitions in "
                "CREATE TABLE. Emit standalone CreateIndexStatement instead.",
            )
        return "".join(parts), tuple(all_params)

    def format_create_table_options(self, expr: "CreateTableOptions") -> Tuple[str, tuple]:
        """Format the generic ``CREATE`` header modifier.

        The generic layer renders only the standard ``OR REPLACE`` qualifier
        (capability-gated by :meth:`supports_create_or_replace_table`).
        Backend-specific header modifiers (``UNLOGGED`` / ``TRANSIENT`` / …)
        are added by the owning backend's ``XxxCreateTableOptions`` override,
        which must accept both the generic and its own instance.

        Args:
            expr: The CreateTableOptions clause carrying the flags.

        Returns:
            Tuple of (qualifier string, parameters tuple); empty string when no
            flag is set.

        Raises:
            UnsupportedFeatureError: If ``or_replace`` is requested but the
                dialect does not support it.
        """
        parts: List[str] = []
        if expr.or_replace:
            self.validate_create_table_options_or_replace_supported(expr)
            parts.append("OR REPLACE")
        return " ".join(parts), ()

    def format_table_comment(self, expr: str) -> Tuple[str, tuple]:
        """Render a table-level ``COMMENT 'text'`` clause.

        Generic reusable implementation: ``COMMENT '<escaped>'``.  Dialects
        that advertise :meth:`supports_table_comment` inherit this rendering
        as-is; dialects with a different grammar override the method.

        The statement renderer appends the returned clause after the column
        list and storage options, before any PARTITION BY clause.
        """
        escaped = self.escape_sql_string(expr)
        return f"COMMENT '{escaped}'", ()

    def format_table_comment_clause(self, expr: "TableCommentClause") -> Tuple[str, tuple]:
        """Render the inline table-comment expr of ``CREATE TABLE``.

        Returns the fragment **with a leading space** so the statement
        renderer can append it directly after the column list / storage
        options.  The text grammar is delegated to :meth:`format_table_comment`
        so backends override only the text form (e.g. Snowflake's
        ``COMMENT = '<text>'``, BigQuery's ``OPTIONS(description='<text>')``).

        Args:
            expr: The :class:`TableCommentClause` carrying the text.

        Returns:
            Tuple of (SQL fragment with leading space, parameters tuple).

        Raises:
            UnsupportedFeatureError: If :meth:`supports_table_comment` is
                False for the dialect.
        """
        self.validate_table_comment_supported(expr)
        text_sql, params = self.format_table_comment(expr.comment)
        return f" {text_sql}", params

    def supports_drop_table(self) -> bool:
        """Whether DROP TABLE is supported.

        Defaults to True.
        """
        return True

    def supports_if_exists_table(self) -> bool:
        """Whether DROP TABLE IF EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_drop_table_cascade(self) -> bool:
        """Whether DROP TABLE accepts the CASCADE keyword (SQL-standard form).

        Defaults to True (optimistic) so that DummyDialect exercises the full
        generic rendering path; actual backends override to reflect whether the
        CASCADE token is valid syntax for their DROP TABLE statement. The
        switch governs syntax only and is silent on whether the database truly
        drops dependent objects (e.g. MySQL/MariaDB parse-but-ignore CASCADE
        still report True).

        Oracle-specific CASCADE CONSTRAINTS / PURGE handling lives in the Oracle
        backend protocol and overrides format_drop_table_statement; this default
        only renders the standard CASCADE token.
        """
        return True

    def supports_drop_table_restrict(self) -> bool:
        """Whether DROP TABLE accepts the RESTRICT keyword.

        Defaults to True (optimistic); backends that do not recognize RESTRICT
        override to False, in which case the generic helper raises
        UnsupportedFeatureError when a caller asks for restrict behavior.
        """
        return True

    def supports_purge_on_drop_table(self) -> bool:
        """Whether DROP TABLE accepts the PURGE option (bypass the recycle bin).

        Defaults to False; Oracle (and compatible dialects) override to True.
        When a caller requests ``purge`` and this is False, the generic helper
        raises ``UnsupportedFeatureError`` instead of silently dropping it.
        """
        return False

    def validate_drop_table_if_exists_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_if_exists_table():
            raise UnsupportedFeatureError(
                self.name,
                "DROP TABLE IF EXISTS",
            )
        return True

    def validate_drop_table_cascade_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE CASCADE is supported. Returns True or raises."""
        if expr.cascade and not self.supports_drop_table_cascade():
            raise UnsupportedFeatureError(
                self.name,
                "DROP TABLE ... CASCADE",
            )
        return True

    def validate_drop_table_restrict_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE RESTRICT is supported. Returns True or raises."""
        if expr.restrict and not self.supports_drop_table_restrict():
            raise UnsupportedFeatureError(
                self.name,
                "DROP TABLE ... RESTRICT",
            )
        return True

    def validate_drop_table_purge_supported(self, expr: "DropTableStatement") -> bool:
        """One check: DROP TABLE PURGE is supported. Returns True or raises."""
        if expr.purge and not self.supports_purge_on_drop_table():
            raise UnsupportedFeatureError(
                self.name,
                "DROP TABLE ... PURGE",
            )
        return True

    def format_drop_table_statement(self, expr: "DropTableStatement") -> Tuple[str, tuple]:
        """Format DROP TABLE statement (generic implementation).

        Renders ``DROP TABLE [IF EXISTS] <table> [CASCADE | RESTRICT]`` with
        capability gating: if the dialect reports ``supports_drop_table_cascade``
        (resp. ``supports_drop_table_restrict``) as False, asking for the
        corresponding behavior raises ``UnsupportedFeatureError`` instead of
        emitting a token the database would reject (or silently drop).

        Backend-specific cascade forms that have no cross-vendor commonality
        (e.g. Oracle's CASCADE CONSTRAINTS plus PURGE) are NOT handled here;
        backends override this method to render their own form.

        Args:
            expr: DropTableStatement carrying the table reference, optional
                ``if_exists`` flag, and optional ``cascade`` flag.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``DropTableStatement.table`` is not a Table. Another object
            kind would have had its own name rendered as the table's.
            UnsupportedFeatureError: If CASCADE or RESTRICT is requested but not
                supported by the dialect.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"DropTableStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )
        self.validate_drop_table_if_exists_supported(expr)
        self.validate_drop_table_cascade_supported(expr)
        self.validate_drop_table_restrict_supported(expr)
        self.validate_drop_table_purge_supported(expr)

        parts = ["DROP TABLE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        table_sql, table_params = expr.table.to_sql()
        parts.append(table_sql)
        if expr.cascade:
            parts.append("CASCADE")
        elif expr.restrict:
            parts.append("RESTRICT")
        if expr.purge:
            parts.append("PURGE")
        return " ".join(parts), table_params

    def supports_alter_table(self) -> bool:
        """Whether ALTER TABLE is supported.

        Defaults to True.
        """
        return True

    def supports_rename_table(self) -> bool:
        """Whether RENAME TABLE is supported.

        Defaults to True.
        """
        return True

    def supports_rename_column(self) -> bool:
        """Whether RENAME COLUMN is supported.

        Defaults to True.
        """
        return True

    def supports_alter_column_type(self) -> bool:
        """Whether altering column data type is supported.

        Defaults to True.
        """
        return True

    def supports_alter_column_default(self) -> bool:
        """Whether ALTER COLUMN SET DEFAULT / DROP DEFAULT is supported.

        Defaults to False.
        """
        return False

    def supports_alter_column_nullability(self) -> bool:
        """Whether ALTER COLUMN SET NOT NULL / DROP NOT NULL is supported.

        Defaults to False.
        """
        return False

    def supports_alter_table_index_actions(self) -> bool:
        """Whether ADD/DROP INDEX via ALTER TABLE is supported.

        Defaults to False.
        """
        return False

    def format_alter_table_statement(self, expr: "AlterTableStatement") -> Tuple[str, tuple]:
        """Format an ALTER TABLE statement carrying one action.

        One expression renders one statement, and that statement carries one
        action: the action is the unit the caller plans, authorizes and
        reports. The caller emits one ``AlterTableStatement`` per action and
        orders them itself.

        Args:
            expr: AlterTableStatement carrying the table name and the action
                to render.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``AlterTableStatement.table`` is not a Table. Another object
            kind would have had its own name rendered as the table's.
            TypeError: ``AlterTableStatement.action`` is not an implementation
            of AlterTableAction. Another kind has no action clause to dispatch
            on, so nothing would be rendered for it.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"AlterTableStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )

        # AlterTableAction is an abstract base and cannot be instantiated, so
        # this reports that the entry is not an implementation of it
        # rather than naming a concrete type.
        if not isinstance(expr.action, AlterTableAction):
            raise TypeError(
                f"AlterTableStatement.action must be an AlterTableAction implementation, "
                f"got {type(expr.action).__name__}"
            )

        action_sql, action_params = expr.action.to_sql()
        table_sql = expr.table.to_sql()[0]
        return f"ALTER TABLE {table_sql} {action_sql}", tuple(action_params)

    def supports_add_column_if_not_exists(self) -> bool:
        """Whether ``ADD COLUMN IF NOT EXISTS`` is supported.

        Defaults to ``False``; backends that support the vendor extension
        override this to return ``True``.
        """
        return False

    def supports_drop_column_if_exists(self) -> bool:
        """Whether ``DROP COLUMN IF EXISTS`` is supported.

        Defaults to ``False``; backends that support the vendor extension
        override this to return ``True``.
        """
        return False

    def supports_drop_constraint_if_exists(self) -> bool:
        """Whether ``DROP CONSTRAINT IF EXISTS`` is supported.

        Defaults to ``False``; backends that support the vendor extension
        override this to return ``True``.
        """
        return False

    def supports_create_table_as(self) -> bool:
        """Whether ``CREATE TABLE ... AS <query>`` (CTAS) is supported.

        Defaults to ``True``: CTAS is broadly portable and the generic
        renderer emits the portable ``AS <query>`` form (no parentheses).
        """
        return True

    def supports_create_table_as_bind_parameters(self) -> bool:
        """Whether a CTAS body may carry bind parameters.

        Defaults to ``False``. A DDL statement carries no bind parameters
        unless the dialect says it can, and the body of a CTAS is the one
        DDL body that is a query, so this is the question this probe
        answers.

        The two differ by engine, and the answer is measured rather than
        assumed:

        * PostgreSQL accepts them -- the body is executed once, so a bound
          value is meaningful (19beta4: ``CREATE TABLE t AS SELECT $1 FROM
          s`` creates the table).
        * MySQL and MariaDB accept them; their "parameters" are
          interpolated client-side, so the value is baked into the text.
        * ClickHouse accepts them, for the same reason.
        * Oracle refuses them: Oracle's DDL statements never take bind
          variables, and the driver rejects the statement before the
          server sees it (``DPY-4009: 0 positional bind values are
          required but 1 were provided``).

        A dialect that does not answer refuses the statement by name, with
        the way out named -- build the query with an inlined literal.
        """
        return False

    def validate_create_table_as_supported(self, expr: "CreateTableAsStatement") -> bool:
        """One check: CREATE TABLE ... AS is supported. Returns True or raises."""
        if not self.supports_create_table_as():
            raise UnsupportedFeatureError(self.name, "CREATE TABLE ... AS")
        return True

    def validate_create_table_as_with_data_supported(self, expr: "CreateTableAsStatement") -> bool:
        """One check: the requested WITH [NO] DATA clause is supported. Returns True or raises."""
        if expr.with_data or expr.no_data:
            if not self.supports_with_data_clause():
                feature = "WITH DATA" if expr.with_data else "WITH NO DATA"
                raise UnsupportedFeatureError(
                    self.name,
                    feature,
                    f"{self.name} does not support {feature} for CREATE TABLE AS.",
                )
        return True

    def format_create_table_as_statement(self, expr: "CreateTableAsStatement") -> Tuple[str, tuple]:
        """Format ``CREATE TABLE ... AS <query>`` (generic CTAS implementation).

        Emits the portable form::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table>
                [<storage options>] AS <query> [WITH [NO] DATA]

        The query is rendered **without parentheses** -- parenthesising is
        rejected by SQLite (and several other engines). ``WITH [NO] DATA`` is
        only appended when :attr:`CreateTableAsStatement.with_data` is set
        (PostgreSQL semantics).

        Args:
            expr: CreateTableAsStatement carrying the target table and query.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableAsStatement.table`` is not a Table. Another
            object kind would have had its own name rendered as the table's.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateTableAsStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )
        self.validate_create_table_as_supported(expr)

        self.validate_create_table_as_with_data_supported(expr)

        all_params: List[Any] = []
        temp_part = "TEMPORARY " if expr.temporary else ""
        not_exists_part = "IF NOT EXISTS " if expr.if_not_exists else ""
        table_sql, table_params = expr.table.to_sql()
        all_params.extend(table_params)
        parts = [f"CREATE {temp_part}TABLE {not_exists_part}{table_sql}"]

        if expr.storage_options is not None:
            storage_sql, storage_params = expr.storage_options.to_sql()
            if storage_sql:
                parts.append(storage_sql)
                all_params.extend(storage_params)

        query_sql, query_params = expr.as_query.to_sql()
        if query_params and not self.supports_create_table_as_bind_parameters():
            self.refuse_ddl_bind_parameters("CREATE TABLE ... AS with bound parameters")
        parts.append(f"AS {query_sql}")
        all_params.extend(query_params)

        if expr.with_data:
            parts.append(" WITH DATA")
        elif expr.no_data:
            parts.append(" WITH NO DATA")

        return " ".join(parts), tuple(all_params)

    def supports_create_table_like(self) -> bool:
        """Whether ``CREATE TABLE ... LIKE`` is supported.

        Defaults to ``False``. Backends that support the vendor extension
        override this to return ``True`` and inherit the generic
        :meth:`format_create_table_like_statement` rendering; backends with a
        different grammar override the formatter instead.
        """
        return False

    def validate_create_table_like_supported(self, expr: "CreateTableLikeStatement") -> bool:
        """One check: CREATE TABLE ... LIKE is supported. Returns True or raises."""
        if not self.supports_create_table_like():
            raise UnsupportedFeatureError(self.name, "CREATE TABLE ... LIKE")
        return True

    def format_create_table_like_statement(
        self, expr: "CreateTableLikeStatement"
    ) -> Tuple[str, tuple]:
        """Format ``CREATE TABLE ... LIKE`` (generic reusable implementation).

        Renders the common vendor form::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table> LIKE <source>

        Dialects that advertise :meth:`supports_create_table_like` inherit
        this rendering as-is (e.g. MySQL/MariaDB/Snowflake/BigQuery);
        dialects with a different grammar (PostgreSQL's column-list
        ``(LIKE ... [INCLUDING ...])`` clause, ClickHouse's ``AS``) override
        it. Dialects that do not support the form keep
        :meth:`supports_create_table_like` at ``False``.

        ``expr.like_options`` (PostgreSQL INCLUDING/EXCLUDING) is intentionally
        ignored here; PostgreSQL overrides this method.

        Args:
            expr: The LIKE expression carrying the target ``table`` and the
                source ``like_table``.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableLikeStatement.table`` is not a Table. Another
            object kind would have had its own name rendered as the table's.
            TypeError: ``CreateTableLikeStatement.like_table`` is not a Table.
            Another object kind would have had its own name rendered as the copied
            table's.
            UnsupportedFeatureError: If :meth:`supports_create_table_like` is
                False for the dialect.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateTableLikeStatement.table must be a Table, "
                f"got {type(expr.table).__name__}"
            )

        if not isinstance(expr.like_table, Table):
            raise TypeError(
                f"CreateTableLikeStatement.like_table must be a Table, "
                f"got {type(expr.like_table).__name__}"
            )
        self.validate_create_table_like_supported(expr)
        temp_part = "TEMPORARY " if expr.temporary else ""
        not_exists_part = "IF NOT EXISTS " if expr.if_not_exists else ""
        table_sql, table_params = expr.table.to_sql()
        source_sql, source_params = expr.like_table.to_sql()
        parts = [
            f"CREATE {temp_part}TABLE {not_exists_part}{table_sql}",
            f"LIKE {source_sql}",
        ]
        return " ".join(parts), tuple(table_params) + tuple(source_params)

    def supports_create_table_clone(self) -> bool:
        """Whether ``CREATE TABLE ... CLONE/COPY`` is supported.

        Defaults to ``False``; backends with zero-copy clone (Snowflake,
        BigQuery, ClickHouse) override this to return ``True``.
        """
        return False

    def validate_create_table_clone_supported(self, expr: "CreateTableCloneStatement") -> bool:
        """One check: CREATE TABLE ... CLONE/COPY is supported. Returns True or raises."""
        if not self.supports_create_table_clone():
            raise UnsupportedFeatureError(self.name, "CREATE TABLE ... CLONE/COPY")
        return True

    def format_create_table_clone_statement(
        self, expr: "CreateTableCloneStatement"
    ) -> Tuple[str, tuple]:
        """Format ``CREATE TABLE ... CLONE/COPY`` (generic reusable implementation).

        Renders::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table> {CLONE|COPY} <source>
                [COPY GRANTS]

        Backends with different grammar (ClickHouse ``CLONE AS``, BigQuery /
        Snowflake time-travel suffixes) override this method. Dialects that do
        not support the form keep :meth:`supports_create_table_clone` at
        ``False``.

        Args:
            expr: The clone expression carrying the target ``table``, the
                ``source_table``, the ``mode`` (CLONE/COPY) and ``copy_grants``.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableCloneStatement.table`` is not a Table. Another
            object kind would have had its own name rendered as the table's.
            TypeError: ``CreateTableCloneStatement.source_table`` is not a Table.
            Another object kind would have had its own name rendered as the
            source's.
            UnsupportedFeatureError: If :meth:`supports_create_table_clone` is
                False for the dialect.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateTableCloneStatement.table must be a Table, "
                f"got {type(expr.table).__name__}"
            )

        if not isinstance(expr.source_table, Table):
            raise TypeError(
                f"CreateTableCloneStatement.source_table must be a Table, "
                f"got {type(expr.source_table).__name__}"
            )
        self.validate_create_table_clone_supported(expr)
        temp_part = "TEMPORARY " if expr.temporary else ""
        not_exists_part = "IF NOT EXISTS " if expr.if_not_exists else ""
        table_sql, table_params = expr.table.to_sql()
        source_sql, source_params = expr.source_table.to_sql()
        parts = [
            f"CREATE {temp_part}TABLE {not_exists_part}{table_sql}",
            f"{expr.mode.value} {source_sql}",
        ]
        if expr.copy_grants:
            parts.append("COPY GRANTS")
        return " ".join(parts), tuple(table_params) + tuple(source_params)

    def supports_create_table_using_template(self) -> bool:
        """Whether ``CREATE TABLE ... USING TEMPLATE`` is supported.

        Defaults to ``False``; only Snowflake implements it.
        """
        return False

    def validate_create_table_using_template_supported(
        self, expr: "CreateTableFromTemplateStatement"
    ) -> bool:
        """One check: CREATE TABLE ... USING TEMPLATE is supported. Returns True or raises."""
        if not self.supports_create_table_using_template():
            raise UnsupportedFeatureError(self.name, "CREATE TABLE ... USING TEMPLATE")
        return True

    def format_create_table_from_template_statement(
        self, expr: "CreateTableFromTemplateStatement"
    ) -> Tuple[str, tuple]:
        """Format ``CREATE TABLE ... USING TEMPLATE`` (generic reusable implementation).

        Renders::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table>
                USING TEMPLATE <template>

        Args:
            expr: The template expression carrying the target ``table`` and the
                ``template`` query.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableFromTemplateStatement.table`` is not a Table.
            Another object kind would have had its own name rendered as the table's.
            UnsupportedFeatureError: If
                :meth:`supports_create_table_using_template` is False for the
                dialect.
        """
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateTableFromTemplateStatement.table must be a Table, "
                f"got {type(expr.table).__name__}"
            )
        self.validate_create_table_using_template_supported(expr)
        temp_part = "TEMPORARY " if expr.temporary else ""
        not_exists_part = "IF NOT EXISTS " if expr.if_not_exists else ""
        table_sql, table_params = expr.table.to_sql()
        template_sql, template_params = expr.template.to_sql()
        parts = [
            f"CREATE {temp_part}TABLE {not_exists_part}{table_sql}",
            f"USING TEMPLATE {template_sql}",
        ]
        return " ".join(parts), tuple(table_params) + tuple(template_params)


def _normalize_constraint_type(constraint_type: Any, constraint_enum: type, label: str) -> Any:
    if isinstance(constraint_type, constraint_enum):
        return constraint_type
    # Accepts the enum or its spelling, and a spelling may arrive as an enum of
    # another family that spells the same words -- which is a type question, so
    # it is asked with isinstance instead of probed for ``value`` / ``name``.
    if isinstance(constraint_type, Enum):
        raw_value, raw_name = constraint_type.value, constraint_type.name
    else:
        raw_value = raw_name = constraint_type
    candidates = []
    for candidate in (raw_value, raw_name):
        if isinstance(candidate, str):
            normalized = " ".join(candidate.strip().split()).upper()
            candidates.extend((normalized, normalized.replace(" ", "_")))
    for candidate in candidates:
        try:
            return constraint_enum(candidate)
        except ValueError:
            continue
    raise ValueError(f"{label} must be a {constraint_enum.__name__} or its string value")


def normalize_foreign_key_match_type(match_type: Any) -> Any:
    """Return the :class:`ForeignKeyMatchType` for ``match_type``.

    ``None`` passes through: a constraint that names no MATCH type is asking for
    the SQL default, which is not the same as asking for ``SIMPLE`` explicitly
    (a dialect may spell the default and the explicit form differently, or
    refuse one of them).
    """
    from ...expression.statements.ddl_table import ForeignKeyMatchType

    if match_type is None:
        return None
    return _normalize_constraint_type(
        match_type,
        ForeignKeyMatchType,
        "foreign key MATCH type",
    )


if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        AlterTableStatement,
        CreateTableAsStatement,
        CreateTableCloneStatement,
        CreateTableFromTemplateStatement,
        CreateTableLikeStatement,
        CreateTableOptions,
        CreateTableStatement,
        DropTableStatement,
        TableCommentClause,
    )
