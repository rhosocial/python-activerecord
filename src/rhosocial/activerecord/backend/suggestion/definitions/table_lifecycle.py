# src/rhosocial/activerecord/backend/suggestion/definitions/table_lifecycle.py
"""Typed requests for the CREATE TABLE / DROP TABLE suggestion pair.

A request carries *facts only*: the table reference, the shapes the model
declares (columns, primary key, indexes, constraints, comments), the partition
declaration, the generated-key preference and the caller's drop modifiers.
Version, connection and SQL text stay out -- version lives on the dialect,
the connection belongs to the backend, and the suggestion layer never renders
SQL.

The property vocabularies name what a caller may ask to have reported.  A
request's ``requested`` is normalised leniently: the historical partition
property names still normalise to :class:`PartitionProperty`, and the new
table-lifecycle names normalise to their own enum, so an old caller keeps
working unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, ClassVar, Optional, Tuple

from ...expression.objects import Table
from .dml_returning import PrimaryKeyShape
from .generated_key import GeneratedKeyRequest
from .partition import PartitionProperty


class TableKind(str, Enum):
    """The kind of table a lifecycle request addresses."""

    __str__ = str.__str__

    REGULAR = "regular"
    TEMPORARY = "temporary"
    PARTITIONED = "partitioned"


class ConstraintKind(str, Enum):
    """The constraint kinds a table declaration can carry."""

    __str__ = str.__str__

    PRIMARY_KEY = "primary_key"
    UNIQUE = "unique"
    CHECK = "check"
    FOREIGN_KEY = "foreign_key"


class TableObjectKind(str, Enum):
    """The object kinds a table declaration is made of.

    A table is a graph, not only a set of columns: a primary key, secondary
    indexes, table constraints, comments, the sequence behind a generated key
    and the partition declaration are separate objects with their own
    lifecycles.  Both the CREATE/DROP requests and the ALTER request describe
    the same graph, so a consumer can map one vocabulary onto the other.
    """

    __str__ = str.__str__

    TABLE = "table"
    COLUMN = "column"
    PRIMARY_KEY = "primary_key"
    INDEX = "index"
    CONSTRAINT = "constraint"
    COMMENT = "comment"
    SEQUENCE = "sequence"
    PARTITION = "partition"
    TABLE_OPTIONS = "table_options"


class TableObjectOperation(str, Enum):
    """What happens to one table object between two declarations."""

    __str__ = str.__str__

    CREATE = "create"
    DROP = "drop"
    ALTER = "alter"
    RENAME = "rename"
    REORDER = "reorder"


class CreateTableProperty(str, Enum):
    """The named properties a CREATE TABLE request may ask to have reported."""

    __str__ = str.__str__

    TABLE = "table"
    COLUMNS = "columns"
    PRIMARY_KEY = "primary_key"
    INDEXES = "indexes"
    CONSTRAINTS = "constraints"
    COMMENTS = "comments"
    PARTITION = "partition"
    GENERATED_KEY = "generated_key"
    LAYOUT = "layout"
    TRANSACTIONAL = "transactional"
    IF_NOT_EXISTS = "if_not_exists"
    TABLE_OPTIONS = "table_options"
    STORAGE = "storage"
    TABLESPACE = "tablespace"
    INHERITS = "inherits"


class DropTableProperty(str, Enum):
    """The named properties a DROP TABLE request may ask to have reported."""

    __str__ = str.__str__

    TABLE = "table"
    DEPENDENTS = "dependents"
    SEQUENCE = "sequence"
    PARTITION = "partition"
    IF_EXISTS = "if_exists"
    CASCADE = "cascade"
    PURGE = "purge"


@dataclass(frozen=True)
class ColumnShape:
    """One column as a fact, without its type or SQL spelling."""

    name: str
    nullable: bool = True
    generated: bool = False
    has_comment: bool = False


@dataclass(frozen=True)
class IndexShape:
    """One index as a fact: its name, columns and uniqueness.

    ``declaration`` carries the full index declaration when the caller has
    one.  The summary fields stay readable without touching an expression
    tree; the declaration lets a suggestion materialise the exact CREATE
    INDEX statement instead of an approximation from the summary.
    """

    name: str
    columns: Tuple[str, ...] = ()
    unique: bool = False
    declaration: Optional[Any] = None


@dataclass(frozen=True)
class ConstraintShape:
    """One table constraint as a fact.

    ``declaration`` carries the full constraint expression -- including a
    foreign key's target relation as a ``Table`` object -- so a plan materialises
    it without re-deriving it.  There is deliberately no flattened
    ``references`` string: a second, string-shaped copy of the same fact is how
    the schema qualification of a foreign key target gets lost.  ``name`` is
    ``None`` for an unnamed constraint, which some dialects cannot drop by
    declaration.
    """

    kind: ConstraintKind
    name: Optional[str] = None
    columns: Tuple[str, ...] = ()
    declaration: Optional[Any] = None


@dataclass(frozen=True)
class CommentShape:
    """Which comments a table declaration carries, and their text.

    The presence flags stay the cheap summary; ``table_text`` and the
    parallel ``column_texts`` carry the text when the caller knows it.  A
    ``None`` text is "not known here", never "clear the comment": a plan
    must not invent a ``COMMENT ... IS NULL`` from a missing string.
    """

    table: bool = False
    columns: Tuple[str, ...] = ()
    table_text: Optional[str] = None
    column_texts: Tuple[Optional[str], ...] = ()


def _normalise_requested(request: Any) -> None:
    """Normalise report names, accepting the old and the new vocabulary.

    The partition property vocabulary came first and is still what a
    partition-maintenance caller passes; the table-lifecycle vocabulary is
    tried second so a caller can ask for ``columns`` or ``dependents`` too.
    """
    allowed = {str(item): item for item in request.PROPERTIES}
    normalised = []
    for item in request.requested:
        if isinstance(item, PartitionProperty):
            normalised.append(item)
            continue
        try:
            normalised.append(PartitionProperty(item))
            continue
        except ValueError:
            pass
        try:
            normalised.append(allowed[str(item)])
        except KeyError:
            raise ValueError(
                f"{type(request).__name__} does not declare the requested " f"property {item!r}"
            ) from None
    object.__setattr__(request, "requested", tuple(normalised))


def _validate_lifecycle(request: Any) -> None:
    """Normalize report names and require a real table reference when present."""
    table = request.table
    if table is not None and not isinstance(table, Table):
        raise TypeError("table must be an expression Table reference, not a string or bare name")
    _normalise_requested(request)


@dataclass(frozen=True)
class _TableLifecycleRequest:
    table: Any = None
    requested: Tuple[Any, ...] = ()

    def __post_init__(self) -> None:
        _validate_lifecycle(self)


@dataclass(frozen=True)
class CreateTableRequest(_TableLifecycleRequest):
    """A CREATE TABLE suggestion request carrying the declaration's facts."""

    table_kind: TableKind = TableKind.REGULAR
    columns: Tuple[ColumnShape, ...] = ()
    primary_key: Optional[PrimaryKeyShape] = None
    indexes: Tuple[IndexShape, ...] = ()
    constraints: Tuple[ConstraintShape, ...] = ()
    comments: CommentShape = field(default_factory=CommentShape)
    partition: Optional[Any] = None
    generated_key: Optional[GeneratedKeyRequest] = None
    #: The caller's own CREATE TABLE flags and table-level options.  The
    #: suggestion layer never renders them; a backend reads them only to
    #: decide where the option belongs in the plan.
    if_not_exists: bool = False
    table_options: Optional[Any] = None
    storage: Optional[Any] = None
    tablespace: Optional[str] = None
    inherits: Tuple[Table, ...] = ()

    PROPERTIES: ClassVar[Tuple[CreateTableProperty, ...]] = (
        CreateTableProperty.TABLE,
        CreateTableProperty.COLUMNS,
        CreateTableProperty.PRIMARY_KEY,
        CreateTableProperty.INDEXES,
        CreateTableProperty.CONSTRAINTS,
        CreateTableProperty.COMMENTS,
        CreateTableProperty.PARTITION,
        CreateTableProperty.GENERATED_KEY,
        CreateTableProperty.LAYOUT,
        CreateTableProperty.TRANSACTIONAL,
        CreateTableProperty.IF_NOT_EXISTS,
        CreateTableProperty.TABLE_OPTIONS,
        CreateTableProperty.STORAGE,
        CreateTableProperty.TABLESPACE,
        CreateTableProperty.INHERITS,
    )

    def __post_init__(self) -> None:
        super().__post_init__()
        object.__setattr__(self, "table_kind", TableKind(self.table_kind))
        object.__setattr__(self, "columns", tuple(self.columns or ()))
        object.__setattr__(self, "indexes", tuple(self.indexes or ()))
        object.__setattr__(self, "constraints", tuple(self.constraints or ()))
        object.__setattr__(
            self,
            "inherits",
            tuple(self.inherits or ()),
        )
        if self.comments is None:
            object.__setattr__(self, "comments", CommentShape())


@dataclass(frozen=True)
class DropTableRequest(_TableLifecycleRequest):
    """A DROP TABLE suggestion request carrying the declaration's facts."""

    table_kind: TableKind = TableKind.REGULAR
    partitioned: bool = False
    #: Dependent foreign keys, each ``<referencing table>.<constraint address>``:
    #: the table that holds the constraint, then the address its
    #: ``DROP CONSTRAINT`` takes (a constraint name, or the column an engine
    #: names the constraint after).
    inbound_foreign_keys: Tuple[str, ...] = ()
    #: Sequences the caller says are owned by this table.
    owned_sequences: Tuple[str, ...] = ()
    #: Sequences owned outside this table; they need their own drop.
    external_sequences: Tuple[str, ...] = ()
    if_exists: bool = False
    cascade: bool = False
    restrict: bool = False
    purge: bool = False

    PROPERTIES: ClassVar[Tuple[DropTableProperty, ...]] = (
        DropTableProperty.TABLE,
        DropTableProperty.DEPENDENTS,
        DropTableProperty.SEQUENCE,
        DropTableProperty.PARTITION,
        DropTableProperty.IF_EXISTS,
        DropTableProperty.CASCADE,
        DropTableProperty.PURGE,
    )

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.cascade and self.restrict:
            raise ValueError("cascade and restrict are exclusive spellings")
        object.__setattr__(self, "table_kind", TableKind(self.table_kind))
        for name, value in (
            ("inbound_foreign_keys", self.inbound_foreign_keys),
            ("owned_sequences", self.owned_sequences),
            ("external_sequences", self.external_sequences),
        ):
            if value is None:
                value = ()
            elif isinstance(value, str):
                value = (value,)
            else:
                value = tuple(value)
            object.__setattr__(self, name, value)


def supplied_properties(request: Any) -> Tuple[str, ...]:
    """The property names a request carries facts (or decisions) for.

    Used by a backend to fill its property reports: a property is honoured
    when the request supplied the fact it names, never merely because the
    backend could in principle answer it.
    """
    names = []
    if request.table is not None:
        names.append("table")
    if isinstance(request, CreateTableRequest):
        if request.columns:
            names.append("columns")
        if request.indexes:
            names.append("indexes")
        if request.constraints:
            names.append("constraints")
        if request.primary_key is not None:
            names.append("primary_key")
        comments = request.comments
        if comments is not None and (comments.table or comments.columns):
            names.append("comments")
        if request.partition is not None:
            names.append("partition")
        if request.generated_key is not None:
            names.append("generated_key")
    declared = {str(item) for item in request.PROPERTIES}
    if "layout" in declared:
        names.append("layout")
    if "transactional" in declared:
        names.append("transactional")
    if isinstance(request, CreateTableRequest):
        if request.if_not_exists:
            names.append("if_not_exists")
        if request.table_options is not None:
            names.append("table_options")
        if request.storage is not None:
            names.append("storage")
        if request.tablespace is not None:
            names.append("tablespace")
        if request.inherits:
            names.append("inherits")
    elif isinstance(request, DropTableRequest):
        if request.partitioned:
            names.append("partition")
        if request.inbound_foreign_keys:
            names.append("dependents")
        if request.owned_sequences or request.external_sequences:
            names.append("sequence")
        if request.if_exists:
            names.append("if_exists")
        if request.cascade:
            names.append("cascade")
        if request.purge:
            names.append("purge")
    return tuple(dict.fromkeys(names))


@dataclass(frozen=True)
class TableSuggestionResolution:
    """The resolution layer's structural view of a table lifecycle suggestion.

    ``implemented`` is ``False`` when the dialect does not implement the
    request's protocol at all.  That is not an ``absent`` value: the decision
    point does not exist for this dialect.  When it is implemented, ``answer``
    is the protocol's typed value, never a bare boolean or ``None``.
    """

    implemented: bool
    answer: Optional[Any] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution must carry the backend answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("an unimplemented resolution must not carry an answer")


def has_plan_facts(request: Any) -> bool:
    """Whether the request carries facts that order a statement chain.

    A bare table reference (plus columns) keeps the historical single-decision
    answer: the layout alone decides inline vs split.  A sequence, index,
    comment, constraint, partition or dependent object introduces an order the
    flat answer cannot express, so the backend plans the chain.
    """
    if isinstance(request, CreateTableRequest):
        comments = request.comments
        if comments is not None and (comments.table or comments.columns):
            return True
        if request.indexes or request.constraints:
            return True
        if request.generated_key is not None or request.partition is not None:
            return True
    elif isinstance(request, DropTableRequest):
        if request.inbound_foreign_keys or request.external_sequences:
            return True
    return False


__all__ = [
    "TableKind",
    "ConstraintKind",
    "TableObjectKind",
    "TableObjectOperation",
    "CreateTableProperty",
    "DropTableProperty",
    "ColumnShape",
    "IndexShape",
    "ConstraintShape",
    "CommentShape",
    "CreateTableRequest",
    "DropTableRequest",
    "TableSuggestionResolution",
    "has_plan_facts",
    "supplied_properties",
]
