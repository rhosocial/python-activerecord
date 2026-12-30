# src/rhosocial/activerecord/backend/expression/statements/explain.py
"""EXPLAIN statement expressions."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, TYPE_CHECKING

from ..bases.bases import BaseExpression
from ...schema import StatementType

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


# region Explain Statement
class ExplainType(str, Enum):
    """EXPLAIN statement type, representing different analysis modes."""

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    BASIC = "BASIC"  # Basic plan
    ANALYZE = "ANALYZE"  # Execute and analyze
    QUERY_PLAN = "QUERY_PLAN"  # Query plan
    PLAN = "PLAN"  # Execution plan
    FORMAT = "FORMAT"  # Formatted output
    PROFILE = "PROFILE"  # Performance profile


class ExplainFormat(str, Enum):
    """EXPLAIN output formats."""

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    TEXT = "TEXT"  # Text format
    JSON = "JSON"  # JSON format
    XML = "XML"  # XML format
    YAML = "YAML"  # YAML format
    TREE = "TREE"  # Tree format
    TRADITIONAL = "TRADITIONAL"  # Traditional format


@dataclass
class ExplainOptions:
    """
    EXPLAIN options class to control the behavior of EXPLAIN statements.

    Note: Different databases support different sets of options, these options will be processed
    by the dialect implementation to generate suitable EXPLAIN statement for specific database.
    """

    # Options similar to PostgreSQL
    analyze: bool = False  # Execute query and show actual statistics
    verbose: bool = False  # Show additional plan information
    costs: bool = True  # Show plan cost estimates (enabled by default)
    buffers: bool = False  # Show buffer usage statistics
    timing: bool = False  # Show timing statistics for each node
    summary: bool = True  # Show summary information

    # Output format options
    format: Optional[ExplainFormat] = None  # Output format

    # Format-related options
    format_name: Optional[str] = None  # FORMAT=XXX format name
    analyze_format: Optional[bool] = None  # Format options for ANALYZE

    # General options
    type: Optional[ExplainType] = None  # Analysis type
    settings: bool = False  # Show settings impact (PostgreSQL)
    wal: bool = False  # Show WAL statistics

    @classmethod
    def resolve(cls, dialect, **kwargs) -> "ExplainOptions":
        """Create options, filling in the dialect's recommended format when none was named.

        The recommendation is only consulted when the caller did not choose a
        ``format``/``format_name``; a backend whose dialect has no suggestion
        (structural skip) keeps the historical "no FORMAT clause" behaviour.
        A refusal also keeps the bare ``EXPLAIN``: the caller may read its
        reason and alternatives, but this layer never raises on its behalf. A
        suggested format must pass the dialect's per-format switch, otherwise
        it is ignored rather than formatted and refused later.
        """
        if kwargs.get("format") is None and not kwargs.get("format_name"):
            # Imported here: the suggestion definitions reuse ExplainFormat
            # from this module, so a module-level import would be a cycle.
            from ...suggestion import (
                ExplainFormatRequest,
                ExplainPlanMode,
                SuggestionAnswerStatus,
                resolve_explain_format_suggestion,
            )

            analyze = bool(kwargs.get("analyze"))
            request = ExplainFormatRequest(
                analyze=analyze,
                plan_mode=ExplainPlanMode.ACTUAL if analyze else ExplainPlanMode.ESTIMATED,
            )
            answer = resolve_explain_format_suggestion(dialect, request).answer
            if (
                answer is not None
                and answer.status is SuggestionAnswerStatus.SATISFIED
                and answer.format is not None
                and cls._format_is_supported(dialect, answer.format)
            ):
                kwargs["format"] = answer.format
        return cls(**kwargs)

    @staticmethod
    def _format_is_supported(dialect, fmt: "ExplainFormat") -> bool:
        probe = {
            ExplainFormat.TEXT: "supports_explain_format_text",
            ExplainFormat.JSON: "supports_explain_format_json",
            ExplainFormat.XML: "supports_explain_format_xml",
            ExplainFormat.YAML: "supports_explain_format_yaml",
            ExplainFormat.TREE: "supports_explain_format_tree",
            ExplainFormat.TRADITIONAL: "supports_explain_format_traditional",
        }[fmt]
        return bool(getattr(dialect, probe, lambda: False)())


class ExplainStatement(BaseExpression):
    """
    Unified EXPLAIN expression class that supports differences across database dialects.

    Due to the large differences in EXPLAIN syntax across different databases, this class
    collects options and delegates SQL generation to the specific dialect implementation.

    Usage Examples:
        # Basic EXPLAIN
        basic_explain = ExplainStatement(
            dialect,
            statement=query_stmt
        )

        # EXPLAIN with options
        detailed_explain = ExplainStatement(
            dialect,
            statement=query_stmt,
            options=ExplainOptions(
                analyze=True,          # Execute and analyze the query
                verbose=True,          # Show additional information
                costs=True,            # Include cost estimates
                buffers=True,          # Include buffer statistics
                format=ExplainFormat.JSON  # Output in JSON format
            )
        )

        # EXPLAIN with specific format
        formatted_explain = ExplainStatement(
            dialect,
            statement=query_stmt,
            options=ExplainOptions(
                format=ExplainFormat.TEXT,  # Text output format
                costs=True,                 # Include cost estimates
                buffers=False,              # Exclude buffer statistics
                timing=True                 # Include timing information
            )
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        statement: "BaseExpression",  # Statement to be analyzed
        options: Optional[ExplainOptions] = None,
    ):  # EXPLAIN options
        super().__init__(dialect)
        self.statement = statement  # SQL statement to analyze (query, insert, update, delete, etc.)
        self.options = options  # EXPLAIN options, keeping None if passed as None

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_explain_statement"

    @property
    def statement_type(self) -> StatementType:
        """Return the statement type for this explain expression."""
        return StatementType.EXPLAIN


# endregion Explain Statement
