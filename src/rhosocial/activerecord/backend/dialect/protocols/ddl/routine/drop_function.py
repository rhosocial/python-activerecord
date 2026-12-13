# src/rhosocial/activerecord/backend/dialect/protocols/ddl/routine/drop_function.py
"""
DropRoutineSupport.

``DROP FUNCTION`` / ``DROP PROCEDURE``.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        DropFunctionStatement,
    )


@runtime_checkable
class DropRoutineSupport(Protocol):
    """``DROP FUNCTION`` / ``DROP PROCEDURE``.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    """

    def supports_drop_function(self) -> bool:
        """Whether the engine accepts the form ``drop_function``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_drop_function_if_exists(self) -> bool:
        """Whether the engine accepts the form ``drop_function_if_exists``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_drop_function_cascade(self) -> bool:
        """Whether the engine accepts the form ``drop_function_cascade``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_drop_function_restrict(self) -> bool:
        """Whether the engine accepts the form ``drop_function_restrict``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_drop_function_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: the dialect has functions to drop. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_function_if_exists_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: DROP FUNCTION IF EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_function_cascade_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: DROP FUNCTION CASCADE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_function_restrict_supported(self, expr: "DropFunctionStatement") -> bool:
        """One check: DROP FUNCTION RESTRICT is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_drop_function_statement(self, expr: "DropFunctionStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.DropFunctionStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
