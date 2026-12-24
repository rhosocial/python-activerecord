# src/rhosocial/activerecord/backend/expression/statements/ddl_index.py
"""Index DDL statement expressions."""

from typing import List, Optional, Union, TYPE_CHECKING

from ..bases.bases import BaseExpression, SQLPredicate
from .executable import DDLStatement
from rhosocial.activerecord.backend.expression.objects.index import Index
from rhosocial.activerecord.backend.expression.objects.relation import Table

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class CreateIndexStatement(DDLStatement):
    """
    Represents a CREATE INDEX statement for standalone index creation.

    Note: This is for creating indexes on existing tables. For inline
    index definitions during table creation, use CreateTableStatement
    with the indexes parameter.

    An index is a DDL position: the class declares the literals are marked inline
    and its partial-index ``WHERE`` condition renders inline-only (no bind
    parameters).

    Examples:
        # Basic index
        create_idx = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_email"),
            table=Table(dialect, "users"),
            columns=["email"]
        )

        # Unique index
        create_idx = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_username"),
            table=Table(dialect, "users"),
            columns=["username"],
            unique=True
        )

        # Composite index
        create_idx = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_orders_user_date"),
            table=Table(dialect, "orders"),
            columns=["user_id", "created_at"]
        )

        # Partial index (PostgreSQL)
        create_idx = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_active_users"),
            table=Table(dialect, "users"),
            columns=["email"],
            where=Column(dialect, "status") == Parameter(dialect, "active")
        )

        # Index with specific type
        create_idx = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_name_hash"),
            table=Table(dialect, "users"),
            columns=["name"],
            index_type="HASH"
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: "Index",
        table: "Table",
        columns: List[Union[str, "BaseExpression"]],
        unique: bool = False,
        if_not_exists: bool = False,
        index_type: Optional[str] = None,
        where: Optional["SQLPredicate"] = None,
        include: Optional[List[str]] = None,
        tablespace: Optional[str] = None,
        concurrent: bool = False,
    ):
        super().__init__(dialect)
        self.index = index
        self.table = table
        self.columns = columns
        self.unique = unique
        self.if_not_exists = if_not_exists
        self.index_type = index_type
        self.where = where
        self.include = include
        self.tablespace = tablespace
        self.concurrent = concurrent


    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_create_index_statement"


class DropIndexStatement(DDLStatement):
    """
    Represents a DROP INDEX statement.

    Examples:
        # Basic drop
        drop_idx = DropIndexStatement(
            dialect,
            index=Index(dialect, "idx_users_email")
        )

        # Drop with IF EXISTS
        drop_idx = DropIndexStatement(
            dialect,
            index=Index(dialect, "idx_old_index"),
            if_exists=True
        )

        # Drop with table context (some databases require this)
        drop_idx = DropIndexStatement(
            dialect,
            index=Index(dialect, "idx_orders_status"),
            table=Table(dialect, "orders")
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: "Index",
        table: Optional["Table"] = None,
        if_exists: bool = False,
        concurrent: bool = False,
    ):
        super().__init__(dialect)
        self.index = index
        self.table = table
        self.if_exists = if_exists
        self.concurrent = concurrent

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_drop_index_statement"


class CreateFulltextIndexStatement(DDLStatement):
    """
    Represents a CREATE FULLTEXT INDEX statement.

    FULLTEXT indexes are specialized indexes for full-text search capabilities.
    Support varies by database:
    - MySQL: Full support with MATCH ... AGAINST syntax
    - PostgreSQL: Uses GIN/GIST indexes with to_tsvector
    - SQLite: Requires FTS5 extension
    - SQL Server: Uses CONTAINS and FREETEXT predicates

    Examples:
        # Basic FULLTEXT index
        create_ft = CreateFulltextIndexStatement(
            dialect,
            index=Index(dialect, "idx_articles_content"),
            table=Table(dialect, "articles"),
            columns=["title", "content"]
        )

        # FULLTEXT index with parser (MySQL)
        create_ft = CreateFulltextIndexStatement(
            dialect,
            index=Index(dialect, "idx_documents_body"),
            table=Table(dialect, "documents"),
            columns=["body"],
            parser="ngram"
        )

        # FULLTEXT index with IF NOT EXISTS
        create_ft = CreateFulltextIndexStatement(
            dialect,
            index=Index(dialect, "idx_posts_content"),
            table=Table(dialect, "posts"),
            columns=["content"],
            if_not_exists=True
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: "Index",
        table: "Table",
        columns: List[str],
        parser: Optional[str] = None,
        if_not_exists: bool = False,
    ):
        super().__init__(dialect)
        self.index = index
        self.table = table
        self.columns = columns
        self.parser = parser
        self.if_not_exists = if_not_exists

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_create_fulltext_index_statement"


class DropFulltextIndexStatement(DDLStatement):
    """
    Represents a DROP FULLTEXT INDEX statement.

    Examples:
        # Basic drop
        drop_ft = DropFulltextIndexStatement(
            dialect,
            index=Index(dialect, "idx_articles_content"),
            table=Table(dialect, "articles")
        )

        # Drop with IF EXISTS
        drop_ft = DropFulltextIndexStatement(
            dialect,
            index=Index(dialect, "idx_old_fulltext"),
            table=Table(dialect, "old_table"),
            if_exists=True
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: "Index",
        table: "Table",
        if_exists: bool = False,
    ):
        super().__init__(dialect)
        self.index = index
        self.table = table
        self.if_exists = if_exists

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this expression."""
        return "format_drop_fulltext_index_statement"
