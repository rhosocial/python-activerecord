# src/rhosocial/activerecord/backend/dialect/protocols/ddl/sequence/create_sequence.py
"""
CreateSequenceSupport.

``CREATE SEQUENCE``.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        CreateSequenceStatement,
    )


@runtime_checkable
class CreateSequenceSupport(Protocol):
    """``CREATE SEQUENCE``.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.
    All three sequence protocols share the stable group id ``sequence``.
    """

    __capability_group__ = "sequence"

    def supports_sequence(self) -> bool:
        """Whether the engine accepts the form ``sequence``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_sequence(self) -> bool:
        """Whether the engine accepts the form ``create_sequence``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_if_not_exists(self) -> bool:
        """Whether the engine accepts the form ``sequence_if_not_exists``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_start(self) -> bool:
        """Whether the engine accepts the form ``sequence_start``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_increment(self) -> bool:
        """Whether the engine accepts the form ``sequence_increment``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_minvalue(self) -> bool:
        """Whether the engine accepts the form ``sequence_minvalue``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_maxvalue(self) -> bool:
        """Whether the engine accepts the form ``sequence_maxvalue``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_cycle(self) -> bool:
        """Whether the engine accepts the form ``sequence_cycle``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_cache(self) -> bool:
        """Whether the engine accepts the form ``sequence_cache``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_order(self) -> bool:
        """Whether the engine accepts the form ``sequence_order``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_sequence_owned_by(self) -> bool:
        """Whether the engine accepts the form ``sequence_owned_by``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def validate_create_sequence_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the dialect has a sequence object to create. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_if_not_exists_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: CREATE SEQUENCE IF NOT EXISTS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_start_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the START WITH sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_increment_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the INCREMENT BY sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_minvalue_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the MINVALUE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_maxvalue_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the MAXVALUE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_cycle_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the CYCLE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_cache_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the CACHE sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_no_cache_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: NO CACHE is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_order_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the ORDER sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_sequence_owned_by_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the OWNED BY sequence option is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_sequence_statement(self, expr: "CreateSequenceStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.CreateSequenceStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
