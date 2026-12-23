# src/rhosocial/activerecord/backend/dialect/protocols/ddl/sequence/alter_sequence.py
"""
AlterSequenceSupport.

``ALTER SEQUENCE`` -- change a sequence that already exists.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        AlterSequenceStatement,
    )


@runtime_checkable
class AlterSequenceSupport(Protocol):
    """``ALTER SEQUENCE`` -- change a sequence that already exists.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    All three sequence protocols share the stable group id ``sequence``.
    """

    __capability_group__ = "sequence"

    def supports_alter_sequence(self) -> bool:
        """Whether the engine accepts the form ``alter_sequence``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_alter_sequence_start(self) -> bool:
        """Whether the engine accepts ``ALTER SEQUENCE ... START``.

        This is a different clause from the ``CREATE SEQUENCE ... START WITH``
        one ``supports_sequence_start`` describes, so the two are not
        interchangeable. Defaults to ``False``; a dialect that accepts the
        ALTER-side clause returns ``True``.
        """
        ...  # pragma: no cover

    def validate_alter_sequence_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the dialect has a sequence object to alter. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_start_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: ALTER SEQUENCE START is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_increment_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the INCREMENT BY sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_minvalue_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the MINVALUE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_maxvalue_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the MAXVALUE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_cycle_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the CYCLE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_cache_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the CACHE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_no_cache_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: NO CACHE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_order_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the ORDER sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_alter_sequence_owned_by_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the OWNED BY sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_alter_sequence_statement(self, expr: "AlterSequenceStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.AlterSequenceStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
