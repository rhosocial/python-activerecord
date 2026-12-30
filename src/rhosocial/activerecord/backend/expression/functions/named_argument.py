# src/rhosocial/activerecord/backend/expression/functions/named_argument.py
"""A named (keyword) argument of a function call: ``name => value`` / ``name := value``.

Some languages accept an argument bound to a parameter name rather than by
position -- PostgreSQL calls it *named notation*
(``pgroonga_condition(query, weights => ARRAY[...], width => 200)``) and
Oracle's PL/SQL spells the same idea ``name => value``, while MySQL's
``CALL``-style procedures use ``name := value``. The name is therefore a
*parameter identifier*, not SQL text, and the value is an expression, not a
formatted fragment: this node holds both and lets the dialect write the
separator and the identifier quoting.

Two rules follow from that and are enforced here rather than in a formatter:

* the name must be a plain identifier. A name carrying ``'"'``, a space, a
  dotted path or ``--`` would be text smuggled into an identifier slot, so it
  is refused at construction;
* the value must be a typed expression. A bare Python value is not turned into
  a bind parameter here -- the caller says what it meant with
  :class:`~...expression.value_types.parameter.Parameter` or with a typed
  node, and the wrong choice is a construction error instead of a format that
  silently guesses.

Whether the dialect has named arguments at all, and which separator it writes,
is the dialect's answer (:meth:`~...dialect.mixins.function_call.NamedArgumentSupport.named_argument_operator`);
a dialect that answers ``None`` refuses the node instead of spelling a form
its server does not accept.
"""

from typing import TYPE_CHECKING

from ..bases.bases import BaseExpression

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class NamedArgument(BaseExpression):
    """One ``name <separator> value`` argument of a function call.

    Example:
        >>> NamedArgument(dialect, "width", Parameter(dialect, 200)).to_sql()
        ('width => ?', (200,))
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_named_argument"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        name: str,
        value: BaseExpression,
    ) -> None:
        super().__init__(dialect)
        if not isinstance(name, str):
            raise TypeError(
                f"NamedArgument name must be a str identifier, got {type(name).__name__}"
            )
        if not name.isidentifier():
            raise ValueError(
                "NamedArgument name must be a plain identifier "
                f"(no quotes, spaces, dots or comments), got {name!r}"
            )
        if not isinstance(value, BaseExpression):
            raise TypeError(
                "NamedArgument value must be a BaseExpression, "
                f"got {type(value).__name__}"
            )
        self.name = name
        self.value = value


__all__ = ["NamedArgument"]
