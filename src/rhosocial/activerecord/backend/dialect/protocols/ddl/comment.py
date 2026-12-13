# src/rhosocial/activerecord/backend/dialect/protocols/ddl/comment.py
"""CommentSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.dialect.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import CommentOnStatement


@runtime_checkable
class CommentSupport(Protocol):
    """Protocol for the standalone ``COMMENT ON`` statement.

    ``COMMENT ON`` annotates an existing schema object and is deliberately
    distinct from the inline CREATE TABLE comment *clauses* (the inline
    *table*-comment clause is declared by :class:`CreateTableSupport`, the inline
    *column*-comment clause by ``DDLColumnMixin``). A dialect advertises this
    protocol when it renders the standalone statement
    (PostgreSQL/Oracle/Firebird/Snowflake); dialects whose only comment
    mechanism is the inline clause do not.
    """
    
    #: The group is addressed by the name the probe spells.
    __capability_group__ = "ddl_comment"
    #: Aggregates finer domains; it answers no single capability question.
    __capability_kind__ = "container"


    def supports_comment_on(self) -> bool:
        """Whether standalone ``COMMENT ON`` statements are supported."""
        ...  # pragma: no cover

    def validate_comment_on(self, expr: "CommentOnStatement") -> bool:
        """One check: standalone ``COMMENT ON`` is supported."""
        ...  # pragma: no cover

    def format_comment_on_statement(self, expr: "CommentOnStatement") -> Tuple[str, tuple]:
        """Render a standalone ``COMMENT ON <object> IS '<text>'`` statement."""
        ...  # pragma: no cover


# ============================================================
# Introspection Support Protocol
# ============================================================


if TYPE_CHECKING:  # pragma: no cover
    pass
