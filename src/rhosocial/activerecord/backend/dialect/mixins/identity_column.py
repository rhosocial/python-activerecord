# src/rhosocial/activerecord/backend/dialect/mixins/identity_column.py
"""Identity-column capability probes and the SQL-standard clause formatter."""

from typing import Tuple, TYPE_CHECKING

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.statements import IdentityClause


class IdentityColumnMixin:
    """Mixin for SQL-standard ``GENERATED ... AS IDENTITY`` column support.

    The identity clause is a *parameterised* column clause: the generation
    mode (``ALWAYS`` / ``BY DEFAULT``) plus optional sequence attributes
    (start, increment, min/max value, cycle, order, cache). One probe answers
    for the mechanism as a whole and one probe answers for each option, so a
    dialect can say exactly which part of the clause it can express. The
    formatter consults every probe before emitting its clause.

    Gating and spelling are separate concerns: the probes answer whether an
    option can be expressed, and the ``identity_*_keyword`` hooks answer how
    the dialect spells it. The hooks default to the SQL-standard spellings --
    ``NO CYCLE`` / ``NO ORDER`` / ``NO CACHE``, with the space -- so a dialect
    whose grammar differs overrides the hook rather than duplicating the
    formatter (a copy of the formatter would also copy the gating, which is
    how the sequence formatter's Oracle override lost its gates).

    This is not ``AUTO_INCREMENT`` (a parameterless marker, carried by
    :class:`AutoIncrementClause` and :class:`AutoIncrementColumnMixin`) and not
    ``SERIAL`` (a PostgreSQL *type*, not a column clause).

    Every probe defaults to ``False``. The direction is deliberate: a probe
    answering ``True`` by default would let the formatter emit a clause the
    server rejects, and the default must hold for dialects that have not
    declared the capability yet. Dialects that accept the clause declare
    ``True`` explicitly.

    Each gate is a one-check ``validate_*`` method the formatter calls before
    spelling anything. A backend with a different rule overrides that same
    name rather than adding a second check beside the formatter.
    """

    #: The group's master gate check. ``validate_identity_clause`` already reads
    #: ``supports_identity_column`` and the formatter calls it before spelling,
    #: so it is the gate rather than a second validator beside it.
    __capability_gate__ = "validate_identity_clause"

    def supports_identity_column(self) -> bool:
        """Whether the dialect accepts a ``GENERATED ... AS IDENTITY`` column.

        Defaults to ``False``: a probe answering ``True`` by default would let
        :meth:`format_identity_clause` emit the clause on a server that has
        never accepted it. Dialects that accept the clause declare ``True``.
        """
        return False

    def supports_identity_generation_always(self) -> bool:
        """Whether ``GENERATED ALWAYS AS IDENTITY`` can be expressed.

        ``ALWAYS`` means the server rejects user-supplied values for the
        column, so a dialect that can only express ``BY DEFAULT`` must answer
        ``False`` here rather than downgrade the request. Defaults to
        ``False``, the fail-closed direction.
        """
        return False

    def supports_identity_start(self) -> bool:
        """Whether the ``START WITH`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction: a requested start
        that cannot be expressed is refused by the formatter, never dropped.
        """
        return False

    def supports_identity_increment(self) -> bool:
        """Whether the ``INCREMENT BY`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction.
        """
        return False

    def supports_identity_minvalue(self) -> bool:
        """Whether the ``MINVALUE`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction.
        """
        return False

    def supports_identity_maxvalue(self) -> bool:
        """Whether the ``MAXVALUE`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction.
        """
        return False

    def supports_identity_cycle(self) -> bool:
        """Whether the ``CYCLE`` / ``NO CYCLE`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction: an explicit cycle
        setting that cannot be expressed is refused by the formatter, never
        dropped.
        """
        return False

    def supports_identity_order(self) -> bool:
        """Whether the ``ORDER`` / ``NO ORDER`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction: an explicit order
        setting that cannot be expressed is refused by the formatter, never
        dropped.
        """
        return False

    def supports_identity_cache(self) -> bool:
        """Whether the ``CACHE`` / ``NO CACHE`` identity option can be expressed.

        Defaults to ``False``, the fail-closed direction: an explicit cache
        setting that cannot be expressed is refused by the formatter, never
        dropped.
        """
        return False

    def validate_identity_clause(self, expr: "IdentityClause") -> bool:
        """One check: the dialect accepts a ``GENERATED ... AS IDENTITY`` column."""
        if not self.supports_identity_column():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY column",
                f"{self.name} does not support IDENTITY columns."
            )
        return True

    def validate_identity_generation_mode(self, expr: "IdentityClause") -> bool:
        """One check: the requested generation mode can be expressed."""
        generation = (expr.generation or "BY DEFAULT").upper()
        if generation == "ALWAYS" and not self.supports_identity_generation_always():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY GENERATED ALWAYS",
                f"{self.name} cannot express GENERATED ALWAYS for an identity "
                f"column; only BY DEFAULT is available."
            )
        return True

    def validate_identity_start_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``START WITH`` option can be expressed."""
        if expr.start is not None and not self.supports_identity_start():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY START",
                f"{self.name} does not support the START WITH identity option."
            )
        return True

    def validate_identity_increment_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``INCREMENT BY`` option can be expressed."""
        if expr.increment is not None and not self.supports_identity_increment():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY INCREMENT",
                f"{self.name} does not support the INCREMENT BY identity option."
            )
        return True

    def validate_identity_minvalue_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``MINVALUE`` option can be expressed."""
        if expr.minvalue is not None and not self.supports_identity_minvalue():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY MINVALUE",
                f"{self.name} does not support the MINVALUE identity option."
            )
        return True

    def validate_identity_maxvalue_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``MAXVALUE`` option can be expressed."""
        if expr.maxvalue is not None and not self.supports_identity_maxvalue():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY MAXVALUE",
                f"{self.name} does not support the MAXVALUE identity option."
            )
        return True

    def validate_identity_cycle_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``CYCLE`` / ``NO CYCLE`` option can be expressed."""
        if (expr.cycle or expr.no_cycle) and not self.supports_identity_cycle():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY CYCLE",
                f"{self.name} does not support the CYCLE identity option."
            )
        return True

    def validate_identity_cache_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``CACHE n`` option can be expressed."""
        if expr.cache is not None and not self.supports_identity_cache():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY CACHE",
                f"{self.name} does not support the CACHE identity option."
            )
        return True

    def validate_identity_no_cache_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``NO CACHE`` option can be expressed."""
        if expr.no_cache and not self.supports_identity_cache():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY CACHE",
                f"{self.name} does not support the CACHE identity option."
            )
        return True

    def validate_identity_order_option(self, expr: "IdentityClause") -> bool:
        """One check: a requested ``ORDER`` / ``NO ORDER`` option can be expressed."""
        if (expr.order or expr.no_order) and not self.supports_identity_order():
            raise UnsupportedFeatureError(
                self.name, "IDENTITY ORDER",
                f"{self.name} does not support the ORDER identity option."
            )
        return True

    def identity_cycle_keyword(self, cycle: bool) -> str:
        """The dialect's spelling of an explicit cycle setting.

        Defaults to the SQL-standard spelling, ``NO CYCLE`` with the space.
        A dialect whose grammar spells the negative form differently (Oracle's
        ``NOCYCLE``) overrides this hook; the formatter keeps gating and calls
        the hook only for spelling.
        """
        return "CYCLE" if cycle else "NO CYCLE"

    def identity_order_keyword(self, order: bool) -> str:
        """The dialect's spelling of an explicit order setting.

        Defaults to the SQL-standard spelling, ``NO ORDER`` with the space;
        dialects with a different negative form override this hook.
        """
        return "ORDER" if order else "NO ORDER"

    def identity_cache_keyword(self, cache: int) -> str:
        """The dialect's spelling of a positive cache setting.

        Defaults to the SQL-standard ``CACHE n`` with the space. The negative
        spelling (``NO CACHE``) has its own hook,
        :meth:`identity_no_cache_keyword`; there is no sentinel count for it.
        Dialects with a different negative form override that hook.
        """
        return f"CACHE {cache}"

    def identity_no_cache_keyword(self) -> str:
        """The dialect's spelling of ``NO CACHE``.

        Defaults to the SQL-standard spelling, ``NO CACHE`` with the space.
        A dialect whose grammar spells the negative form differently (Oracle's
        ``NOCACHE``) overrides this hook; the formatter keeps gating and calls
        the hook only for spelling.
        """
        return "NO CACHE"

    def format_identity_clause(self, expr: "IdentityClause") -> Tuple[str, Tuple]:
        """Format the SQL-standard identity clause.

        Renders `` GENERATED {ALWAYS|BY DEFAULT} AS IDENTITY`` with optional
        ``(START WITH ... INCREMENT BY ... MINVALUE ... MAXVALUE ... CYCLE ... CACHE ... ORDER ...)``.
        Dialects with a different spelling (SQL Server / Snowflake
        ``IDENTITY(seed, inc)``) override this method; their override carries
        the same per-option gating.

        Every gate fails closed and refuses by name rather than dropping the
        clause. Each is a one-check ``validate_*`` method, called here before
        any spelling:

        * :meth:`validate_identity_clause` gates the clause as a whole;
        * :meth:`validate_identity_generation_mode` gates ``ALWAYS``;
        * :meth:`validate_identity_start_option` / ``_increment_option`` /
          ``_minvalue_option`` / ``_maxvalue_option`` / ``_cycle_option`` /
          ``_cache_option`` / ``_no_cache_option`` / ``_order_option`` gate
          each requested option.

        Spelling is delegated to the ``identity_*_keyword`` hooks, which
        default to the SQL-standard forms; a dialect with a different spelling
        overrides the hook instead of copying this method.

        An option whose probe is ``False`` raises ``UnsupportedFeatureError``
        naming that option: dropping it would change the statement's meaning,
        and there is no downgrade or escape.

        Args:
            expr: The ``IdentityClause`` carrying the identity parameters.

        Returns:
            A ``(sql, params)`` tuple with a leading space.

        The clause only collects its options; malformed pairs (both spellings
        of CYCLE/CACHE/ORDER, or a non-positive CACHE count) are refused by
        ``expr.validate()`` before any part of the clause is spelled.

        Raises:
            ValueError: The clause carries a mutually exclusive pair or a
                non-positive CACHE count (reported by ``expr.validate()``).
            UnsupportedFeatureError: If the dialect cannot express the clause,
                the requested generation mode, or one of the requested options.
        """
        expr.validate()
        self.validate_identity_clause(expr)
        self.validate_identity_generation_mode(expr)
        self.validate_identity_start_option(expr)
        self.validate_identity_increment_option(expr)
        self.validate_identity_minvalue_option(expr)
        self.validate_identity_maxvalue_option(expr)
        self.validate_identity_cycle_option(expr)
        self.validate_identity_cache_option(expr)
        self.validate_identity_no_cache_option(expr)
        self.validate_identity_order_option(expr)
        generation = (expr.generation or "BY DEFAULT").upper()
        sql = f" GENERATED {generation} AS IDENTITY"
        attributes = []
        if expr.start is not None:
            attributes.append(f"START WITH {expr.start}")
        if expr.increment is not None:
            attributes.append(f"INCREMENT BY {expr.increment}")
        if expr.minvalue is not None:
            attributes.append(f"MINVALUE {expr.minvalue}")
        if expr.maxvalue is not None:
            attributes.append(f"MAXVALUE {expr.maxvalue}")
        if expr.cycle or expr.no_cycle:
            attributes.append(self.identity_cycle_keyword(expr.cycle))
        if expr.cache is not None:
            attributes.append(self.identity_cache_keyword(expr.cache))
        if expr.no_cache:
            attributes.append(self.identity_no_cache_keyword())
        if expr.order or expr.no_order:
            attributes.append(self.identity_order_keyword(expr.order))
        if attributes:
            sql += f" ({' '.join(attributes)})"
        return sql, ()
