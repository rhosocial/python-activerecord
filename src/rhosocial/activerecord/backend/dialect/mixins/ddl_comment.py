# src/rhosocial/activerecord/backend/dialect/mixins/ddl_comment.py
"""Standalone ``COMMENT ON`` dialect capability and generic formatter.

``COMMENT ON`` is a standalone statement that annotates an existing schema
object — it is *not* an inline CREATE TABLE clause.  Backends whose only
comment mechanism is the standalone statement (PostgreSQL / Oracle /
Firebird / Snowflake) advertise :meth:`CommentMixin.supports_comment_on`
and inherit the generic formatting here, overriding only when their grammar
differs (version gates, parameter binding, extra object kinds).
"""

from typing import Tuple, TYPE_CHECKING

from ...expression.objects import SchemaObject

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements.ddl_comment import CommentOnStatement


class CommentMixin:
    """Standalone ``COMMENT ON`` capability check and generic formatter."""

    __capability_kind__ = "container"

    def supports_comment_on(self) -> bool:
        """Whether standalone ``COMMENT ON`` statements are supported.

        Defaults to ``False``; PostgreSQL, Oracle, Firebird, and Snowflake
        override to True.
        """
        return False

    def validate_comment_on(self, expr: "CommentOnStatement") -> bool:
        """One check: standalone ``COMMENT ON`` is supported. Returns True or raises."""
        from ..exceptions import UnsupportedFeatureError

        if not self.supports_comment_on():
            raise UnsupportedFeatureError(self.name, "COMMENT ON")
        return True

    def format_comment_on_statement(
        self, expr: "CommentOnStatement"
    ) -> Tuple[str, tuple]:
        """Format a standalone ``COMMENT ON <object> IS '<text>'`` statement.

        Formats the portable de-facto vendor form::

            COMMENT ON <OBJECT TYPE> [<schema>.]<object> IS '<text>'

        The object formats itself, so a qualified name comes out of the
        namespace machinery rather than being assembled here; a ``column`` is
        appended after it when the target is a column of that object.
        ``comment=None`` formats ``IS NULL`` (clears the comment).  The text is
        inlined (DDL carries no bind parameters).

        Args:
            expr: The comment expression carrying ``object_type``, the
                ``object`` being commented on, ``comment`` and an optional
                ``column``.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``CommentOnStatement.object`` is not a SchemaObject. Any
            other value would be named by its own protocol inside COMMENT ON.
            UnsupportedFeatureError: If :meth:`supports_comment_on` is False.
        """
        if not isinstance(expr.object, SchemaObject):
            raise TypeError(
                f"CommentOnStatement.object must be a SchemaObject, "
                f"got {type(expr.object).__name__}"
            )

        self.validate_comment_on(expr)

        from enum import Enum

        # ``object_type`` accepts the enum or its raw spelling.
        object_type = (
            expr.object_type.value if isinstance(expr.object_type, Enum) else expr.object_type
        )
        object_sql, object_params = expr.object.to_sql()
        if expr.column:
            object_sql = f"{object_sql}.{self.format_identifier(expr.column)}"

        head = f"COMMENT ON {object_type} {object_sql} IS"
        if expr.comment is None:
            return f"{head} NULL", object_params
        escaped = self.escape_sql_string(expr.comment)
        return f"{head} '{escaped}'", object_params


__all__ = ["CommentMixin"]
