# src/rhosocial/activerecord/backend/suggestion/definitions/partition.py
"""Value definitions for the partition-maintenance suggestion family.

One decision point -- "how do I carry out this partition maintenance
operation?" -- is parameterised by :class:`PartitionOperation`. ``reorganize``
is a MySQL/MariaDB *mechanism* for split/merge, not an operation; ``switch`` is
SQL Server's mechanism for attach/detach/exchange. The operation vocabulary
names intents only.

All closed vocabularies are enums (rule S16): operations, strategies, key
forms, move targets, reported properties, fallback kinds and the shared
value/answer states. They are ``str``-Enums so a caller that still passes the
historical word keeps working.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar, Optional, Tuple

from .property import (
    SuggestionPropertyReport as PartitionPropertyReport,
    suggestion_property_reports as partition_property_reports,
)
from .state import SuggestionAnswerStatus, SuggestionValueState


class PartitionStrategy(str, Enum):
    """The layout choice a partition declaration can make."""

    __str__ = str.__str__

    RANGE = "RANGE"
    RANGE_COLUMNS = "RANGE COLUMNS"
    LIST = "LIST"
    LIST_COLUMNS = "LIST COLUMNS"
    HASH = "HASH"
    LINEAR_HASH = "LINEAR HASH"
    KEY = "KEY"
    LINEAR_KEY = "LINEAR KEY"
    INTERVAL = "INTERVAL"
    REFERENCE = "REFERENCE"
    EXPRESSION = "EXPRESSION"


class PartitionKeyForm(str, Enum):
    """What the keys of a partition declaration address."""

    __str__ = str.__str__

    EXPRESSION = "expression"
    COLUMN = "column"
    TUPLE = "tuple"


class PartitionOperation(str, Enum):
    """The partition-maintenance intents a caller can ask about.

    These are intent words. A backend mechanism that happens to serve several
    intents (``REORGANIZE``, ``SWITCH``) is named in ``reason``/``alternatives``
    instead of becoming an operation of its own.
    """

    __str__ = str.__str__

    BUILD = "build"
    ADD = "add"
    DROP = "drop"
    TRUNCATE = "truncate"
    DETACH = "detach"
    ATTACH = "attach"
    EXCHANGE = "exchange"
    SPLIT = "split"
    MERGE = "merge"
    COALESCE = "coalesce"
    REMOVE_PARTITIONING = "remove_partitioning"
    MOVE = "move"
    ANALYZE = "analyze"
    CHECK = "check"
    OPTIMIZE = "optimize"
    REBUILD = "rebuild"
    REPAIR = "repair"
    RETENTION = "retention"
    TABLE_DROP = "table_drop"
    SUB_ADD = "sub_add"
    SUB_DROP = "sub_drop"
    SUB_SPLIT = "sub_split"
    SUB_MERGE = "sub_merge"
    SUB_MOVE = "sub_move"
    SUB_EXCHANGE = "sub_exchange"
    SUB_COALESCE = "sub_coalesce"


class PartitionMoveTarget(str, Enum):
    """Where a partition's storage is moved to."""

    __str__ = str.__str__

    TABLESPACE = "tablespace"
    DISK = "disk"
    VOLUME = "volume"
    TABLE = "table"
    FILEGROUP = "filegroup"


class PartitionProperty(str, Enum):
    """The named properties a partition request may ask to have reported."""

    __str__ = str.__str__

    STRATEGY = "strategy"
    KEYS = "keys"
    DEFINITIONS = "definitions"
    COUNT = "count"
    TABLE = "table"
    NAMES = "names"
    SOURCE = "source"
    TARGET = "target"
    CUTOFF = "cutoff"
    SUBPARTITION = "subpartition"
    INTERVAL = "interval"
    CLUSTER_KEYS = "cluster_keys"
    DESTINATION = "destination"
    DESTINATION_KIND = "destination_kind"
    VALIDATION = "validation"
    INCLUDING_INDEXES = "including_indexes"
    CONCURRENTLY = "concurrently"


@dataclass(frozen=True)
class PartitionSubpartition:
    """A typed subpartition declaration.

    Oracle and MySQL/MariaDB render ``SUBPARTITION BY``; PostgreSQL expresses the
    same intent as a child table that is itself partitioned. The backend decides
    the spelling from ``strategy`` and its own capability switches.
    """

    strategy: PartitionStrategy
    keys: Tuple[Any, ...] = ()
    count: Optional[int] = None
    definitions: Tuple[Any, ...] = ()


#: Every operation's default report set. A caller may narrow ``requested``; a
#: property is never reported unless it is declared in
#: :attr:`PartitionRequestBase.PROPERTIES`.
_DEFAULT_REQUESTED = {
    PartitionOperation.BUILD: (
        PartitionProperty.STRATEGY,
        PartitionProperty.KEYS,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.COUNT,
    ),
    PartitionOperation.ADD: (
        PartitionProperty.TABLE,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.SOURCE,
        PartitionProperty.SUBPARTITION,
    ),
    PartitionOperation.DROP: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.TRUNCATE: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.DETACH: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.TARGET,
        PartitionProperty.CONCURRENTLY,
    ),
    PartitionOperation.ATTACH: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.EXCHANGE: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.TARGET,
        PartitionProperty.VALIDATION,
    ),
    PartitionOperation.SPLIT: (
        PartitionProperty.TABLE,
        PartitionProperty.SOURCE,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.MERGE: (
        PartitionProperty.STRATEGY,
        PartitionProperty.TABLE,
        PartitionProperty.SOURCE,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.COALESCE: (PartitionProperty.TABLE, PartitionProperty.COUNT),
    PartitionOperation.REMOVE_PARTITIONING: (PartitionProperty.TABLE,),
    PartitionOperation.MOVE: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.DESTINATION,
    ),
    PartitionOperation.ANALYZE: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.CHECK: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.OPTIMIZE: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.REBUILD: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.REPAIR: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.RETENTION: (
        PartitionProperty.STRATEGY,
        PartitionProperty.CUTOFF,
        PartitionProperty.TABLE,
        PartitionProperty.DEFINITIONS,
    ),
    PartitionOperation.TABLE_DROP: (PartitionProperty.TABLE,),
    PartitionOperation.SUB_ADD: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.DEFINITIONS,
    ),
    PartitionOperation.SUB_DROP: (PartitionProperty.TABLE, PartitionProperty.NAMES),
    PartitionOperation.SUB_SPLIT: (
        PartitionProperty.TABLE,
        PartitionProperty.SOURCE,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.SUB_MERGE: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.SUB_MOVE: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.DESTINATION,
    ),
    PartitionOperation.SUB_EXCHANGE: (
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.TARGET,
    ),
    PartitionOperation.SUB_COALESCE: (
        PartitionProperty.TABLE,
        PartitionProperty.COUNT,
    ),
}


def _normalise_strategy(strategy: Any) -> Any:
    """Keep a member, accept a word, and keep a clause node as it arrived.

    A member and a word normalise to the member. A ``PARTITION BY`` clause node
    carries its word on ``.method``; an artifact that reads one back presents
    exactly that node, so it is kept unchanged rather than rejected, and a
    backend reads the word off it the way it always has.
    """
    if isinstance(strategy, PartitionStrategy):
        return strategy
    if isinstance(strategy, str):
        try:
            return PartitionStrategy(strategy)
        except ValueError:
            # A word the closed vocabulary does not name stays as it arrived,
            # so the backend can refuse it by name instead of crashing the
            # request construction.
            return strategy
    return strategy


@dataclass(frozen=True)
class PartitionRequestBase:
    """The common shape of one partition operation's request.

    ``operation`` is the class's identity, not a writable field: every concrete
    request declares ``OPERATION`` and inherits the read-only projection. A
    concrete request declares only the fields its operation actually reads.
    ``requested`` names the properties the caller wants reported; an empty
    tuple means the operation's default report set. ``PROPERTIES`` is the
    complete legal vocabulary, so a caller may narrow ``requested`` but cannot
    report an undeclared property.
    """

    strategy: PartitionStrategy
    requested: Tuple[PartitionProperty, ...] = ()
    table: Any = None

    #: The operation this request class asks about; set by every subclass.
    OPERATION: ClassVar[PartitionOperation]
    #: The complete legal property vocabulary, in report order.
    PROPERTIES: ClassVar[Tuple[PartitionProperty, ...]] = (
        PartitionProperty.STRATEGY,
        PartitionProperty.KEYS,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.COUNT,
        PartitionProperty.TABLE,
        PartitionProperty.NAMES,
        PartitionProperty.SOURCE,
        PartitionProperty.TARGET,
        PartitionProperty.CUTOFF,
        PartitionProperty.SUBPARTITION,
        PartitionProperty.INTERVAL,
        PartitionProperty.CLUSTER_KEYS,
        PartitionProperty.DESTINATION,
        PartitionProperty.DESTINATION_KIND,
        PartitionProperty.VALIDATION,
        PartitionProperty.INCLUDING_INDEXES,
        PartitionProperty.CONCURRENTLY,
    )

    def __post_init__(self) -> None:
        """Normalise the closed vocabularies and reject undeclared properties."""
        object.__setattr__(self, "strategy", _normalise_strategy(self.strategy))
        requested = tuple(PartitionProperty(item) for item in self.requested)
        if not requested:
            requested = _DEFAULT_REQUESTED[self.operation]
        undeclared = [item for item in requested if item not in self.PROPERTIES]
        if undeclared:
            raise ValueError(
                "partition request asked for undeclared properties: "
                + ", ".join(str(item) for item in undeclared)
            )
        object.__setattr__(self, "requested", requested)

    @property
    def operation(self) -> PartitionOperation:
        """The operation this request is for, read from the class."""
        return type(self).OPERATION


@dataclass(frozen=True)
class PartitionBuildRequest(PartitionRequestBase):
    """A request to declare a partitioned table at CREATE time."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.BUILD
    keys: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()
    count: Optional[int] = None
    interval: Any = None
    cluster_keys: Tuple[Any, ...] = ()
    subpartition: Optional[PartitionSubpartition] = None
    #: A referenced constraint for REFERENCE partitioning.
    source: Optional[str] = None


@dataclass(frozen=True)
class PartitionAddRequest(PartitionRequestBase):
    """A request to add one partition to an existing table.

    ``target`` names the replacement definitions for the in-place
    (reorganization) variant of the add; ``source`` names the partition being
    reorganized.
    """

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.ADD
    names: Tuple[str, ...] = ()
    definitions: Tuple[Any, ...] = ()
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    subpartition: Optional[PartitionSubpartition] = None


@dataclass(frozen=True)
class PartitionDropRequest(PartitionRequestBase):
    """A request to drop partitions and their data."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.DROP
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionTruncateRequest(PartitionRequestBase):
    """A request to empty partitions while keeping their definitions."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.TRUNCATE
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionDetachRequest(PartitionRequestBase):
    """A request to detach a partition into a standalone table."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.DETACH
    names: Tuple[str, ...] = ()
    target: Tuple[Any, ...] = ()
    concurrently: bool = False
    finalize: bool = False


@dataclass(frozen=True)
class PartitionAttachRequest(PartitionRequestBase):
    """A request to attach a standalone table as a partition."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.ATTACH
    names: Tuple[str, ...] = ()
    definitions: Tuple[Any, ...] = ()
    target: Tuple[Any, ...] = ()
    source: Optional[str] = None


@dataclass(frozen=True)
class PartitionExchangeRequest(PartitionRequestBase):
    """A request to exchange a partition's data with a standalone table."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.EXCHANGE
    names: Tuple[str, ...] = ()
    target: Tuple[Any, ...] = ()
    validation: Optional[bool] = None
    including_indexes: Optional[bool] = None


@dataclass(frozen=True)
class PartitionSplitRequest(PartitionRequestBase):
    """A request to split one partition into replacements."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SPLIT
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class PartitionMergeRequest(PartitionRequestBase):
    """A request to merge adjacent partitions into one."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.MERGE
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionCoalesceRequest(PartitionRequestBase):
    """A request to reduce the number of HASH/KEY partitions."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.COALESCE
    count: Optional[int] = None


@dataclass(frozen=True)
class PartitionRemovePartitioningRequest(PartitionRequestBase):
    """A request to remove partitioning in place, keeping the table."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.REMOVE_PARTITIONING


@dataclass(frozen=True)
class PartitionMoveRequest(PartitionRequestBase):
    """A request to move a partition's storage to another destination."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.MOVE
    names: Tuple[str, ...] = ()
    destination: Optional[str] = None
    destination_kind: Optional[PartitionMoveTarget] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.destination_kind is not None:
            object.__setattr__(self, "destination_kind", PartitionMoveTarget(self.destination_kind))


@dataclass(frozen=True)
class PartitionAnalyzeRequest(PartitionRequestBase):
    """A request to refresh statistics for partitions."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.ANALYZE
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionCheckRequest(PartitionRequestBase):
    """A request to check partition data/index consistency."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.CHECK
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionOptimizeRequest(PartitionRequestBase):
    """A request to reclaim or compact partition storage."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.OPTIMIZE
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionRebuildRequest(PartitionRequestBase):
    """A request to rebuild partition storage."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.REBUILD
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionRepairRequest(PartitionRequestBase):
    """A request to repair a partition."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.REPAIR
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionRetentionRequest(PartitionRequestBase):
    """A request to retire partitions older than a cutoff."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.RETENTION
    definitions: Tuple[Any, ...] = ()
    names: Tuple[str, ...] = ()
    cutoff: Any = None


@dataclass(frozen=True)
class PartitionTableDropRequest(PartitionRequestBase):
    """A request to drop the whole partitioned table.

    ``table`` is an expression :class:`Table` reference, never a bare name;
    this preserves the catalog/schema identity through the DROP suggestion.
    """

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.TABLE_DROP

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.table is not None:
            from ...expression.objects import Table

            if not isinstance(self.table, Table):
                raise TypeError("table must be an expression Table reference, not a string")


@dataclass(frozen=True)
class PartitionSubAddRequest(PartitionRequestBase):
    """A request to add a subpartition."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_ADD
    names: Tuple[str, ...] = ()
    definitions: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class PartitionSubDropRequest(PartitionRequestBase):
    """A request to drop a subpartition."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_DROP
    names: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PartitionSubSplitRequest(PartitionRequestBase):
    """A request to split a subpartition."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_SPLIT
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class PartitionSubMergeRequest(PartitionRequestBase):
    """A request to merge subpartitions."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_MERGE
    names: Tuple[str, ...] = ()
    target: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class PartitionSubMoveRequest(PartitionRequestBase):
    """A request to move a subpartition's storage."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_MOVE
    names: Tuple[str, ...] = ()
    destination: Optional[str] = None
    destination_kind: Optional[PartitionMoveTarget] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.destination_kind is not None:
            object.__setattr__(self, "destination_kind", PartitionMoveTarget(self.destination_kind))


@dataclass(frozen=True)
class PartitionSubExchangeRequest(PartitionRequestBase):
    """A request to exchange a subpartition with a table."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_EXCHANGE
    names: Tuple[str, ...] = ()
    target: Tuple[Any, ...] = ()
    validation: Optional[bool] = None


@dataclass(frozen=True)
class PartitionSubCoalesceRequest(PartitionRequestBase):
    """A request to coalesce subpartitions."""

    OPERATION: ClassVar[PartitionOperation] = PartitionOperation.SUB_COALESCE
    count: Optional[int] = None


@dataclass(frozen=True)
class PartitionSuggestionResolution:
    """The resolution layer's structural view of a partition suggestion.

    ``implemented`` is ``False`` when the dialect does not implement
    :class:`the operation's protocol` at all. That is not an
    ``absent`` value: the decision point does not exist for this dialect.
    """

    implemented: bool
    answer: Optional[Any] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution must carry the backend answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("an unimplemented resolution must not carry an answer")


__all__ = [
    "PartitionStrategy",
    "PartitionKeyForm",
    "PartitionOperation",
    "PartitionMoveTarget",
    "PartitionProperty",
    "SuggestionValueState",
    "SuggestionAnswerStatus",
    "PartitionSubpartition",
    "PartitionRequestBase",
    "PartitionBuildRequest",
    "PartitionAddRequest",
    "PartitionDropRequest",
    "PartitionTruncateRequest",
    "PartitionDetachRequest",
    "PartitionAttachRequest",
    "PartitionExchangeRequest",
    "PartitionSplitRequest",
    "PartitionMergeRequest",
    "PartitionCoalesceRequest",
    "PartitionRemovePartitioningRequest",
    "PartitionMoveRequest",
    "PartitionAnalyzeRequest",
    "PartitionCheckRequest",
    "PartitionOptimizeRequest",
    "PartitionRebuildRequest",
    "PartitionRepairRequest",
    "PartitionRetentionRequest",
    "PartitionTableDropRequest",
    "PartitionSubAddRequest",
    "PartitionSubDropRequest",
    "PartitionSubSplitRequest",
    "PartitionSubMergeRequest",
    "PartitionSubMoveRequest",
    "PartitionSubExchangeRequest",
    "PartitionSubCoalesceRequest",
    "PartitionPropertyReport",
    "partition_property_reports",
    "PartitionSuggestionResolution",
]
