# src/rhosocial/activerecord/backend/impl/sqlite/mixins/explain.py
"""SQLite's answers to the EXPLAIN questions.

EXPLAIN is one capability domain, so its switches and its formatter belong
together and in one module. They were declared on the dialect class itself,
which put them in the composition skeleton's group: every answer resolved, and
resolved to a group that is not the explain domain. The one member SQLite did
not copy -- ``supports_explain_plan`` -- had nowhere to land and disappeared
from the resolved surface entirely.

The module name is the domain, so the group this mixin answers into is
``sqlite:explain`` beside the generic ``generic:explain``.
"""

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.statements import ExplainStatement


class SQLiteExplainMixin:

    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def supports_explain_analyze(self) -> bool:
        """Whether EXPLAIN ANALYZE is supported.

        SQLite has no such statement. Its two explain forms are ``EXPLAIN``
        (the VDBE bytecode) and ``EXPLAIN QUERY PLAN`` (the strategy text);
        neither executes the statement, and no option asks SQLite to. A probe
        that answered ``True`` let a caller believe an executed, measured plan
        was available, and the formatter then dropped the request without a
        word.
        """
        return False

    def supports_explain_verbose(self) -> bool:
        """SQLite does not accept the VERBOSE option."""
        return False

    def supports_explain_costs(self) -> bool:
        """SQLite does not accept the COSTS option."""
        return False

    def supports_explain_buffers(self) -> bool:
        """SQLite does not accept the BUFFERS option."""
        return False

    def supports_explain_timing(self) -> bool:
        """SQLite does not accept the TIMING option."""
        return False

    def supports_explain_settings(self) -> bool:
        """SQLite does not accept the SETTINGS option."""
        return False

    def supports_explain_wal(self) -> bool:
        """SQLite does not accept the WAL option."""
        return False

    def supports_explain_format_text(self) -> bool:
        """SQLite formats the default text form."""
        return True

    def supports_explain_format_json(self) -> bool:
        """SQLite has no JSON EXPLAIN format."""
        return False

    def supports_explain_format_xml(self) -> bool:
        """SQLite has no XML EXPLAIN format."""
        return False

    def supports_explain_format_yaml(self) -> bool:
        """SQLite has no YAML EXPLAIN format."""
        return False

    def supports_explain_format_tree(self) -> bool:
        """SQLite has no TREE EXPLAIN format."""
        return False

    def supports_explain_format_traditional(self) -> bool:
        """SQLite has no TRADITIONAL EXPLAIN format."""
        return False

    def format_explain_statement(self, expr: "ExplainStatement") -> "Tuple[str, tuple]":
        """Format EXPLAIN / EXPLAIN QUERY PLAN for SQLite.

        SQLite supports two forms:
        - ``EXPLAIN <stmt>``         — shows the bytecode program
        - ``EXPLAIN QUERY PLAN <stmt>`` — shows the query strategy

        ExplainType.QUERY_PLAN maps to the second form; all other types
        (and the default None) use the first form.  An ANALYZE request is
        refused rather than dropped: SQLite has no statement that executes
        and measures the plan, so silently formatting a plain plan would answer
        a different question than the caller asked.
        """
        from rhosocial.activerecord.backend.expression.statements import ExplainType

        options = expr.options
        if options is not None and (options.type == ExplainType.ANALYZE or options.analyze):
            raise UnsupportedFeatureError(
                self.name,
                "EXPLAIN ANALYZE",
                "SQLite has only EXPLAIN and EXPLAIN QUERY PLAN; request a plain "
                "plan, or ExplainType.QUERY_PLAN for the strategy text",
            )

        statement_sql, statement_params = expr.statement.to_sql()
        if options is not None and options.type == ExplainType.QUERY_PLAN:
            return f"EXPLAIN QUERY PLAN {statement_sql}", statement_params
        return f"EXPLAIN {statement_sql}", statement_params
