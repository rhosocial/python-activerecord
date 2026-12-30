# src/rhosocial/activerecord/backend/dialect/mixins/uuid.py
"""Generic dialect mixin for UUID value expressions.

Backends spell UUID generation, constants and casting differently, so this
mixin implements the three ``format_uuid_*`` methods in terms of a
``UUID_FUNCTION`` table that each dialect fills in. A dialect with no native
way to perform an operation leaves its entry out and reports the capability
as unsupported, which turns a format into an
:class:`~...dialect.exceptions.UnsupportedFeatureError` carrying a usable
suggestion rather than another backend's SQL.
"""

from typing import Any, Dict, Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.uuid import (
        UUIDCastFunction,
        UUIDConstantExpression,
        UUIDGenerationExpression,
    )


class UUIDMixin:
    """UUID value support: generation, constants and casting.

    A dialect opts in per operation. The default is honest absence: nothing is
    claimed, and formatting raises with a suggestion pointing at the field
    mixin, which generates UUIDs in Python and needs no database function.
    """
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    #: SQL text for each operation. ``generation`` and ``cast`` map to a
    #: format string (``{inner}`` is the operand for a cast); ``constant``
    #: maps to a per-constant mapping, e.g.
    #: ``{"constant": {"nil": "...", "max": "..."}}``. An operation absent
    #: from this mapping is unsupported. Subclasses override the attribute
    #: rather than the methods.
    UUID_SQL: Dict[str, Any] = {}

    #: How to phrase the failure for each operation.
    UUID_SUGGESTIONS: Dict[str, str] = {
        "generation": (
            "Generate the value in Python instead — `field/uuid.py` "
            "(`UUIDMixin`) already does this with `uuid.uuid4()` and needs no "
            "database function."
        ),
        "constant": (
            "Compare against a literal instead — the nil UUID is "
            "'00000000-0000-0000-0000-000000000000' and the max UUID is "
            "'ffffffff-ffff-ffff-ffff-ffffffffffff'."
        ),
        "cast": (
            "Cast in Python instead — `uuid.UUID(value)` validates the "
            "text and raises ValueError on malformed input."
        ),
    }

    # ------------------------------------------------------------------
    # Capability probes
    # ------------------------------------------------------------------

    def supports_uuid_generation(self) -> bool:
        """Whether the database can produce a UUID on its own."""
        return "generation" in self.UUID_SQL

    def supports_uuid_constant(self) -> bool:
        """Whether the nil / max UUID constants are available as SQL."""
        return "constant" in self.UUID_SQL

    def supports_uuid_cast(self) -> bool:
        """Whether text can be converted to a UUID in SQL."""
        return "cast" in self.UUID_SQL

    def _require_uuid(self, operation: str, feature: str) -> Any:
        """Return the SQL declaration for *operation*, or raise.

        The declaration is a format string for ``generation`` and ``cast``, and
        a per-constant mapping for ``constant``.
        """
        sql = self.UUID_SQL.get(operation)
        if sql is None:
            raise UnsupportedFeatureError(
                self.name,
                feature,
                self.UUID_SUGGESTIONS.get(operation, ""),
            )
        return sql

    # ------------------------------------------------------------------
    # Formatters
    # ------------------------------------------------------------------

    def format_uuid_generation_expression(
        self, expr: "UUIDGenerationExpression"
    ) -> Tuple[str, Tuple]:
        """Format a fresh-UUID expression.

        Args:
            expr: The UUIDGenerationExpression node.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        sql = self._require_uuid("generation", "UUID generation")
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_uuid_constant_expression(self, expr: "UUIDConstantExpression") -> Tuple[str, Tuple]:
        """Format the nil or max UUID constant.

        The constant kind is validated here, not in the constructor: an
        unknown word is a caller error (``TypeError``), while a constant the
        dialect does not spell is a capability gap
        (:class:`UnsupportedFeatureError`). The two are never conflated.

        Args:
            expr: The UUIDConstantExpression node.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from ...expression.functions.uuid import UuidConstantKind

        # Caller error first: a typo is a bug in the calling code, and
        # reporting "this dialect cannot format constants" instead would hide
        # it behind an environment limit the caller cannot change. Formatting
        # is still the phase that judges -- the constructor collected the
        # value untouched.
        try:
            which = UuidConstantKind(str(expr.which).lower())
        except ValueError:
            raise TypeError(
                f"UUIDConstantExpression.which must be one of "
                f"{', '.join(k.value for k in UuidConstantKind)}, "
                f"got {expr.which!r}"
            ) from None

        constants = self._require_uuid("constant", "UUID constants")
        sql = constants.get(which) if isinstance(constants, dict) else None
        if sql is None:
            raise UnsupportedFeatureError(
                self.name,
                f"UUID {which} constant",
                self.UUID_SUGGESTIONS.get("constant", ""),
            )
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, ()

    def format_uuid_cast(self, expr: "UUIDCastFunction") -> Tuple[str, Tuple]:
        """Format a text-to-UUID conversion.

        Args:
            expr: The UUIDCastFunction node.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        template = self._require_uuid("cast", "UUID cast")
        inner_sql, inner_params = expr.expression.to_sql()
        sql = template.format(inner=inner_sql)
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, inner_params


__all__ = ["UUIDMixin"]
