# src/rhosocial/activerecord/backend/dialect/mixins/named_argument.py
"""Named (keyword) function arguments: capability, separator and formatter.

The node is :class:`~...expression.functions.named_argument.NamedArgument`; what
this module owns is the dialect's side of it:

* **whether** the server takes named arguments at all
  (:meth:`NamedArgumentMixin.named_argument_operator`), and
* **which separator** stands between the name and the value -- PostgreSQL and
  Oracle write ``=>``, MySQL/MariaDB procedures write ``:=``.

A dialect that answers ``None`` refuses the node by name instead of spelling a
form its server does not accept, so the feature is never assumed.

The group is gated: one switch answers for the whole feature and every
formatter in the group goes through the gate validator, which is why the switch
and the formatter live together rather than beside the ``NAME(args)`` formatter.
"""

from typing import TYPE_CHECKING, Optional, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.functions.named_argument import NamedArgument


class NamedArgumentMixin:
    """Named-argument capability and formatter."""

    #: One switch answers for the whole feature.
    __capability_group__ = "named_arguments"
    __capability_gate__ = True

    def supports_named_arguments(self) -> bool:
        """Whether this dialect takes named (keyword) function arguments."""
        return self.named_argument_operator() is not None

    def named_argument_operator(self) -> Optional[str]:
        """The token this dialect writes between a named parameter and its value.

        Returns:
            ``"=>"`` or ``":="`` for a dialect that accepts named arguments,
            ``None`` for one that does not. The default is ``None``: a server is
            never assumed to accept the form, and a dialect opts in by answering.
        """
        return None

    def validate_named_arguments_gate(self, expr: "NamedArgument") -> bool:
        """One check: this dialect takes named arguments. Returns True or raises."""
        from ..exceptions import UnsupportedFeatureError

        if not self.supports_named_arguments():
            raise UnsupportedFeatureError(
                self.name,  # type: ignore[attr-defined]
                "named function arguments",
                "Pass the argument positionally, or use a dialect that accepts "
                "named notation.",
            )
        return True

    def format_named_argument(self, expr: "NamedArgument") -> Tuple[str, tuple]:
        """Format ``name <separator> value`` in this dialect's spelling.

        The name is a parameter name the server declares, so it is written as
        the identifier it is (never quoted into another spelling); the value is
        already a typed expression, so it formats through its own formatter and
        keeps its own bind parameters.

        Args:
            expr: The named-argument node exposing ``name`` and ``value``.

        Returns:
            A ``(sql, params)`` tuple.

        Raises:
            UnsupportedFeatureError: The dialect takes no named arguments.
        """
        self.validate_named_arguments_gate(expr)
        operator = self.named_argument_operator()
        # The name is a parameter name the server declares, not a caller's
        # identifier: the node guarantees it is an identifier, so it is
        # written as-is instead of being quoted into a different spelling.
        name = self.format_identifier(expr.name, False)  # type: ignore[attr-defined]
        value_sql, value_params = expr.value.to_sql()
        return f"{name} {operator} {value_sql}", value_params


__all__ = ["NamedArgumentMixin"]
