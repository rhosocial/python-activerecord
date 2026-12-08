# src/rhosocial/activerecord/backend/dialect/protocols/ddl/sequence/drop_sequence.py
"""
DropSequenceSupport.

``DROP SEQUENCE``.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        DropSequenceStatement,
    )


@runtime_checkable
class DropSequenceSupport(Protocol):
    """``DROP SEQUENCE``.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    All three sequence protocols share the stable group id ``sequence``.
    """

    __capability_group__ = "sequence"

    def supports_drop_sequence(self) -> bool:
        """Whether the engine accepts the form ``drop_sequence``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_if_exists(self) -> bool:
        """Whether the engine accepts the form ``sequence_if_exists``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def drops_owned_sequence_with_table(self) -> bool:
        """Whether DROP TABLE also drops sequences owned by its columns.

        Defaults to ``False``: most engines keep a sequence alive after the
        table it served, so a caller that wants it gone drops it explicitly.
        A caller must never infer the answer from the model.
        """
        ...  # pragma: no cover

    def validate_drop_sequence_supported(self, expr: "DropSequenceStatement") -> bool:
        """One check: the dialect has a sequence object to drop. Returns True or raises."""
        ...  # pragma: no cover

    def validate_drop_sequence_if_exists_supported(self, expr: "DropSequenceStatement") -> bool:
        """One check: DROP SEQUENCE IF EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_drop_sequence_statement(self, expr: "DropSequenceStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.DropSequenceStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
