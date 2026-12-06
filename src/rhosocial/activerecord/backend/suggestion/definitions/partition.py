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
from typing import TYPE_CHECKING, Any, ClassVar, Iterable, Optional, Tuple

from .property import (
    SuggestionPropertyReport as PartitionPropertyReport,
    suggestion_property_reports as partition_property_reports,
)
from .state import SuggestionAnswerStatus, SuggestionValueState

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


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


class PartitionFallback(str, Enum):
    """A mechanism a refusal can point to; spelling stays with the renderer."""

    __str__ = str.__str__

    REBUILD = "rebuild"
    COALESCE = "coalesce"
    EXCHANGE = "exchange"
    REORGANIZE = "reorganize"
    DETACH_ATTACH = "detach_attach"
    ATTACH = "attach"
    DETACH = "detach"
    SPLIT = "split"
    MERGE = "merge"
    SWITCH = "switch"
    TABLE_OPTION = "table_option"
    TABLE_DROP = "table_drop"
    CLUSTER_BY = "cluster_by"
    DML = "dml"
    MANUAL_MIGRATION = "manual_migration"
    TTL = "ttl"
    SUPPLY_FIELD = "supply_field"
    ADD_PARTITION = "add_partition"
    SPECIFY_PARTITIONS = "specify_partitions"
    WRITE_SEPARATE_TABLES = "write_separate_tables"
    CREATE_OR_REPLACE = "create_or_replace"
    REMOVE_PARTITIONING = "remove_partitioning"
    MOVE = "move"
    TRUNCATE = "truncate"
    ANALYZE = "analyze"
    CHECK = "check"
    OPTIMIZE = "optimize"
    REPAIR = "repair"
    INDEX_REBUILD = "index_rebuild"
    PARTITION_EXPIRATION = "partition_expiration"
    COPY = "copy"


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
#: :attr:`PartitionRequest.PROPERTIES`.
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
}


def _normalise_strategy(strategy: Any) -> Any:
    """Keep a member, accept a word, and keep a clause node as it arrived.

    A member and a word normalise to the member. A ``PARTITION BY`` clause node
    carries its word on ``.word``/``.method``, and an artifact that reads one
    back presents exactly that node -- so it is kept unchanged rather than
    rejected, and a backend reads the word off it the way it always has.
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
    if hasattr(strategy, "word") or hasattr(strategy, "method"):
        return strategy
    try:
        return PartitionStrategy(strategy)
    except ValueError as error:
        raise ValueError(
            f"{strategy!r} is not a partition strategy or a partition clause"
        ) from error


@dataclass(frozen=True)
class PartitionRequest:
    """An explicit partition-maintenance request.

    Every input the suggestion may read is a named field, and ``requested`` lists
    the properties the caller wants reported. ``PROPERTIES`` is the complete
    legal set; a caller may narrow ``requested`` but cannot report an
    undeclared property.
    """

    operation: PartitionOperation
    strategy: PartitionStrategy
    requested: Tuple[PartitionProperty, ...]
    #: Identity and target.
    table: Any = None
    names: Tuple[str, ...] = ()
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    #: Declaration payload for build/add/split/merge/retention.
    keys: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()
    count: Optional[int] = None
    interval: Any = None
    subpartition: Optional[PartitionSubpartition] = None
    cluster_keys: Tuple[Any, ...] = ()
    cutoff: Any = None
    #: Mechanism options; all optional and default to engine behaviour.
    destination: Optional[str] = None
    destination_kind: Optional[PartitionMoveTarget] = None
    validation: Optional[bool] = None
    including_indexes: Optional[bool] = None
    concurrently: bool = False
    finalize: bool = False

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
        object.__setattr__(self, "operation", PartitionOperation(self.operation))
        object.__setattr__(self, "strategy", _normalise_strategy(self.strategy))
        requested = tuple(PartitionProperty(item) for item in self.requested)
        undeclared = [item for item in requested if item not in self.PROPERTIES]
        if undeclared:
            raise ValueError(
                "partition request asked for undeclared properties: "
                + ", ".join(str(item) for item in undeclared)
            )
        object.__setattr__(self, "requested", requested)
        for name in ("names", "target", "keys", "definitions", "cluster_keys"):
            value = getattr(self, name)
            if value is None:
                object.__setattr__(self, name, ())
            elif isinstance(value, tuple):
                continue
            elif isinstance(value, str):
                # A bare word is one item, not a sequence of characters: a
                # table name or a partition name must not explode.
                object.__setattr__(self, name, (value,))
            elif isinstance(value, (list, set, frozenset)):
                object.__setattr__(self, name, tuple(value))
            else:
                object.__setattr__(self, name, (value,))
        if self.destination_kind is not None:
            object.__setattr__(
                self, "destination_kind", PartitionMoveTarget(self.destination_kind)
            )

    @classmethod
    def _make(
        cls,
        operation: PartitionOperation,
        strategy: PartitionStrategy,
        requested: Optional[Tuple[PartitionProperty, ...]],
        **fields: Any,
    ) -> "PartitionRequest":
        return cls(
            operation=operation,
            strategy=strategy,
            requested=requested or _DEFAULT_REQUESTED[operation],
            **fields,
        )

    @classmethod
    def for_build(
        cls,
        strategy: PartitionStrategy,
        *,
        keys: Any = (),
        definitions: Any = (),
        count: Optional[int] = None,
        subpartition: Optional[PartitionSubpartition] = None,
        interval: Any = None,
        cluster_keys: Any = (),
        source: Optional[str] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to declare a partitioned table at CREATE time."""
        return cls._make(
            PartitionOperation.BUILD,
            strategy,
            requested,
            keys=keys,
            definitions=definitions,
            count=count,
            subpartition=subpartition,
            interval=interval,
            cluster_keys=cluster_keys,
            source=source,
        )

    @classmethod
    def for_add(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        definitions: Any = (),
        source: Optional[str] = None,
        target: Any = (),
        subpartition: Optional[PartitionSubpartition] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to add one partition to an existing table.

        ``target`` names the replacement definitions for the in-place
        (reorganization) variant of the add; ``source`` names the partition
        being reorganized.
        """
        return cls._make(
            PartitionOperation.ADD,
            strategy,
            requested,
            table=table,
            names=names,
            definitions=definitions,
            source=source,
            target=target,
            subpartition=subpartition,
        )

    @classmethod
    def for_drop(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to drop partitions and their data."""
        return cls._make(
            PartitionOperation.DROP,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_truncate(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to empty partitions while keeping their definitions."""
        return cls._make(
            PartitionOperation.TRUNCATE,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_detach(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        target: Any = (),
        concurrently: bool = False,
        finalize: bool = False,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to detach a partition into a standalone table."""
        return cls._make(
            PartitionOperation.DETACH,
            strategy,
            requested,
            table=table,
            names=names,
            target=target,
            concurrently=concurrently,
            finalize=finalize,
        )

    @classmethod
    def for_attach(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        definitions: Any = (),
        target: Any = (),
        source: Optional[str] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to attach a standalone table as a partition."""
        return cls._make(
            PartitionOperation.ATTACH,
            strategy,
            requested,
            table=table,
            names=names,
            definitions=definitions,
            target=target,
            source=source,
        )

    @classmethod
    def for_exchange(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        target: Any = (),
        validation: Optional[bool] = None,
        including_indexes: Optional[bool] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to exchange a partition's data with a standalone table."""
        return cls._make(
            PartitionOperation.EXCHANGE,
            strategy,
            requested,
            table=table,
            names=names,
            target=target,
            validation=validation,
            including_indexes=including_indexes,
        )

    @classmethod
    def for_split(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        definitions: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to split one partition into replacements."""
        return cls._make(
            PartitionOperation.SPLIT,
            strategy,
            requested,
            table=table,
            source=source,
            target=target,
            definitions=definitions,
        )

    @classmethod
    def for_merge(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        names: Any = (),
        count: Optional[int] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to merge adjacent partitions into one."""
        return cls._make(
            PartitionOperation.MERGE,
            strategy,
            requested,
            table=table,
            source=source,
            target=target,
            names=names,
            count=count,
        )

    @classmethod
    def for_coalesce(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        count: Optional[int] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to reduce the number of HASH/KEY partitions."""
        return cls._make(
            PartitionOperation.COALESCE,
            strategy,
            requested,
            table=table,
            count=count,
        )

    @classmethod
    def for_remove_partitioning(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to remove partitioning in place, keeping the table."""
        return cls._make(
            PartitionOperation.REMOVE_PARTITIONING,
            strategy,
            requested,
            table=table,
        )

    @classmethod
    def for_move(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        destination: Optional[str] = None,
        destination_kind: Optional[PartitionMoveTarget] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to move a partition's storage to another destination."""
        return cls._make(
            PartitionOperation.MOVE,
            strategy,
            requested,
            table=table,
            names=names,
            destination=destination,
            destination_kind=destination_kind,
        )

    @classmethod
    def for_analyze(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to refresh statistics for partitions."""
        return cls._make(
            PartitionOperation.ANALYZE,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_check(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to check partition data/index consistency."""
        return cls._make(
            PartitionOperation.CHECK,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_optimize(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to reclaim or compact partition storage."""
        return cls._make(
            PartitionOperation.OPTIMIZE,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_rebuild(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to rebuild partition storage."""
        return cls._make(
            PartitionOperation.REBUILD,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_repair(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to repair a partition."""
        return cls._make(
            PartitionOperation.REPAIR,
            strategy,
            requested,
            table=table,
            names=names,
        )

    @classmethod
    def for_retention(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        definitions: Any = (),
        names: Any = (),
        cutoff: Any = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to retire partitions older than a cutoff."""
        return cls._make(
            PartitionOperation.RETENTION,
            strategy,
            requested,
            table=table,
            definitions=definitions,
            names=names,
            cutoff=cutoff,
        )

    @classmethod
    def for_table_drop(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to drop the whole partitioned table."""
        return cls._make(
            PartitionOperation.TABLE_DROP,
            strategy,
            requested,
            table=table,
        )


@dataclass(frozen=True)
class PartitionMaintenanceSuggestion:
    """The one answer a dialect returns for a partition-maintenance request.

    ``status`` says whether the point was answered or refused; ``state`` says
    what the value carries. ``refused`` is never a state: a refusal is an
    ``absent`` value with at least one alternative and a human-readable reason.
    """

    operation: PartitionOperation
    status: SuggestionAnswerStatus
    state: SuggestionValueState
    operations: Tuple["BaseExpression", ...] = ()
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        """Normalise the closed vocabularies and enforce the value invariants."""
        object.__setattr__(self, "operation", PartitionOperation(self.operation))
        object.__setattr__(self, "status", SuggestionAnswerStatus(self.status))
        object.__setattr__(self, "state", SuggestionValueState(self.state))
        object.__setattr__(
            self,
            "alternatives",
            tuple(PartitionFallback(item) for item in self.alternatives),
        )

        operations = self.operations
        if operations is None:
            operations = ()
        elif not isinstance(operations, (list, tuple)):
            operations = (operations,)
        else:
            operations = tuple(operations)
        object.__setattr__(self, "operations", operations)

        # Answer-level invariants come first: a refused suggestion is a distinct
        # promise (absent + fallback + reason) and its violations should not be
        # reported as a value-shape problem.
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused suggestion must be absent")
            if not self.alternatives:
                raise ValueError("a refused suggestion must name at least one alternative")
            if not self.reason:
                raise ValueError("a refused suggestion must explain itself")

        if self.state is SuggestionValueState.VALUED and not operations:
            raise ValueError("a valued suggestion must carry at least one operation")
        if self.state is not SuggestionValueState.VALUED and operations:
            raise ValueError(
                f"a {self.state.value} suggestion must not carry operations"
            )

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.state is SuggestionValueState.VALUED

    def operations_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the expression chain, or ``None`` for every non-valued state."""
        return self.operations if self.is_actionable else None

    def reports_cover(self, requested: Iterable[PartitionProperty]) -> bool:
        """Whether every requested property has a report in this answer."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


@dataclass(frozen=True)
class PartitionSuggestionResolution:
    """The resolution layer's structural view of a partition suggestion.

    ``implemented`` is ``False`` when the dialect does not implement
    :class:`PartitionMaintenanceSuggestionSupport` at all. That is not an
    ``absent`` value: the decision point does not exist for this dialect.
    """

    implemented: bool
    answer: Optional[PartitionMaintenanceSuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution must carry the backend answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("an unimplemented resolution must not carry an answer")


def partition_valued(
    request: PartitionRequest,
    operations: Iterable[Any],
    *,
    honoured: Optional[Iterable[PartitionProperty]] = None,
    reason: str = "",
    reasons: Optional[dict] = None,
) -> PartitionMaintenanceSuggestion:
    """Build a ``satisfied`` + ``valued`` answer with per-property reports."""
    requested = tuple(request.requested)
    used = requested if honoured is None else tuple(honoured)
    reports = partition_property_reports(requested, used, reasons)
    return PartitionMaintenanceSuggestion(
        operation=request.operation,
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        operations=tuple(operations),
        reason=reason,
        property_reports=reports,
    )


def partition_no_action(
    request: PartitionRequest,
    reason: str = "",
    *,
    honoured: Optional[Iterable[PartitionProperty]] = None,
    reasons: Optional[dict] = None,
) -> PartitionMaintenanceSuggestion:
    """Build a ``satisfied`` + ``absent`` answer: nothing needs appending.

    ``honoured`` names the properties the dialect did satisfy even though no
    expression came out of them -- a well-formed request whose answer is
    "nothing to do" honours every property it was asked about.
    """
    used = () if honoured is None else tuple(honoured)
    reports = partition_property_reports(
        request.requested,
        used,
        reasons if reasons is not None else {item: reason for item in request.requested},
    )
    return PartitionMaintenanceSuggestion(
        operation=request.operation,
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.ABSENT,
        reason=reason,
        property_reports=reports,
    )


def partition_absorbed(
    request: PartitionRequest, reason: str
) -> PartitionMaintenanceSuggestion:
    """Build a ``satisfied`` + ``absorbed`` answer: the engine does the work."""
    reports = partition_property_reports(
        request.requested, request.requested, {item: reason for item in request.requested}
    )
    return PartitionMaintenanceSuggestion(
        operation=request.operation,
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.ABSORBED,
        reason=reason,
        property_reports=reports,
    )


def partition_refusal(
    request: PartitionRequest,
    reason: str,
    alternatives: Iterable[PartitionFallback] = (),
    *,
    honoured: Optional[Iterable[PartitionProperty]] = None,
    reasons: Optional[dict] = None,
) -> PartitionMaintenanceSuggestion:
    """Build a ``refused`` + ``absent`` answer with a fallback and a reason.

    A refusal must tell the caller what to do instead; ``MANUAL_MIGRATION`` is
    the conservative default when the backend has no more specific mechanism.
    ``honoured`` and ``reasons`` keep the per-property reports precise: a
    refusal still reports which requested properties it could have honoured,
    and why the rest it could not.
    """
    fallbacks = tuple(alternatives) or (PartitionFallback.MANUAL_MIGRATION,)
    used = () if honoured is None else tuple(honoured)
    reports = partition_property_reports(
        request.requested,
        used,
        reasons if reasons is not None else {item: reason for item in request.requested},
    )
    return PartitionMaintenanceSuggestion(
        operation=request.operation,
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        alternatives=fallbacks,
        reason=reason,
        property_reports=reports,
    )


__all__ = [
    "PartitionStrategy",
    "PartitionKeyForm",
    "PartitionOperation",
    "PartitionMoveTarget",
    "PartitionProperty",
    "PartitionFallback",
    "SuggestionValueState",
    "SuggestionAnswerStatus",
    "PartitionSubpartition",
    "PartitionRequest",
    "PartitionPropertyReport",
    "partition_property_reports",
    "PartitionMaintenanceSuggestion",
    "PartitionSuggestionResolution",
    "partition_valued",
    "partition_no_action",
    "partition_absorbed",
    "partition_refusal",
]
