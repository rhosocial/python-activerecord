# src/rhosocial/activerecord/backend/dialect/mixins/ddl_sequence.py
"""Sequence DDL: the capability switches, validators, and formatters of one domain."""

from typing import Tuple, TYPE_CHECKING, Union

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Sequence

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import (
        AlterSequenceStatement,
        CreateSequenceStatement,
        DropSequenceStatement,
    )

SequenceStatement = Union["CreateSequenceStatement", "AlterSequenceStatement", "DropSequenceStatement"]


class SequenceMixin:
    """Sequence DDL: one capability group named ``sequence``.

    The group's stable id is declared explicitly because the module is spelled
    ``ddl_sequence`` while the capability it owns is simply ``sequence``. The
    gate is :meth:`validate_create_sequence_supported`, which reads
    :meth:`supports_sequence`, and each formatter in the group calls it before
    formatting.
    """

    __capability_group__ = "sequence"
    __capability_gate__ = "validate_create_sequence_supported"

    def supports_sequence(self) -> bool:
        """Whether sequence objects are supported.

        Defaults to False.
        """
        return False

    def supports_create_sequence(self) -> bool:
        """Whether CREATE SEQUENCE is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_if_not_exists(self) -> bool:
        """Whether CREATE SEQUENCE IF NOT EXISTS is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_start(self) -> bool:
        """Whether the START WITH sequence option is supported.

        This describes the ``CREATE SEQUENCE ... START WITH`` clause, which
        sets the sequence's initial value. It says nothing about the ALTER-side
        clause of the same spelling; :meth:`supports_alter_sequence_start` is
        the probe that answers for ``ALTER SEQUENCE ... START``.

        Defaults to False.
        """
        return False

    def supports_sequence_increment(self) -> bool:
        """Whether the INCREMENT BY sequence option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_minvalue(self) -> bool:
        """Whether the MINVALUE sequence option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_maxvalue(self) -> bool:
        """Whether the MAXVALUE sequence option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_cycle(self) -> bool:
        """Whether CYCLE option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_cache(self) -> bool:
        """Whether CACHE option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_order(self) -> bool:
        """Whether ORDER option is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_owned_by(self) -> bool:
        """Whether OWNED BY clause is supported.

        Defaults to False.
        """
        return False

    def drops_owned_sequence_with_table(self) -> bool:
        """Whether DROP TABLE also drops sequences owned by its columns.

        Defaults to False: most engines keep a sequence alive after the table
        it served, so a caller that wants it gone drops it explicitly.
        PostgreSQL's ``OWNED BY`` is the notable exception and overrides this
        in that backend.  A caller must never infer the answer from the model.
        """
        return False

    def validate_create_sequence_supported(self, expr: SequenceStatement) -> bool:
        """One check: the dialect has a sequence object. Returns True or raises.

        This is the group's master gate: CREATE, ALTER and DROP all call it
        before formatting, because a dialect without a sequence object cannot
        express any of the three. The wording stays statement-neutral so the
        refusal reads correctly whichever formatter raised it.
        """
        if not self.supports_sequence():
            raise UnsupportedFeatureError(
                self.name, "SEQUENCE", f"{self.name} has no sequence object."
            )
        return True

    def validate_create_sequence_if_not_exists_supported(
        self, expr: "CreateSequenceStatement"
    ) -> bool:
        """One check: CREATE SEQUENCE IF NOT EXISTS is supported. Returns True or raises."""
        if not self.supports_sequence_if_not_exists():
            raise UnsupportedFeatureError(
                self.name,
                "CREATE SEQUENCE IF NOT EXISTS",
                f"{self.name} does not support CREATE SEQUENCE IF NOT EXISTS.",
            )
        return True

    def validate_create_sequence_start_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the START WITH sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_start():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE START",
                f"{self.name} does not support the START WITH sequence option.",
            )
        return True

    def validate_create_sequence_increment_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the INCREMENT BY sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_increment():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE INCREMENT",
                f"{self.name} does not support the INCREMENT BY sequence option.",
            )
        return True

    def validate_create_sequence_minvalue_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the MINVALUE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_minvalue():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE MINVALUE",
                f"{self.name} does not support the MINVALUE sequence option.",
            )
        return True

    def validate_create_sequence_maxvalue_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the MAXVALUE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_maxvalue():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE MAXVALUE",
                f"{self.name} does not support the MAXVALUE sequence option.",
            )
        return True

    def validate_create_sequence_cycle_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the CYCLE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_cycle():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE CYCLE",
                f"{self.name} does not support the CYCLE sequence option.",
            )
        return True

    def validate_create_sequence_cache_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the CACHE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_cache():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE CACHE",
                f"{self.name} does not support the CACHE sequence option.",
            )
        return True

    def validate_create_sequence_no_cache_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: NO CACHE is supported. Returns True or raises."""
        if not self.supports_sequence_cache():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE CACHE",
                f"{self.name} does not support the CACHE sequence option.",
            )
        return True

    def validate_create_sequence_order_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the ORDER sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_order():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE ORDER",
                f"{self.name} does not support the ORDER sequence option.",
            )
        return True

    def validate_create_sequence_owned_by_supported(self, expr: "CreateSequenceStatement") -> bool:
        """One check: the OWNED BY sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_owned_by():
            raise UnsupportedFeatureError(
                self.name,
                "SEQUENCE OWNED BY",
                f"{self.name} does not support the OWNED BY sequence option.",
            )
        return True

    def format_create_sequence_statement(
        self, expr: "CreateSequenceStatement"
    ) -> Tuple[str, tuple]:
        """Format CREATE SEQUENCE statement per SQL standard.

        :meth:`supports_sequence` is consulted first and unconditionally, so a
        dialect that declares no sequence object refuses the statement even if
        it inherited this mixin by mistake.

        Every option the expression carries is then gated by its own probe
        before its clause is emitted -- :meth:`supports_sequence_if_not_exists`
        for IF NOT EXISTS, :meth:`supports_sequence_start` for START WITH,
        :meth:`supports_sequence_increment` for INCREMENT BY,
        :meth:`supports_sequence_minvalue` for MINVALUE,
        :meth:`supports_sequence_maxvalue` for MAXVALUE,
        :meth:`supports_sequence_cycle` for CYCLE,
        :meth:`supports_sequence_cache` for CACHE,
        :meth:`supports_sequence_order` for ORDER, and
        :meth:`supports_sequence_owned_by` for OWNED BY. An option whose probe
        is False raises ``UnsupportedFeatureError`` naming that option rather
        than dropping the clause, which would change the statement's meaning.

        ``NO CYCLE`` is the SQL default, but it is not implicit here: the
        expression carries one parameter per spelling (``cycle`` /
        ``no_cycle``, ``cache`` / ``no_cache``, ``order`` / ``no_order``), and
        an unset pair formats nothing. The parameter selects the spelling; the
        probe answers whether the dialect can express the option at all. An
        explicit spelling whose probe is False raises.

        Args:
            expr: CreateSequenceStatement carrying the sequence name and
                optional start, increment, min/max value, cycle, cache, order,
                and owned-by options.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        The expression only collects its options; malformed pairs (both
        spellings of CYCLE/CACHE/ORDER, or a non-positive CACHE count) are
        refused by ``expr.validate()`` before any clause is spelled.

        Raises:
            ValueError: The expression carries a mutually exclusive pair or a
                non-positive CACHE count (reported by ``expr.validate()``).
            TypeError: ``CreateSequenceStatement.sequence`` is not a Sequence. A
            table would format as a well-formed CREATE SEQUENCE over that table's
            name.
            UnsupportedFeatureError: If the dialect has no sequence object, or
                does not support an option the expression asked for.
        """
        expr.validate()
        if not isinstance(expr.sequence, Sequence):
            raise TypeError(
                f"CreateSequenceStatement.sequence must be a Sequence, "
                f"got {type(expr.sequence).__name__}"
            )
        self.validate_create_sequence_supported(expr)
        parts = ["CREATE SEQUENCE"]
        if expr.if_not_exists:
            self.validate_create_sequence_if_not_exists_supported(expr)
            parts.append("IF NOT EXISTS")
        parts.append(expr.sequence.to_sql()[0])

        if expr.start is not None:
            self.validate_create_sequence_start_supported(expr)
            parts.append(f"START WITH {expr.start}")
        if expr.increment is not None:
            self.validate_create_sequence_increment_supported(expr)
            parts.append(f"INCREMENT BY {expr.increment}")
        if expr.minvalue is not None:
            self.validate_create_sequence_minvalue_supported(expr)
            parts.append(f"MINVALUE {expr.minvalue}")
        if expr.maxvalue is not None:
            self.validate_create_sequence_maxvalue_supported(expr)
            parts.append(f"MAXVALUE {expr.maxvalue}")
        if expr.cycle or expr.no_cycle:
            self.validate_create_sequence_cycle_supported(expr)
            parts.append("CYCLE" if expr.cycle else "NO CYCLE")
        if expr.cache is not None:
            self.validate_create_sequence_cache_supported(expr)
            parts.append(f"CACHE {expr.cache}")
        if expr.no_cache:
            self.validate_create_sequence_no_cache_supported(expr)
            parts.append("NO CACHE")
        if expr.order or expr.no_order:
            self.validate_create_sequence_order_supported(expr)
            parts.append("ORDER" if expr.order else "NO ORDER")
        if expr.owned_by:
            self.validate_create_sequence_owned_by_supported(expr)
            owner_table_sql, _ = expr.owned_by.table.to_sql()
            owner_column = self.format_identifier(expr.owned_by.column)
            parts.append(f"OWNED BY {owner_table_sql}.{owner_column}")

        return " ".join(parts), ()

    def supports_alter_sequence(self) -> bool:
        """Whether ALTER SEQUENCE is supported.

        Defaults to False.
        """
        return False

    def supports_alter_sequence_start(self) -> bool:
        """Whether the ``ALTER SEQUENCE ... START`` clause is supported.

        This describes a different clause from the one
        :meth:`supports_sequence_start` describes. That probe answers for
        ``CREATE SEQUENCE ... START WITH``, which sets the sequence's *initial*
        value; this one answers for ``ALTER SEQUENCE ... START WITH``, which
        several engines refuse outright. A ``True`` for CREATE therefore does
        not imply a ``True`` here, and the two are not interchangeable.

        Defaults to False, deliberately: a probe answering True by default
        would let :meth:`format_alter_sequence_statement` emit ``START WITH``
        on ALTER and hand the server SQL it rejects. ``False`` fails closed, so
        the dialects that accept the clause declare ``True`` explicitly.
        """
        return False

    def validate_alter_sequence_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the dialect has a sequence object to alter. Returns True or raises."""
        if not self.supports_sequence():
            raise UnsupportedFeatureError(
                self.name, "ALTER SEQUENCE", f"{self.name} has no sequence object to alter."
            )
        return True

    def validate_alter_sequence_start_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: ALTER SEQUENCE START is supported. Returns True or raises."""
        if not self.supports_alter_sequence_start():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE START",
                f"{self.name} does not support the START WITH sequence option.",
            )
        return True

    def validate_alter_sequence_increment_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the INCREMENT BY sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_increment():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE INCREMENT",
                f"{self.name} does not support the INCREMENT BY sequence option.",
            )
        return True

    def validate_alter_sequence_minvalue_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the MINVALUE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_minvalue():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE MINVALUE",
                f"{self.name} does not support the MINVALUE sequence option.",
            )
        return True

    def validate_alter_sequence_maxvalue_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the MAXVALUE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_maxvalue():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE MAXVALUE",
                f"{self.name} does not support the MAXVALUE sequence option.",
            )
        return True

    def validate_alter_sequence_cycle_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the CYCLE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_cycle():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE CYCLE",
                f"{self.name} does not support the CYCLE sequence option.",
            )
        return True

    def validate_alter_sequence_cache_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the CACHE sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_cache():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE CACHE",
                f"{self.name} does not support the CACHE sequence option.",
            )
        return True

    def validate_alter_sequence_no_cache_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: NO CACHE is supported. Returns True or raises."""
        if not self.supports_sequence_cache():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE CACHE",
                f"{self.name} does not support the CACHE sequence option.",
            )
        return True

    def validate_alter_sequence_order_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the ORDER sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_order():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE ORDER",
                f"{self.name} does not support the ORDER sequence option.",
            )
        return True

    def validate_alter_sequence_owned_by_supported(self, expr: "AlterSequenceStatement") -> bool:
        """One check: the OWNED BY sequence option is supported. Returns True or raises."""
        if not self.supports_sequence_owned_by():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER SEQUENCE OWNED BY",
                f"{self.name} does not support the OWNED BY sequence option.",
            )
        return True

    def format_alter_sequence_statement(self, expr: "AlterSequenceStatement") -> Tuple[str, tuple]:
        """Format ALTER SEQUENCE statement per SQL standard.

        :meth:`supports_sequence` is consulted first and unconditionally, so a
        dialect that declares no sequence object refuses the statement even if
        it inherited this mixin by mistake.

        RESTART WITH is unconditional once the master switch is on, because no
        dialect in the tree varies it. The other options are each gated before
        their clause is emitted: :meth:`supports_alter_sequence_start` for
        START WITH -- *not* :meth:`supports_sequence_start`, which answers for
        the CREATE-side clause of the same spelling and is consulted by
        :meth:`format_create_sequence_statement` alone --
        :meth:`supports_sequence_increment` for INCREMENT BY,
        :meth:`supports_sequence_minvalue` for MINVALUE,
        :meth:`supports_sequence_maxvalue` for MAXVALUE,
        :meth:`supports_sequence_cycle` for CYCLE,
        :meth:`supports_sequence_cache` for CACHE,
        :meth:`supports_sequence_order` for ORDER, and
        :meth:`supports_sequence_owned_by` for OWNED BY. A requested option
        whose probe is False raises ``UnsupportedFeatureError`` naming it
        instead of the clause being dropped.

        Each two-spelling option carries one parameter per spelling: ``cycle``
        / ``no_cycle``, ``cache`` / ``no_cache``, ``order`` / ``no_order``.
        The parameter selects the spelling; the probe gates whether the
        dialect can express the option at all. An unset pair formats nothing,
        and an explicit spelling whose probe is False raises.

        Args:
            expr: AlterSequenceStatement carrying the sequence name and the
                options to change (restart, start, increment, min/max value,
                cycle, cache, order, and owned-by).

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        As on CREATE, the expression only collects its options; malformed
        pairs are refused by ``expr.validate()`` before any clause is
        spelled.

        Raises:
            ValueError: The expression carries a mutually exclusive pair or a
                non-positive CACHE count (reported by ``expr.validate()``).
            TypeError: ``AlterSequenceStatement.sequence`` is not a Sequence. A
            table would format as a well-formed ALTER SEQUENCE over that table's
            name.
            UnsupportedFeatureError: If the dialect has no sequence object, or
                does not support an option the expression asked for.
        """
        expr.validate()
        if not isinstance(expr.sequence, Sequence):
            raise TypeError(
                f"AlterSequenceStatement.sequence must be a Sequence, "
                f"got {type(expr.sequence).__name__}"
            )
        self.validate_create_sequence_supported(expr)
        self.validate_alter_sequence_supported(expr)
        parts = [f"ALTER SEQUENCE {expr.sequence.to_sql()[0]}"]

        if expr.restart is not None:
            parts.append(f"RESTART WITH {expr.restart}")
        if expr.start is not None:
            self.validate_alter_sequence_start_supported(expr)
            parts.append(f"START WITH {expr.start}")
        if expr.increment is not None:
            self.validate_alter_sequence_increment_supported(expr)
            parts.append(f"INCREMENT BY {expr.increment}")
        if expr.minvalue is not None:
            self.validate_alter_sequence_minvalue_supported(expr)
            parts.append(f"MINVALUE {expr.minvalue}")
        if expr.maxvalue is not None:
            self.validate_alter_sequence_maxvalue_supported(expr)
            parts.append(f"MAXVALUE {expr.maxvalue}")
        if expr.cycle or expr.no_cycle:
            self.validate_alter_sequence_cycle_supported(expr)
            parts.append("CYCLE" if expr.cycle else "NO CYCLE")
        if expr.cache is not None:
            self.validate_alter_sequence_cache_supported(expr)
            parts.append(f"CACHE {expr.cache}")
        if expr.no_cache:
            self.validate_alter_sequence_no_cache_supported(expr)
            parts.append("NO CACHE")
        if expr.order or expr.no_order:
            self.validate_alter_sequence_order_supported(expr)
            parts.append("ORDER" if expr.order else "NO ORDER")
        if expr.owned_by is not None or expr.owned_by_none:
            self.validate_alter_sequence_owned_by_supported(expr)
            if expr.owned_by is not None:
                owner_table_sql, _ = expr.owned_by.table.to_sql()
                owner_column = self.format_identifier(expr.owned_by.column)
                parts.append(f"OWNED BY {owner_table_sql}.{owner_column}")
            else:
                parts.append("OWNED BY NONE")

        return " ".join(parts), ()

    def supports_drop_sequence(self) -> bool:
        """Whether DROP SEQUENCE is supported.

        Defaults to False.
        """
        return False

    def supports_sequence_if_exists(self) -> bool:
        """Whether DROP SEQUENCE IF EXISTS is supported.

        Defaults to False.
        """
        return False

    def validate_drop_sequence_supported(self, expr: "DropSequenceStatement") -> bool:
        """One check: the dialect has a sequence object to drop. Returns True or raises."""
        if not self.supports_sequence():
            raise UnsupportedFeatureError(
                self.name, "DROP SEQUENCE", f"{self.name} has no sequence object to drop."
            )
        return True

    def validate_drop_sequence_if_exists_supported(self, expr: "DropSequenceStatement") -> bool:
        """One check: DROP SEQUENCE IF EXISTS is supported. Returns True or raises."""
        if expr.if_exists and not self.supports_sequence_if_exists():
            raise UnsupportedFeatureError(
                self.name,
                "DROP SEQUENCE IF EXISTS",
                f"{self.name} does not support DROP SEQUENCE IF EXISTS.",
            )
        return True

    def format_drop_sequence_statement(self, expr: "DropSequenceStatement") -> Tuple[str, tuple]:
        """Format DROP SEQUENCE statement per SQL standard.

        :meth:`supports_sequence` is consulted first and unconditionally, so a
        dialect that declares no sequence object refuses the statement even if
        it inherited this mixin by mistake. ``IF EXISTS`` is then gated by
        :meth:`supports_sequence_if_exists`; when the expression asks for it
        and the probe is False, the formatter raises ``UnsupportedFeatureError``
        instead of dropping the clause.

        Args:
            expr: DropSequenceStatement carrying the sequence name and
                optional ``if_exists`` flag.

        Returns:
            Tuple of (SQL string, parameters tuple) for the statement.

        Raises:
            TypeError: ``DropSequenceStatement.sequence`` is not a Sequence. A
            table would format as a well-formed DROP SEQUENCE over that table's
            name.
            UnsupportedFeatureError: If the dialect has no sequence object, or
                does not support DROP SEQUENCE IF EXISTS.
        """
        if not isinstance(expr.sequence, Sequence):
            raise TypeError(
                f"DropSequenceStatement.sequence must be a Sequence, "
                f"got {type(expr.sequence).__name__}"
            )
        self.validate_create_sequence_supported(expr)
        self.validate_drop_sequence_supported(expr)
        self.validate_drop_sequence_if_exists_supported(expr)
        parts = ["DROP SEQUENCE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.sequence.to_sql()[0])
        return " ".join(parts), ()
