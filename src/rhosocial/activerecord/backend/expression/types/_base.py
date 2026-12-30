# src/rhosocial/activerecord/backend/expression/types/_base.py
"""DataType base class — inherits from BaseExpression."""

from __future__ import annotations

import inspect
from abc import ABC
from typing import Any, TYPE_CHECKING, Optional, Tuple

from ..bases.bases import BaseExpression
from ...textscan import is_identifier, is_simple_name, split_dotted

if TYPE_CHECKING:
    from ...dialect import SQLDialectBase


# The field names a type's :attr:`PARAMETERS` tuple is created from, written once
# each. Every concrete type that carries a length, a precision or a
# signedness declares the *same* tuple for the *same* reason, and a spelling
# that drifted between two of them would change which two declarations compare
# equal -- with nothing asserting the agreement. The vocabulary itself is
# enumerated in :attr:`DataType.PARAMETERS`'s comment; these are the tuples
# read off it. Per ``.claude/rules/constants.md`` a value read from more than
# one function, where the readings must agree, takes a module-level constant
# *and* a test that pins it -- see
# ``tests/rhosocial/activerecord_test/feature/rules/test_shared_defaults.py``.

#: The identity parameters of a type whose width is what makes it what it is.
LENGTH_PARAMETERS: Tuple[str, ...] = ("length",)

#: The identity parameters of a type whose fractional-seconds precision is
#: what makes it what it is.
PRECISION_PARAMETERS: Tuple[str, ...] = ("precision",)

#: The identity parameters of a type whose signedness is what makes it what
#: it is.
UNSIGNED_PARAMETERS: Tuple[str, ...] = ("unsigned",)


def _is_dispatch_name(name: object) -> bool:
    """Whether *name* is the lowercase identifier suffix a type dispatches on.

    The grammar is ``^[a-z][a-z0-9_]*$``: an identifier whose characters are
    all lowercase and whose first character is a letter, not an underscore.
    """
    if not isinstance(name, str):
        return False
    return name == name.lower() and is_identifier(name) and not name.startswith("_")


def _backend_slug(module: str) -> Optional[str]:
    """The ``<backend>`` segment of a ``...impl.<backend>...`` module path.

    The slug is the path segment after ``impl``, and it must be a run of
    lowercase letters, digits and underscores (``sqlite``, ``postgres``).
    A path without such a segment has no slug.
    """
    parts = split_dotted(module)
    for index in range(1, len(parts) - 1):
        if parts[index] != "impl":
            continue
        candidate = parts[index + 1]
        if candidate and candidate == candidate.lower() and is_simple_name(candidate):
            return candidate
    return None


class DataType(BaseExpression, ABC):
    """Base for all SQL data type expressions.

    ``DataType`` instances are *value objects* — two instances with the
    same logical parameters compare equal and have the same hash.

    Every concrete type declares its :attr:`name` — the **generic type
    name** used for protocol dispatch (``supports_data_type_<name>`` /
    ``format_data_type_<name>``) and as the key of the dialect's supported
    types mapping.

    Like every expression, a DataType carries an optional dialect
    (conventional first argument, may be deferred and set through the
    ``dialect`` property). Formatting goes through the unified
    ``BaseExpression.to_sql()``: each type formats via the dialect's
    ``format_data_type`` formatting function.

    Backend-specific type configuration is carried by typed constructor
    fields on the backend's own type subclass, never by an untyped bag.

    Spellings
    ---------
    SQL and the supported backends spell one type several ways: ``INT`` is
    SQL's own shorthand for ``INTEGER``, ``CHARACTER VARYING`` for ``VARCHAR``,
    ``BYTEA`` is PostgreSQL's name for a ``BLOB``. Those are **spellings of one
    type**, not separate types — a second class for ``INT`` would make
    ``parse_type("INT")`` and ``parse_type("INTEGER")`` return different classes
    for the same storage, and the schema differ would then need a table of
    strings to tell them apart. So a type that has synonyms declares them as a
    constant :attr:`SPELLINGS` list and takes a ``spelling`` argument naming
    which one to format as.

    Two things follow from that division of labour:

    * **A type with no synonyms declares no list and takes no argument.** There
      is nothing to choose between, so a single-spelling ``SPELLINGS`` and a
      ``spelling`` parameter that can only hold one value are noise.
    * **The expression only collects the parameter.** Which spelling a backend
      actually formats is the formatter's business — ``format_data_type_<name>``
      reads ``data_type.spelling`` and either honours it or reports that this
      dialect does not support it. Keeping the vocabulary in a constant on the
      class is what lets a formatter validate against it in one line.
    """

    #: The known spellings of this concept, for types that have more than one.
    #: Empty on the abstract base and on every type with a single spelling.
    SPELLINGS: Tuple[str, ...] = ()

    #: Which member of :attr:`SPELLINGS` this instance formats as, or ``None``
    #: on the abstract base and on types that take no ``spelling`` argument.
    #:
    #: Deliberately **not** in :attr:`PARAMETERS`.  A spelling is how this
    #: instance is written, not what it is: the same column introspects as
    #: ``character varying(30)`` whichever word created it, so counting it would
    #: make every introspected type unequal to its own declaration and the
    #: schema differ would invent a change.  It does reach the formatted SQL,
    #: which is where the difference is real and visible.
    spelling: Optional[str] = None

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_data_type"

    name: Optional[str] = None
    """Generic type name — the protocol dispatch key
    (``supports_data_type_<name>`` / ``format_data_type_<name>``).
    ``None`` on the abstract base; **mandatory and validated on every
    concrete subclass** (see ``__init_subclass__``)."""

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        # The dispatch key is a protocol contract, not decoration: a
        # concrete type without a valid `name` is undiscoverable by the
        # naming-convention dispatch (format_data_type_<name>) and cannot
        # appear in the dialect's supported-types mapping. Reject at class
        # definition time instead of failing at format time.
        if inspect.isabstract(cls):
            return
        # Names are namespaced: core-defined types own **pure** names
        # (``integer``, ``varchar``, ``timestamp``); backend-specific types
        # carry their backend name as a prefix (``sqlite_real``,
        # ``mysql_int``, ``postgres_uuid``). The prefix makes the origin of
        # a type visible at a glance and keeps the dispatch keys of
        # different backends isolated — which is exactly what ActiveRecord
        # field definitions need to stay portable across backends.
        name = cls.__dict__.get("name")
        if name is None:
            raise TypeError(
                f"{cls.__module__}.{cls.__name__} must declare a generic "
                f"type name: set `name = \"<identifier>\"` on the class. "
                f"The name is the dispatch key for format_data_type_<name>."
            )
        if not _is_dispatch_name(name):
            raise TypeError(
                f"{cls.__module__}.{cls.__name__} declares an invalid "
                f"generic type name {name!r}: it must match "
                f"\"[a-z][a-z0-9_]*\" (a valid identifier suffix)."
            )
        # Enforce the namespace prefix rule: core-defined types (module
        # under ``rhosocial.activerecord.backend.expression.types``) own
        # **pure** names; every other (backend-defined) type must prefix
        # its name with its backend slug derived from the module path.
        # The prefix keeps the dispatch keys of different backends isolated
        # (``format_data_type_<name>`` families never collide) and makes
        # support-list merges unambiguous when a backend dialect folds its
        # own types into the inherited supported-types mapping.
        if not cls.__module__.startswith(
                "rhosocial.activerecord.backend.expression.types"):
            backend = _backend_slug(cls.__module__)
            if backend is None:
                raise TypeError(
                    f"{cls.__module__}.{cls.__name__} is defined outside "
                    f"the core types package but its module path does not "
                    f"contain \".impl.<backend>\"; backend-defined types "
                    f"must live under \"...impl.<backend>...\" so their "
                    f"namespace prefix can be derived."
                )
            prefix = backend + "_"
            if not name.startswith(prefix):
                raise TypeError(
                    f"{cls.__module__}.{cls.__name__} is a backend-defined "
                    f"type: its generic type name {name!r} must be "
                    f"namespaced with the backend slug and start with "
                    f"{prefix!r} (e.g. \"{prefix}<name>\"). The prefix "
                    f"keeps dispatch keys "
                    f"(format_data_type_<name>) isolated per backend and "
                    f"makes support-list merges unambiguous."
                )

    def __init__(self, dialect: Optional["SQLDialectBase"] = None):
        super().__init__(dialect)

    # ----- value-object semantics (ignore dialect for equality) -----

    #: The instance attributes that constitute this type's **identity**, in
    #: comparison order.  Equality, hashing and ``repr`` read it and nothing
    #: else does.
    #:
    #: What belongs here is what makes two declarations of this type *different
    #: columns* — ``length``, ``precision``, ``scale``, ``unsigned``,
    #: ``values``, ``raw``, ``fields``, ``element_type``, ``dimensions``.
    #:
    #: What does **not** belong here is :attr:`spelling`.  A spelling is a
    #: formatting choice, not a property of the value: ``CREATE TABLE t (a
    #: VARCHAR(30))`` and a catalog that reports ``character varying(30)`` are
    #: the same column, and PostgreSQL reports the long form for every such
    #: column regardless of how it was written.  Counting the spelling would
    #: make every introspected column compare unequal to the declaration that
    #: produced it, and the schema differ would report a change that does not
    #: exist.  Two declarations that differ only in spelling are ``==``; the
    #: difference is still visible in the formatted SQL, and ``spelling`` still
    #: round-trips through :meth:`~...expression.bases.bases.BaseExpression.get_params`
    #: because serialization needs everything the constructor took.
    #:
    #: Declare parameters here rather than overriding anything.  A subclass
    #: inherits the base ``__eq__``/``__hash__`` and is done.
    #:
    #: This is deliberately **not** the serialization surface.  ``get_params``
    #: is the single serialization path for all expressions and reads the
    #: constructor signature; there is exactly one answer to "what does it take
    #: to rebuild this", and it is not this one.
    #:
    #: **A dialect must honour or refuse every field named here — never drop
    #: one.**  A field in this tuple is part of the type's identity, so two
    #: declarations differing only in it are *different columns*, and the
    #: schema differ reports them as such.  That makes exactly three honest
    #: answers for a formatter, and only three:
    #:
    #:   * **honour** it — flipping the field changes the formatted SQL, because
    #:     the field changes what the server will store;
    #:   * **refuse** it — flipping the field raises an error that names the
    #:     field and says why *this* backend cannot do it.  Use this when the
    #:     backend has no such concept (``unsigned`` where the server has no
    #:     unsigned integers).  The backend's own documentation belongs in the
    #:     refusal's message;
    #:   * **not belong here at all** — remove the field from this tuple, and
    #:     say in the class docstring why the concept does not have it (a
    #:     ``SERIAL`` column has no signedness: the auto-increment is a column
    #:     default, not a property of the storage).
    #:
    #: Silently dropping a declared field is the one thing that cannot be
    #: allowed: the caller gets a column that is not the one they declared, and
    #: the call reports success.  Two columns differing only in that field also
    #: format byte-identical SQL, so nothing downstream can notice.
    PARAMETERS: Tuple[str, ...] = ()

    def identity(self) -> tuple:
        """The values of :attr:`PARAMETERS`, in declaration order.

        Derived, never overridden: an override here would be a second,
        divergent answer to "what makes two of these different columns".
        """
        return tuple(getattr(self, field) for field in self.PARAMETERS)

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return False
        return self.identity() == other.identity()

    def __hash__(self) -> int:
        return hash((type(self), self.identity()))

    # ----- factory (delegated by dialect) -----

    @staticmethod
    def parse_data_type_str(dialect: "SQLDialectBase", raw: str) -> "DataType":
        """Fallback-only parse: no dialect protocol parse exists; returns CustomType.

        Type-spelling parsing is a backend-local, introspection-only concern
        (see SQLiteTypeParser). Without such a parser, the honest answer is the
        raw spelling preserved as a CustomType.
        """
        from .custom import CustomType
        return CustomType(dialect, raw=raw)


    @staticmethod
    def as_type(dialect: "SQLDialectBase", value: Any) -> "DataType":
        """The type node for *value*, which may be a node or a type name.

        The write direction's counterpart to :meth:`parse_data_type_str`.  A
        name is not parsed here -- it is *claimed*: the type is settled in
        advance, and a name the framework does not model becomes a
        :class:`CustomType`, whose name the grammar validates.  A type
        position cannot take a bound parameter, so what lands there is code,
        not data, and the grammar is what keeps it a name.

        A node is used as it is, so a type the framework *does* model is
        formatted by the dialect in its own spelling: ``TextType`` is ``TEXT``
        on PostgreSQL and ``CLOB`` on Oracle.

        Args:
            dialect: The dialect the type belongs to.
            value: A type node, or a type name.

        Returns:
            The type node.

        Raises:
            TypeError: If *value* is neither a node nor a name.
            InvalidTypeNameError: If *value* is a name that is not one.
        """
        if isinstance(value, DataType):
            return value
        if isinstance(value, str):
            from .custom import CustomType

            return CustomType(dialect, raw=value)
        raise TypeError(
            "a type must be a type name or a DataType, got "
            f"{type(value).__name__}"
        )

    def __repr__(self) -> str:
        params = self.identity()
        if params:
            return f"{type(self).__name__}{params}"
        return f"{type(self).__name__}()"
