# src/rhosocial/activerecord/backend/expression/column_types.py
"""Column references, narrowed to the value type they hold.

A column reference is a value, and what can be done to a value depends on what
it holds: a numeric column can be added to, a text column can be ``LIKE``-matched,
a JSON column can be navigated by path. An untyped
:class:`~...expression.column_types.column.Column` promises none of that, which is what makes
``User.c.age.like('%x%')`` fail at the point where the caller is told rather than
at the database.

The narrowing
-------------
Fetching a column is an operation, so a column reference is one thing: a value
type (:mod:`~...expression.value_types.value_types`) plus the name to read from. Each class
here is exactly those two bases and nothing else::

    class NumericColumn(NumericValue, ColumnBase):

That is the whole mechanism. It used to be a hand-written mixin list per class,
which stated the same fact a second time in a place that had to be kept in step
-- and nothing checked that it was. The lists were identical, base for base, to
the value type each column named, which is measurable: comparing the operation
sets of ``NumericColumn`` and ``NumericValue`` gives an empty symmetric
difference, for every column that has a value type.

The exception is the seven *surface-only* classes -- ``GeometryColumn``,
``VectorColumn``, ``BitStringColumn``, ``RangeColumn``, ``MultirangeColumn``,
``MacAddressColumn`` and ``IntervalColumn``. Their families have no operation
the framework can promise on every backend (see :class:`SurfaceOnlyValue`), so
they take ``ColumnBase`` alone rather than a value type that would promise one.
A backend that does model those operations declares its own class deriving
from these.

Nothing about the *storage* type appears here. A ``UUIDColumn`` is a
``UUIDColumn`` on every backend; how the value is stored is the DDL layer's
business (``DataType`` / ``format_data_type_*``), and the two never read each
other. See ``expression/types/__init__.py`` for the DDL-side boundary.
"""

from functools import lru_cache
from typing import Optional, TYPE_CHECKING

from ..bases.bases import SQLValue
from ..value_types.value_types import (
    ArrayValue,
    BooleanValue,
    JSONValue,
    NumericValue,
    OpaqueValue,
    TemporalValue,
    TextValue,
    XMLValue,
)
from ..bases.mixins import (
    AliasableMixin,
    NullTestMixin,
    TypeCastingMixin,
)

from abc import ABCMeta, abstractmethod

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class ColumnBase(
    AliasableMixin,
    NullTestMixin,
    TypeCastingMixin,
    SQLValue,
    metaclass=ABCMeta,
):
    """Common base for every column expression.

    Carries only the operations that make sense for *any* value — aliasing,
    null tests, casting and collation — plus the eight attributes
    :meth:`SQLDialectBase.format_column` reads (``name`` / ``table`` /
    ``schema_name`` / ``alias`` and their four ``*_need_quote`` flags).

    Comparison is deliberately **not** here. It used to be, which made
    ``xml_col = xml_col`` an identity comparison in Python and a refused
    predicate at the database. Every family that can be compared names
    :class:`ComparisonMixin` for itself, and the XML family names
    :class:`NotComparableMixin` instead.

    The formatting method is **abstract here**. A column class exists to say
    what it holds, and the spelling it formats as is part of that statement,
    so each concrete class answers :attr:`format_method` with its one line —
    a subclass that forgets is a construction-time error rather than a column
    that silently formats as nothing.

    A column's value type is the class itself. There is no tag, no label and
    no per-instance override: ``StringColumn`` holds text, ``IntegerColumn``
    holds a whole number, and an operation is offered because the class mixes
    in the mixin that provides it. Two classes that offer the same operations
    are still two classes when they hold different things, and one class that
    held two different things would be the bug.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        name: str,
        table: Optional[str] = None,
        alias: Optional[str] = None,
        schema_name: Optional[str] = None,
        name_need_quote: bool = True,
        alias_need_quote: bool = True,
        schema_need_quote: bool = True,
        table_need_quote: bool = True,
    ):
        super().__init__(dialect)
        self.name_need_quote = self.quote_flag(name_need_quote, "name_need_quote")
        self.alias_need_quote = self.quote_flag(alias_need_quote, "alias_need_quote")
        self.schema_need_quote = self.quote_flag(schema_need_quote, "schema_need_quote")
        self.table_need_quote = self.quote_flag(table_need_quote, "table_need_quote")
        self.name = name
        self.table = table
        self.alias = alias
        self.schema_name = schema_name

    @property
    @abstractmethod
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression.

        Abstract on the base: each concrete column class answers the
        spelling for itself, next to the family it names.
        """

    def __repr__(self) -> str:
        parts = [repr(self.name)]
        if self.table:
            parts.insert(0, f"{self.table}.")
        return f"<{type(self).__name__} {''.join(parts)}>"


class StringColumn(TextValue, ColumnBase):
    """A column holding text: comparison, ``LIKE`` / ``ILIKE``, casting.

    Not available: arithmetic. ``LIKE`` against a numeric column is a
    database-side type error, so the framework no longer offers it.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"



class NumericColumn(NumericValue, ColumnBase):
    """A column holding a number: comparison and arithmetic.

    One class for every numeric width and precision: the operations are the
    same whatever the value was declared as, and the difference between a
    ``NUMERIC(18,4)`` and a ``DOUBLE PRECISION`` belongs to the DDL layer's
    ``DataType``, which is a separate concern and never read from here. A
    backend that models a numeric type of its own — a monetary amount, an
    unsigned width — derives from this and inherits what it agrees with.

    Not available: ``LIKE`` / ``ILIKE``.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"



class IntegerColumn(NumericColumn):
    """A column holding a whole number.

    A subclass rather than a sibling of :class:`NumericColumn`: arithmetic on a
    whole number is arithmetic, so there is nothing to redeclare. What differs
    is the *result* — SQL keeps ``CEIL`` of a whole number a whole number, while
    ``SQRT`` of one generally is not — and the result type is settled by the
    operation's own declaration at run time (the math factories tag their
    results through ``annotation_for``), not by a mixin arranged in the MRO.

    ``TranscendentalMixin`` is inherited and not withheld: ``log(2)`` is a legal
    query the database will answer, and an integer behaving differently from the
    float it widens to would be a difference the caller cannot see or explain.
    A monetary column is different in kind rather than in width, and is the case
    that leaves this mixin out.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class TimestampColumn(TemporalValue, ColumnBase):

    """A column holding a date/time.

    Adds the temporal surface — :meth:`~...mixins.DateTimeMixin.date_trunc`,
    :meth:`~...mixins.DateTimeMixin.extract`, :meth:`~...mixins.DateTimeMixin.date_add`
    and friends — so ``User.c.created_at.date_trunc("month")`` no longer
    requires threading the dialect into a free function by hand.

    Arithmetic is interval-based: ``created_at + one_day`` is allowed, while
    ``created_at + created_at`` is refused at construction (see
    :class:`~...mixins.TemporalArithmeticMixin`).

    Not available: ``LIKE`` / ``ILIKE``.

    Renamed from ``DateTimeColumn``: the column layer models *values*, and the
    value a ``DATETIME``/``TIMESTAMP`` column hands back is a point in time —
    ``TimestampValue``'s family. ``datetime`` is one vendor's spelling
    for it (and the name of the Python type); the four storage flavours the
    vendors really offer — civil date, civil time, instant, instant with zone —
    are the DDL layer's ``DataType`` distinction and never read from here.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class BooleanColumn(BooleanValue, ColumnBase):

    """A column holding a truth value: boolean algebra, comparison, casting.

    The boolean-domain surface a ``bool`` field is guaranteed: ``is_true()`` /
    ``is_false()`` (three-valued-logic-correct, and spelled ``IS TRUE`` /
    ``IS FALSE`` rather than ``= 1`` / ``= 0`` -- PostgreSQL rejects
    ``boolean = integer`` outright), plus ``&`` / ``|`` / ``~`` for combining
    and negating them.

    :class:`BooleanLogicMixin` is the reason the class is not just
    ``ComparisonMixin``: those three operators are the same connectives
    :class:`~...mixins.LogicalMixin` gives a *predicate*, applied here to a
    value that is itself a truth value. The mixin is composed rather than
    inherited for the reason every family here is -- a string column has no
    ``AND``, and giving it one would be the guess the narrow classes exist to
    avoid.

    Aggregates (``SUM`` / ``BOOL_AND``) are deliberately **not** here. Four
    backends split on them -- PostgreSQL has no ``sum(boolean)`` while SQLite
    has no ``BOOL_AND`` -- so there is no single expression that means "any" or
    "all" everywhere; a caller that needs one states the backend-specific
    spelling explicitly.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class BinaryColumn(OpaqueValue, ColumnBase):

    """A column holding raw bytes: comparison, casting, collation."""

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class UUIDColumn(OpaqueValue, ColumnBase):

    """A column holding a UUID.

    Carries no UUID-specific operator, because portable SQL has none — a UUID
    column supports exactly what any other value column does. The class
    exists so the value family is visible (in reprs, in tests) and so a
    backend that *does* have an operation for it has an
    unambiguous home. Storage is the DDL layer's concern.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class JSONColumn(JSONValue, ColumnBase):

    """A column holding JSON: comparison, casting, and path access.

    Adds :meth:`~...mixins.JSONAccessorMixin.json_path` (scalar, terminal)
    and :meth:`~...mixins.JSONAccessorMixin.json_value` (JSON, chainable).

    Not available: ``LIKE`` / ``ILIKE`` and arithmetic — those apply to the
    text a path access *returns*, not to the document.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class ArrayColumn(ArrayValue, ColumnBase):

    """A column holding an array: :meth:`~...mixins.ArrayMixin.array_length`
    and :meth:`~...mixins.ArrayMixin.unnest`."""

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class XMLColumn(XMLValue, ColumnBase):
    """A column holding an XML document: alias, null tests, casting — no comparison.

    The XML value surface is *not* the general value surface with a few
    operations missing; it is a different shape. Every backend that has an XML
    type refuses comparison on it:

    * PostgreSQL: ``SELECT '<a/>'::xml = '<a/>'::xml`` is
      ``ERROR: operator does not exist: xml = xml``. Ordering and ``IN`` are
      refused the same way; ``IS NULL`` / ``IS NOT NULL`` are accepted.
    * SQL Server: "the xml data type cannot be compared or sorted" — its
      documented limitation, and the reason ``xml`` columns reject ``=``,
      ``<``, ``ORDER BY`` and ``GROUP BY``.
    * Oracle: ``XMLType`` has no comparison operators either; equality is
      expressed by SQL/XML functions (``XMLExists``, ``existsNode``), not by
      ``=``.

    So this class carries what remains: aliasing, the null tests (the one test
    those backends all accept), casting, and an explicit refusal of arithmetic
    and comparison — the latter via :class:`NotComparableMixin`, because
    Python resolves ``==`` / ``<`` on the type and a class that merely omitted
    them would silently fall back to identity equality.

    **No Python annotation maps to this class yet.** A field annotated ``str``
    is a :class:`StringColumn`, even when its DDL type is ``XML``: the model
    layer classifies by the Python value and this package deliberately models
    no Python XML document type. The class exists
    for the lattice — an operation that hands back an XML value from a column
    has something to be typed as, casts to :class:`~...types.XmlType` land
    here, and a backend that models its own XML column has a correct parent
    to derive from. A future annotation is possible but is not this change:
    the options are a third-party document class, bytes-as-document, or a
    dedicated wrapper type, and choosing one is a modelling decision rather
    than a mapping entry.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class GeometryColumn(ColumnBase):
    """A column holding a geometry value: alias, null tests, casting.

    Deliberately no family operation. Distance, intersection and containment
    are spelled differently -- or not at all -- by each server: PostGIS
    ``ST_Distance``, SQL Server's method form ``geom.STDistance(x)``, MySQL's
    ``ST_Distance``, and no spatial function whatsoever in SQLite, Firebird,
    Snowflake or BigQuery. A backend that models them declares its own class
    (``PostgresGeometryColumn``) deriving from this one.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class VectorColumn(ColumnBase):
    """A column holding a vector: alias, null tests, casting.

    No similarity or distance operation, for the same reason: pgvector uses
    ``<->`` / ``<=>``, MySQL has ``DISTANCE()``, ClickHouse has
    ``L2Distance``, and most backends have neither the type nor the function.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class BitStringColumn(ColumnBase):
    """A column holding a bit string: alias, null tests, casting.

    Bitwise operators are not portable: PostgreSQL spells exclusive-or ``#``
    where MySQL spells it ``^``, shifting differs, and a column carried as
    text has string semantics instead of numeric ones. A backend that models
    its own bit semantics declares a class deriving from this one.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class RangeColumn(ColumnBase):
    """A column holding a range: alias, null tests, casting.

    Containment and overlap (``@>`` / ``<@`` / ``&&``) exist as operators only
    in PostgreSQL. Elsewhere a range is carried as text or JSON, where those
    operators would mean something else entirely, so the core does not offer
    them.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class MultirangeColumn(ColumnBase):
    """A column holding a multirange: alias, null tests, casting.

    Same boundary as :class:`RangeColumn` -- the operators are PostgreSQL's
    alone, and the type itself exists only there.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class MacAddressColumn(ColumnBase):
    """A column holding a MAC address: alias, null tests, casting.

    The type is PostgreSQL's ``macaddr`` / ``macaddr8``; elsewhere an address
    is stored as text with no shared function surface, so there is nothing
    portable to promise beyond the column surface itself.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class IPAddressColumn(ColumnBase):
    """A column holding an IP address (IPv4 or IPv6): alias, null tests, casting.

    The native type is PostgreSQL's ``inet`` or ClickHouse's ``IPv4``/``IPv6``;
    elsewhere an address is stored as text with no shared function surface, so
    there is nothing portable to promise beyond the column surface itself.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


class IntervalColumn(ColumnBase):
    """A column holding a duration: alias, null tests, casting.

    Interval arithmetic and comparison are not portable across the backends
    that have an interval type, and most backends do not have one at all --
    a duration is stored as a number of units or as text. The class names the
    value; the operations remain where the value is known.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_column"


def annotation_for(expr: object):
    """The annotation typing an operation that hands *expr* back.

    ``MIN`` of an integer column is an integer; ``MIN`` of a string column is a
    string, and can still be compared and matched. ``LAG`` over a name is a
    name. So when an operation answers with the thing it was given, this is what
    it asks. It is read off the column *class* because that is where the type
    already lives -- there is no tag to read and no attribute that duplicates the
    class.

    Resolution walks the MRO, so a column class that narrows an existing one
    (``IntegerColumn`` under ``NumericColumn``) is found under its own name and
    a backend's own column class resolves through whichever core class it derives
    from. That walk is why the map is keyed by class rather than by name: a
    backend subclass gets the right answer without saying anything about itself.

    ``None`` is a real answer rather than a failure. A bare ``Parameter`` and an
    untyped ``Column`` say nothing about what a database would hand back, so an
    operation over them stays untyped instead of guessing: the caller who needs a
    specific type says so with ``cast()`` or by annotating the call.

    The table is created on first use and kept. This module is imported by
    :mod:`..core`, so constructing it at import time would need the annotations from
    the module that imports this one.
    """
    for klass in type(expr).__mro__:
        annotation = _column_annotations().get(klass)
        if annotation is not None:
            return annotation
    return None


#: Column class -> the annotation typing an operation that hands that column
#: back. Resolution walks the MRO, so a column class that narrows an existing
#: one is found under its own name: an ``IntegerColumn`` stays a whole number
#: even though it is also a ``NumericColumn``.
#:
#: Every concrete column class this module declares is in here. The test that
#: says so lives beside the map and is why a class added without an entry is a
#: test failure rather than a silently untyped operation.
#:
#: ``TimestampColumn`` is the one judgement call: a column declared ``DATETIME``
#: or ``TIMESTAMP`` holds a date and a time together, which is what a timestamp
#: is. A ``DATE`` or ``TIME`` column is a different storage type in DDL and this
#: module has no column class for either -- the distinction between the temporal
#: types is made where the value is known (see
#: :class:`~...expression.functions.datetime.ExtractExpression`), not by guessing here.
@lru_cache(maxsize=1)
def _column_annotations():
    from ..column_types.declared import (
        ArrayAnnotation,
        BinaryAnnotation,
        BooleanAnnotation,
        IntegerAnnotation,
        JSONAnnotation,
        NumberAnnotation,
        SurfaceOnlyAnnotation,
        TemporalAnnotation,
        TextAnnotation,
        UUIDAnnotation,
        XMLAnnotation,
    )

    return {
        IntegerColumn: IntegerAnnotation,
        NumericColumn: NumberAnnotation,
        StringColumn: TextAnnotation,
        JSONColumn: JSONAnnotation,
        ArrayColumn: ArrayAnnotation,
        BooleanColumn: BooleanAnnotation,
        # A DATETIME or TIMESTAMP column holds a date and a time together.
        TimestampColumn: TemporalAnnotation,
        # XML is a value like the rest: the operations that hand one back (a
        # column, xmlagg, a cast to XmlType) are typed, they just offer the
        # surface an XML document has -- see XMLColumn.
        XMLColumn: XMLAnnotation,
        # A BinaryColumn and a UUIDColumn answer with the operations they have
        # in common and nothing else, so both land on the opaque annotation.
        BinaryColumn: BinaryAnnotation,
        UUIDColumn: UUIDAnnotation,
        # The complex families and a duration share one answer: the framework
        # promises no family operation for any of them, so an operation handing
        # one back is typed as what it holds and offers only the column surface.
        # A backend that models the operations declares its own column class and
        # resolves through this entry.
        GeometryColumn: SurfaceOnlyAnnotation,
        VectorColumn: SurfaceOnlyAnnotation,
        BitStringColumn: SurfaceOnlyAnnotation,
        RangeColumn: SurfaceOnlyAnnotation,
        MultirangeColumn: SurfaceOnlyAnnotation,
        MacAddressColumn: SurfaceOnlyAnnotation,
        IPAddressColumn: SurfaceOnlyAnnotation,
        IntervalColumn: SurfaceOnlyAnnotation,
    }




__all__ = [
    "ColumnBase",
    "StringColumn",
    "NumericColumn",
    "IntegerColumn",
    "TimestampColumn",
    "BooleanColumn",
    "BinaryColumn",
    "UUIDColumn",
    "JSONColumn",
    "ArrayColumn",
    "XMLColumn",
    "GeometryColumn",
    "VectorColumn",
    "BitStringColumn",
    "RangeColumn",
    "MultirangeColumn",
    "MacAddressColumn",
    "IPAddressColumn",
    "IntervalColumn",
    "annotation_for",
]
