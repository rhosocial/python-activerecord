# src/rhosocial/activerecord/backend/dialect/mixins/ddl_view.py
"""View DDL: the capability switches, validators, and formatters of one domain."""

from typing import Any, List, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import (
    MaterializedView,
    View,
)

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        CreateMaterializedViewStatement,
        CreateViewStatement,
        DropMaterializedViewStatement,
        DropViewStatement,
        RefreshMaterializedViewStatement,
    )


class ViewMixin:
    __capability_kind__ = "container"

    def supports_create_view(self) -> bool:
        """Whether CREATE VIEW is supported (defaults to True)."""
        return True

    def supports_create_view_bind_parameters(self) -> bool:
        """Whether a view body may carry bind parameters.

        Defaults to ``False``. A view's definition is *stored and run again
        later*, so a bind that is meaningful while the statement executes
        has no meaning then; that is why PostgreSQL refuses one in its own
        words ("there is no parameter $1", 19beta4).

        The answer is measured rather than assumed. PostgreSQL refuses;
        MySQL and MariaDB accept, because their "parameters" are
        interpolated client-side and the value is baked into the stored
        definition; ClickHouse accepts for the same reason; SQL Server
        refuses; Oracle refuses, because Oracle's DDL statements never take
        bind variables and the driver rejects the statement before the
        server sees it (``DPY-4009``).

        A dialect that does not answer refuses the statement by name, with
        the way out named -- create the query with an inlined literal.
        """
        return False

    def supports_or_replace_view(self) -> bool:
        """Whether CREATE OR REPLACE VIEW is supported (defaults to False)."""
        return False

    def supports_create_or_replace_view(self) -> bool:
        """Whether CREATE OR REPLACE VIEW is supported (defaults to False)."""
        return False

    def supports_temporary_view(self) -> bool:
        """Whether TEMPORARY views are supported (defaults to False)."""
        return False

    def supports_if_not_exists_view(self) -> bool:
        """Whether CREATE VIEW IF NOT EXISTS is supported (defaults to False)."""
        return False

    def supports_view_check_option(self) -> bool:
        """Whether WITH CHECK OPTION is supported (defaults to False)."""
        return False

    def validate_create_view_or_replace_supported(self, expr: "CreateViewStatement") -> bool:
        """One check: CREATE OR REPLACE VIEW is supported. Returns True or raises."""
        if expr.replace and not self.supports_create_or_replace_view():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE OR REPLACE VIEW",
                f"{self.name} does not support CREATE OR REPLACE VIEW.",
            )
        return True

    def validate_create_view_if_not_exists_supported(self, expr: "CreateViewStatement") -> bool:
        """One check: CREATE VIEW IF NOT EXISTS is supported. Returns True or raises."""
        if expr.if_not_exists and not self.supports_if_not_exists_view():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE VIEW IF NOT EXISTS",
                f"{self.name} does not support CREATE VIEW IF NOT EXISTS.",
            )
        return True

    def validate_create_view_check_option_supported(self, expr: "CreateViewStatement") -> bool:
        """One check: WITH CHECK OPTION is supported. Returns True or raises."""
        if expr.options.check_option is not None and not self.supports_view_check_option():
            raise UnsupportedFeatureError(
                self.name,
                "WITH CHECK OPTION",
                f"{self.name} does not support WITH CHECK OPTION.",
            )
        return True

    def format_create_view_statement(self, expr: "CreateViewStatement") -> Tuple[str, tuple]:
        """Format a CREATE VIEW statement.

        Args:
            expr: The CreateViewStatement to format.

        Returns:
            A ``(sql, params)`` tuple where ``params`` holds the parameters
            collected from the view's query.

        Raises:
            TypeError: ``CreateViewStatement.view`` is not a View. Another object
            kind would have had its own name formatted as the view's.
        """
        if not isinstance(expr.view, View):
            raise TypeError(
                f"CreateViewStatement.view must be a View, " f"got {type(expr.view).__name__}"
            )
        from ...expression.statements import ViewCheckOption

        replace_part = ""
        if expr.replace:
            self.validate_create_view_or_replace_supported(expr)
            replace_part = "OR REPLACE "
        temporary_part = "TEMPORARY " if expr.temporary else ""
        if_not_exists_part = ""
        if expr.if_not_exists:
            self.validate_create_view_if_not_exists_supported(expr)
            if_not_exists_part = "IF NOT EXISTS "
        sql_parts = [
            f"CREATE {replace_part}{temporary_part}VIEW {if_not_exists_part}"
            f"{expr.view.to_sql()[0]}"
        ]
        all_params: List[Any] = []
        if expr.column_aliases:
            aliases_str = ", ".join(self.format_identifier(alias) for alias in expr.column_aliases)
            sql_parts.append(f"({aliases_str})")
        query_sql, query_params = expr.query.to_sql()
        if query_params and not self.supports_create_view_bind_parameters():
            self.refuse_ddl_bind_parameters("CREATE VIEW with bound parameters")
        sql_parts.append(f" AS {query_sql}")
        all_params.extend(query_params)
        if expr.options.check_option is not None:
            self.validate_create_view_check_option_supported(expr)
            if expr.options.check_option == ViewCheckOption.LOCAL:
                sql_parts.append(" WITH LOCAL CHECK OPTION")
            elif expr.options.check_option == ViewCheckOption.CASCADED:
                sql_parts.append(" WITH CASCADED CHECK OPTION")
        return " ".join(sql_parts), tuple(all_params)

    def supports_drop_view(self) -> bool:
        """Whether DROP VIEW is supported (defaults to True)."""
        return True

    def supports_if_exists_view(self) -> bool:
        """Whether DROP VIEW IF EXISTS is supported (defaults to False)."""
        return False

    def supports_cascade_view(self) -> bool:
        """Whether DROP VIEW CASCADE is supported (defaults to False)."""
        return False

    def supports_restrict_view(self) -> bool:
        """Whether DROP VIEW RESTRICT is supported (defaults to False)."""
        return False

    def validate_drop_view_supported(self, expr: "DropViewStatement") -> bool:
        """One check: DROP VIEW is supported. Returns True or raises."""
        if not self.supports_drop_view():
            raise UnsupportedFeatureError(
                self.name, "DROP VIEW", f"{self.name} does not support DROP VIEW."
            )
        return True

    def validate_drop_view_if_exists_supported(self, expr: "DropViewStatement") -> bool:
        """One check: DROP VIEW IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_if_exists_view():
            raise UnsupportedFeatureError(
                self.name,
                "DROP VIEW IF EXISTS",
                f"{self.name} does not support DROP VIEW IF EXISTS.",
            )
        return True

    def validate_drop_view_cascade_supported(self, expr: "DropViewStatement") -> bool:
        """One check: DROP VIEW CASCADE is supported. Returns True or raises."""
        if expr.cascade and not self.supports_cascade_view():
            raise UnsupportedFeatureError(
                self.name, "DROP VIEW CASCADE", f"{self.name} does not support DROP VIEW CASCADE."
            )
        return True

    def validate_drop_view_restrict_supported(self, expr: "DropViewStatement") -> bool:
        """One check: DROP VIEW RESTRICT is supported. Returns True or raises."""
        if expr.restrict and not self.supports_restrict_view():
            raise UnsupportedFeatureError(
                self.name, "DROP VIEW RESTRICT", f"{self.name} does not support DROP VIEW RESTRICT."
            )
        return True

    def format_drop_view_statement(self, expr: "DropViewStatement") -> Tuple[str, tuple]:
        """Format a DROP VIEW statement.

        Args:
            expr: The DropViewStatement to format.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is always empty.

        Raises:
            TypeError: ``DropViewStatement.view`` is not a View. Another object
            kind would have had its own name formatted as the view's.
            UnsupportedFeatureError: If the dialect does not support
                DROP VIEW, or IF EXISTS / CASCADE / RESTRICT for DROP VIEW.
        """
        if not isinstance(expr.view, View):
            raise TypeError(
                f"DropViewStatement.view must be a View, " f"got {type(expr.view).__name__}"
            )
        self.validate_drop_view_supported(expr)
        self.validate_drop_view_if_exists_supported(expr)
        self.validate_drop_view_cascade_supported(expr)
        self.validate_drop_view_restrict_supported(expr)
        if_exists_part = "IF EXISTS " if expr.if_exists else ""
        if expr.cascade:
            behavior_part = " CASCADE"
        elif expr.restrict:
            behavior_part = " RESTRICT"
        else:
            behavior_part = ""
        sql = f"DROP VIEW {if_exists_part}{expr.view.to_sql()[0]}{behavior_part}"
        return sql.strip(), ()

    def supports_materialized_view(self) -> bool:
        """Whether materialized views are supported (defaults to False)."""
        return False

    def supports_materialized_view_bind_parameters(self) -> bool:
        """Whether a materialized view body may carry bind parameters.

        Defaults to ``False``. A materialized view's definition is *stored
        and run again later*, so a bind that is meaningful while the
        statement executes has no meaning then; that is why PostgreSQL
        refuses one in its own words ("materialized views may not be
        defined using bound parameters", 19beta4).

        The answer is measured rather than assumed. PostgreSQL refuses;
        ClickHouse accepts, because its "parameters" are interpolated
        client-side and the value is baked into the stored definition;
        Oracle refuses, because Oracle's DDL statements never take bind
        variables and the driver rejects the statement before the server
        sees it (``DPY-4009``).

        A dialect that does not answer refuses the statement by name, with
        the way out named -- create the query with an inlined literal.
        """
        return False

    def supports_refresh_materialized_view(self) -> bool:
        """Whether REFRESH MATERIALIZED VIEW is supported (defaults to False)."""
        return False

    def supports_materialized_view_tablespace(self) -> bool:
        """Whether tablespace for materialized views is supported (defaults to False)."""
        return False

    def supports_materialized_view_storage_options(self) -> bool:
        """Whether storage options for materialized views are supported (defaults to False)."""
        return False

    def supports_materialized_view_restrict(self) -> bool:
        """Whether DROP MATERIALIZED VIEW RESTRICT is supported (defaults to False)."""
        return False

    def supports_with_data_clause(self) -> bool:
        """Whether the ``WITH [NO] DATA`` population clause is supported.

        The clause is shared by ``CREATE TABLE ... AS``, ``CREATE MATERIALIZED
        VIEW`` and ``REFRESH MATERIALIZED VIEW``; the probe is declared once, by
        :class:`MaterializedViewSupport`, and consulted by all three consumers.
        Defaults to False.
        """
        return False

    def format_create_materialized_view_statement(
        self, expr: "CreateMaterializedViewStatement"
    ) -> Tuple[str, tuple]:
        """Format a CREATE MATERIALIZED VIEW statement.

        Args:
            expr: The CreateMaterializedViewStatement to format.

        Returns:
            A ``(sql, params)`` tuple where ``params`` holds the parameters
            collected from the view's query.

        Raises:
            TypeError: ``CreateMaterializedViewStatement.view`` is not a
            MaterializedView. A plain view would format as a well-formed CREATE
            MATERIALIZED VIEW over that view's name.
            UnsupportedFeatureError: If the dialect does not support
                materialized views.
        """
        if not isinstance(expr.view, MaterializedView):
            raise TypeError(
                f"CreateMaterializedViewStatement.view must be a MaterializedView, "
                f"got {type(expr.view).__name__}"
            )
        if not self.supports_materialized_view():
            raise UnsupportedFeatureError(self.name, "CREATE MATERIALIZED VIEW")
        if (expr.with_data or expr.no_data) and not self.supports_with_data_clause():
            feature = "WITH DATA" if expr.with_data else "WITH NO DATA"
            raise UnsupportedFeatureError(
                self.name,
                feature,
                f"{self.name} does not support {feature} for materialized views.",
            )

        parts = ["CREATE MATERIALIZED VIEW"]
        parts.append(expr.view.to_sql()[0])

        if expr.column_aliases:
            cols = ", ".join(self.format_identifier(c) for c in expr.column_aliases)
            parts.append(f"({cols})")

        if expr.tablespace:
            if not self.supports_materialized_view_tablespace():
                raise UnsupportedFeatureError(
                    self.name,
                    "MATERIALIZED VIEW TABLESPACE",
                    f"{self.name} does not support TABLESPACE for materialized views.",
                )
            parts.append(f"TABLESPACE {self.format_identifier(expr.tablespace)}")

        query_sql, query_params = expr.query.to_sql()
        if query_params and not self.supports_materialized_view_bind_parameters():
            self.refuse_ddl_bind_parameters("CREATE MATERIALIZED VIEW with bound parameters")
        parts.append(f"AS {query_sql}")

        if expr.with_data:
            parts.append("WITH DATA")
        elif expr.no_data:
            parts.append("WITH NO DATA")

        return " ".join(parts), query_params

    def format_drop_materialized_view_statement(
        self, expr: "DropMaterializedViewStatement"
    ) -> Tuple[str, tuple]:
        """Format a DROP MATERIALIZED VIEW statement.

        Args:
            expr: The DropMaterializedViewStatement to format.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is always empty.

        Raises:
            TypeError: ``DropMaterializedViewStatement.view`` is not a
            MaterializedView. A plain view would format as a well-formed DROP
            MATERIALIZED VIEW over that view's name.
            UnsupportedFeatureError: If the dialect does not support
                materialized views.
        """
        if not isinstance(expr.view, MaterializedView):
            raise TypeError(
                f"DropMaterializedViewStatement.view must be a MaterializedView, "
                f"got {type(expr.view).__name__}"
            )
        if not self.supports_materialized_view():
            raise UnsupportedFeatureError(self.name, "DROP MATERIALIZED VIEW")

        parts = ["DROP MATERIALIZED VIEW"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.view.to_sql()[0])
        if expr.cascade:
            parts.append("CASCADE")
        elif expr.restrict:
            if not self.supports_materialized_view_restrict():
                raise UnsupportedFeatureError(
                    self.name,
                    "DROP MATERIALIZED VIEW RESTRICT",
                    f"{self.name} does not support DROP MATERIALIZED VIEW RESTRICT.",
                )
            parts.append("RESTRICT")
        return " ".join(parts), ()

    def format_refresh_materialized_view_statement(
        self, expr: "RefreshMaterializedViewStatement"
    ) -> Tuple[str, tuple]:
        """Format a REFRESH MATERIALIZED VIEW statement.

        Args:
            expr: The RefreshMaterializedViewStatement to format.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is always empty.

        Raises:
            TypeError: ``RefreshMaterializedViewStatement.view`` is not a
            MaterializedView. A plain view would format as a well-formed REFRESH
            MATERIALIZED VIEW over that view's name.
            UnsupportedFeatureError: If the dialect does not support refreshing
                materialized views.
        """
        if not isinstance(expr.view, MaterializedView):
            raise TypeError(
                f"RefreshMaterializedViewStatement.view must be a MaterializedView, "
                f"got {type(expr.view).__name__}"
            )
        if not self.supports_refresh_materialized_view():
            raise UnsupportedFeatureError(self.name, "REFRESH MATERIALIZED VIEW")
        if (expr.with_data or expr.no_data) and not self.supports_with_data_clause():
            feature = "WITH DATA" if expr.with_data else "WITH NO DATA"
            raise UnsupportedFeatureError(
                self.name,
                feature,
                f"{self.name} does not support {feature} for materialized views.",
            )

        parts = ["REFRESH MATERIALIZED VIEW"]
        if expr.concurrent:
            parts.append("CONCURRENTLY")
        parts.append(expr.view.to_sql()[0])
        if expr.with_data:
            parts.append("WITH DATA")
        elif expr.no_data:
            parts.append("WITH NO DATA")
        return " ".join(parts), ()
