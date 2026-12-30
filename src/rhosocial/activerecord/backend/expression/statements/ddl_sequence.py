# src/rhosocial/activerecord/backend/expression/statements/ddl_sequence.py
"""Sequence DDL statement expressions."""

from dataclasses import dataclass
from typing import Optional, TYPE_CHECKING, Union

from .executable import DDLStatement
from rhosocial.activerecord.backend.expression.objects.relation import Table
from rhosocial.activerecord.backend.expression.objects.sequence import Sequence

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


@dataclass(frozen=True)
class SequenceOwner:
    """The table and column a sequence is ``OWNED BY``.

    ``OWNED BY`` names a table *column*, not one dotted string. The two parts
    are kept apart so the table half is a catalogue object and the column half
    is an identifier; spelling them belongs to the dialect.
    """

    table: Table
    column: str

    def __post_init__(self) -> None:
        if not isinstance(self.table, Table):
            raise TypeError(
                "SequenceOwner.table must be a Table, "
                f"got {type(self.table).__name__}"
            )
        if not isinstance(self.column, str) or not self.column.strip():
            raise ValueError("SequenceOwner.column must be a non-empty string")

    @classmethod
    def from_qualified_name(cls, dialect: "SQLDialectBase", qualified: str) -> "SequenceOwner":
        """Split ``table.column`` or ``schema.table.column`` from the right.

        The owner syntax names the column last, so the rightmost part is the
        column and the remainder is the relation. One optional schema prefix is
        understood; a catalog-qualified owner has no spelling in the engines
        that have ``OWNED BY``.
        """
        if not isinstance(qualified, str) or "." not in qualified:
            raise ValueError(
                "A sequence owner must be 'table.column' or "
                f"'schema.table.column', got {qualified!r}"
            )
        relation, column = qualified.rsplit(".", 1)
        if not relation or not column:
            raise ValueError(f"Malformed sequence owner: {qualified!r}")
        if "." in relation:
            schema_name, name = relation.split(".", 1)
            if not schema_name or not name or "." in name:
                raise ValueError(f"Malformed sequence owner: {qualified!r}")
            table = Table(dialect, name, schema_name=schema_name)
        else:
            table = Table(dialect, relation)
        return cls(table, column)

    @classmethod
    def normalize(cls, dialect: "SQLDialectBase", value: object) -> Optional["SequenceOwner"]:
        """Accept the typed owner, or the historical dotted string.

        A dotted string is a *source* spelling (introspection, a declaration),
        never the stored form: it is converted here so the statement keeps one
        representation.
        """
        if value is None or isinstance(value, cls):
            return value
        if isinstance(value, str):
            return cls.from_qualified_name(dialect, value)
        raise TypeError(
            "owned_by must be a SequenceOwner or a dotted string, "
            f"got {type(value).__name__}"
        )


class CreateSequenceStatement(DDLStatement):
    """
    Represents a CREATE SEQUENCE statement.

    Sequences are used for generating unique numbers, typically for
    auto-increment columns. Not all databases support standalone sequences.

    Each spellable alternative has its own parameter, and "unspecified" is the
    state where none of a pair's parameters is set:

    * ``cycle`` / ``no_cycle`` -- CYCLE and NO CYCLE are two spellings;
    * ``cache`` / ``no_cache`` -- CACHE n and NO CACHE are two spellings;
    * ``order`` / ``no_order`` -- ORDER and NO ORDER are two spellings.

    Setting both parameters of a pair is invalid (API misuse, not a capability
    question), and ``cache`` must be a positive count: ``0`` is not a spelling
    of NO CACHE -- use ``no_cache=True``. The constructor only collects those
    values; :meth:`validate` (or any of the ``validate_*`` methods) reports the
    refusal, and a backend formatter decides whether to call it.

    Examples:
        # Basic sequence
        create_seq = CreateSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "user_id_seq")
        )

        # Sequence with options
        create_seq = CreateSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "order_id_seq"),
            start=1000,
            increment=1,
            minvalue=1000,
            maxvalue=999999,
            no_cycle=True
        )

        # Sequence with cache
        create_seq = CreateSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "high_throughput_seq"),
            start=1,
            cache=100
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        sequence: "Sequence",
        if_not_exists: bool = False,
        start: Optional[int] = None,
        increment: Optional[int] = None,
        minvalue: Optional[int] = None,
        maxvalue: Optional[int] = None,
        cycle: bool = False,
        no_cycle: bool = False,
        cache: Optional[int] = None,
        no_cache: bool = False,
        order: bool = False,
        no_order: bool = False,
        owned_by: Optional[Union[SequenceOwner, str]] = None,
    ):
        super().__init__(dialect)
        self.sequence = sequence
        self.if_not_exists = if_not_exists
        self.start = start
        self.increment = increment
        self.minvalue = minvalue
        self.maxvalue = maxvalue
        self.cycle = cycle
        self.no_cycle = no_cycle
        self.cache = cache
        self.no_cache = no_cache
        self.order = order
        self.no_order = no_order
        self.owned_by = SequenceOwner.normalize(dialect, owned_by)

    def validate_cycle_options(self) -> None:
        """Refuse CYCLE and NO CYCLE being requested together."""
        self.require_exclusive_options(self.cycle, self.no_cycle, "cycle", "no_cycle")

    def validate_cache_options(self) -> None:
        """Refuse CACHE n and NO CACHE being requested together."""
        self.require_exclusive_options(self.cache is not None, self.no_cache, "cache", "no_cache")

    def validate_order_options(self) -> None:
        """Refuse ORDER and NO ORDER being requested together."""
        self.require_exclusive_options(self.order, self.no_order, "order", "no_order")

    def validate_cache_value(self) -> None:
        """Refuse a non-positive CACHE count; NO CACHE has its own spelling."""
        if self.cache is not None and self.cache <= 0:
            raise ValueError(
                "cache must be a positive integer; use no_cache=True to spell NO CACHE"
            )

    def validate(self, strict: bool = True) -> None:
        """Public, opt-in validation; ``_format()`` never calls it.

        A backend formatter may call this (or just the ``validate_*`` method it
        cares about) before spelling the clause. The order matches the original
        constructor checks so a malformed combination reports the same error.
        """
        if not strict:
            return
        self.validate_cycle_options()
        self.validate_cache_options()
        self.validate_order_options()
        self.validate_cache_value()

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_create_sequence_statement"


class DropSequenceStatement(DDLStatement):
    """
    Represents a DROP SEQUENCE statement.

    Examples:
        # Basic drop
        drop_seq = DropSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "old_seq")
        )

        # Safe drop
        drop_seq = DropSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "deprecated_seq"),
            if_exists=True
        )
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        sequence: "Sequence",
        if_exists: bool = False,
    ):
        super().__init__(dialect)
        self.sequence = sequence
        self.if_exists = if_exists

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_drop_sequence_statement"


class AlterSequenceStatement(DDLStatement):
    """
    Represents an ALTER SEQUENCE statement.

    Examples:
        # Restart sequence
        alter_seq = AlterSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "user_id_seq"),
            restart=1000
        )

        # Change increment
        alter_seq = AlterSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "order_num_seq"),
            increment=2
        )

        # Set options
        alter_seq = AlterSequenceStatement(
            dialect,
            sequence=Sequence(dialect, "my_seq"),
            minvalue=1,
            maxvalue=1000000,
            cycle=True
        )

    Like :class:`CreateSequenceStatement`, each alternative of a two-spelling
    clause has its own parameter: ``cycle`` / ``no_cycle``, ``cache`` /
    ``no_cache``, ``order`` / ``no_order``. Setting both of a pair is invalid;
    ``cache`` must be a positive count (``no_cache=True`` spells NO CACHE).
    The constructor collects them; :meth:`validate` reports the refusal.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        sequence: "Sequence",
        restart: Optional[int] = None,
        start: Optional[int] = None,
        increment: Optional[int] = None,
        minvalue: Optional[int] = None,
        maxvalue: Optional[int] = None,
        cycle: bool = False,
        no_cycle: bool = False,
        cache: Optional[int] = None,
        no_cache: bool = False,
        order: bool = False,
        no_order: bool = False,
        owned_by: Optional[Union[SequenceOwner, str]] = None,
        owned_by_none: bool = False,
    ):
        super().__init__(dialect)
        self.sequence = sequence
        self.restart = restart
        self.start = start
        self.increment = increment
        self.minvalue = minvalue
        self.maxvalue = maxvalue
        self.cycle = cycle
        self.no_cycle = no_cycle
        self.cache = cache
        self.no_cache = no_cache
        self.order = order
        self.no_order = no_order
        if owned_by == "":
            # The historical spelling of OWNED BY NONE.
            owned_by_none = True
            owned_by = None
        self.owned_by = SequenceOwner.normalize(dialect, owned_by)
        if self.owned_by is not None and owned_by_none:
            raise ValueError("owned_by and owned_by_none are alternatives")
        self.owned_by_none = owned_by_none

    def validate_cycle_options(self) -> None:
        """Refuse CYCLE and NO CYCLE being requested together."""
        self.require_exclusive_options(self.cycle, self.no_cycle, "cycle", "no_cycle")

    def validate_cache_options(self) -> None:
        """Refuse CACHE n and NO CACHE being requested together."""
        self.require_exclusive_options(self.cache is not None, self.no_cache, "cache", "no_cache")

    def validate_order_options(self) -> None:
        """Refuse ORDER and NO ORDER being requested together."""
        self.require_exclusive_options(self.order, self.no_order, "order", "no_order")

    def validate_cache_value(self) -> None:
        """Refuse a non-positive CACHE count; NO CACHE has its own spelling."""
        if self.cache is not None and self.cache <= 0:
            raise ValueError(
                "cache must be a positive integer; use no_cache=True to spell NO CACHE"
            )

    def validate(self, strict: bool = True) -> None:
        """Public, opt-in validation; ``_format()`` never calls it.

        A backend formatter may call this (or just the ``validate_*`` method it
        cares about) before spelling the clause. The order matches the original
        constructor checks so a malformed combination reports the same error.
        """
        if not strict:
            return
        self.validate_cycle_options()
        self.validate_cache_options()
        self.validate_order_options()
        self.validate_cache_value()

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_alter_sequence_statement"
