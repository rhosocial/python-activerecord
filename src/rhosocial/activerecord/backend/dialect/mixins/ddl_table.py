"""ALTER TABLE and CREATE TABLE variant capabilities.

CREATE TABLE and DROP TABLE have independent capability subsets in
``create_table.py`` and ``drop_table.py``. This container keeps their historical
composition point while owning ALTER TABLE and the CREATE TABLE variants.
"""

from enum import Enum
from typing import TYPE_CHECKING, Any, List, Tuple

from ...expression.objects import Table
from ...expression.statements.ddl_alter import (
    AlterTableAction,
)
from ..exceptions import UnsupportedFeatureError
from .create_table import CreateTableMixin
from .drop_table import DropTableMixin


class TableMixin(CreateTableMixin, DropTableMixin):
    __capability_kind__ = "container"

    def _ddl_bind_parameter_reason(self, feature: str) -> str:
        """Why this dialect does not carry bind parameters in a CTAS body.

        A backend that refuses them for a *measured* reason overrides this
        and quotes the engine's own answer, so the refusal says why rather
        than only that. This default names the fact and leaves it there.
        """
        return f"{self.name} does not carry bind parameters in a CTAS body."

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
        """Whether the shared ``AlterColumnAction(SET DATA TYPE)`` is renderable.

        This is a spelling switch: the node carries only the new type, so a
        grammar that needs the complete column definition answers ``False``
        and the formatter refuses. The feature question is answered by the
        backend's alter-table suggestion. Defaults to True for dialects whose
        formatter implements the node.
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

        One expression formats one statement, and that statement carries one
        action: the action is the unit the caller plans, authorizes and
        reports. The caller emits one ``AlterTableStatement`` per action and
        orders them itself.

        Args:
            expr: AlterTableStatement carrying the table name and the action
                to format.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``AlterTableStatement.table`` is not a Table. Another object
            kind would have had its own name formatted as the table's.
            TypeError: ``AlterTableStatement.action`` is not an implementation
            of AlterTableAction. Another kind has no action clause to dispatch
            on, so nothing would be formatted for it.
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
        formatter emits the portable ``AS <query>`` form (no parentheses).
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
        the way out named -- create the query with an inlined literal.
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

        The query is formatted **without parentheses** -- parenthesising is
        rejected by SQLite (and several other engines). ``WITH [NO] DATA`` is
        only appended when :attr:`CreateTableAsStatement.with_data` is set
        (PostgreSQL semantics).

        Args:
            expr: CreateTableAsStatement carrying the target table and query.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableAsStatement.table`` is not a Table. Another
            object kind would have had its own name formatted as the table's.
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
        :meth:`format_create_table_like_statement` formatting; backends with a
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

        Formats the common vendor form::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table> LIKE <source>

        Dialects that advertise :meth:`supports_create_table_like` inherit
        this formatting as-is (e.g. MySQL/MariaDB/Snowflake/BigQuery);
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
            object kind would have had its own name formatted as the table's.
            TypeError: ``CreateTableLikeStatement.like_table`` is not a Table.
            Another object kind would have had its own name formatted as the copied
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

        Formats::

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
            object kind would have had its own name formatted as the table's.
            TypeError: ``CreateTableCloneStatement.source_table`` is not a Table.
            Another object kind would have had its own name formatted as the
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

        Formats::

            CREATE [TEMPORARY] TABLE [IF NOT EXISTS] <table>
                USING TEMPLATE <template>

        Args:
            expr: The template expression carrying the target ``table`` and the
                ``template`` query.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CreateTableFromTemplateStatement.table`` is not a Table.
            Another object kind would have had its own name formatted as the table's.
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
    )
