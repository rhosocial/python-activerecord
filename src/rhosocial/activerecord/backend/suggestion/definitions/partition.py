# src/rhosocial/activerecord/backend/suggestion/definitions/partition.py
"""Value definitions for the eight partition-lifecycle suggestion methods.

All closed vocabularies in this family are enums (rule S16): strategies, key forms,
modes, reported properties, fallback kinds and outcome states. They are ``str``-Enums
so a caller that still passes the historical word keeps working; the enum is the
declared vocabulary, the free string is not.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Optional, Tuple, Union

from ...dialect.partition_capability import PartitionCapability
from ...partition_state import PartitionSuggestionState
from .property import SuggestionPropertyReport as PartitionPropertyReport
from .property import suggestion_property_reports as partition_property_reports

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


class PartitionMode(str, Enum):
    """How a table-wide partitioning change is performed."""

    __str__ = str.__str__

    REMOVE = "remove"
    COALESCE = "coalesce"
    REORGANIZE = "reorganize"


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
    MODE = "mode"
    PARTITIONS = "partitions"
    SUBPARTITION = "subpartition"


class PartitionFallback(str, Enum):
    """A mechanism a refusal can point to; spelling stays with the renderer."""

    __str__ = str.__str__

    REBUILD = "rebuild"
    COALESCE = "coalesce"
    EXCHANGE = "exchange"
    REORGANIZE = "reorganize"
    DETACH_ATTACH = "detach_attach"
    SPLIT = "split"
    MERGE = "merge"
    TABLE_OPTION = "table_option"
    TABLE_DROP = "table_drop"
    CLUSTER_BY = "cluster_by"
    DML = "dml"
    MANUAL_MIGRATION = "manual_migration"
    TTL = "ttl"
    SUPPLY_FIELD = "supply_field"
    ADD_PARTITION = "add_partition"
    TABLE_ALTER = "table_alter"
    SPECIFY_PARTITIONS = "specify_partitions"
    WRITE_SEPARATE_TABLES = "write_separate_tables"
    CREATE_OR_REPLACE = "create_or_replace"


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


@dataclass(frozen=True)
class PartitionRequest:
    """An explicit partition-suggestion request.

    Every input the suggestion may read is a named field, and ``requested`` lists
    the properties the caller wants reported. A caller may narrow ``requested``;
    the intent constructors provide a sensible default per lifecycle verb.
    """

    strategy: PartitionStrategy
    requested: Tuple[PartitionProperty, ...]
    table: Any = None
    keys: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()
    names: Tuple[str, ...] = ()
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    cutoff: Any = None
    count: Optional[int] = None
    mode: Optional[PartitionMode] = None
    partitions: Tuple[Any, ...] = ()
    subpartition: Optional[PartitionSubpartition] = None
    interval: Any = None
    cluster_keys: Tuple[Any, ...] = ()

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
        return cls(
            strategy=strategy,
            requested=requested
            or (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.COUNT,
            ),
            keys=tuple(keys),
            definitions=tuple(definitions),
            count=count,
            subpartition=subpartition,
            interval=interval,
            cluster_keys=tuple(cluster_keys),
            source=source,
        )

    @classmethod
    def for_add(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        definitions: Any = (),
        subpartition: Optional[PartitionSubpartition] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to add or attach a partition.

        ``subpartition`` names the nested partitioning of the child, which is how
        PostgreSQL spells a nested partition (the child carries its own
        ``PARTITION BY``). A caller that wants the answer reported must ask for
        it; the default report set is unchanged.
        """
        return cls(
            strategy=strategy,
            requested=requested or (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
            table=table,
            definitions=tuple(definitions),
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
        """A request to drop or detach partitions."""
        return cls(
            strategy=strategy,
            requested=requested or (PartitionProperty.TABLE, PartitionProperty.NAMES),
            table=table,
            names=tuple(names),
        )

    @classmethod
    def for_split(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to split one partition into replacements."""
        return cls(
            strategy=strategy,
            requested=requested
            or (PartitionProperty.TABLE, PartitionProperty.SOURCE, PartitionProperty.TARGET),
            table=table,
            source=source,
            target=tuple(target),
        )

    @classmethod
    def for_merge(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to merge adjacent partitions."""
        return cls(
            strategy=strategy,
            requested=requested
            or (
                PartitionProperty.STRATEGY,
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
            table=table,
            source=source,
            target=tuple(target),
        )

    @classmethod
    def for_retention(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        definitions: Any = (),
        cutoff: Any = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to retire partitions older than a cutoff."""
        return cls(
            strategy=strategy,
            requested=requested
            or (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.TABLE,
                PartitionProperty.DEFINITIONS,
            ),
            table=table,
            definitions=tuple(definitions),
            cutoff=cutoff,
        )

    @classmethod
    def for_table_alter(
        cls,
        strategy: PartitionStrategy,
        *,
        table: Any = None,
        count: Optional[int] = None,
        mode: Optional[PartitionMode] = None,
        requested: Optional[Tuple[PartitionProperty, ...]] = None,
    ) -> "PartitionRequest":
        """A request to alter the table's partitioning scheme."""
        return cls(
            strategy=strategy,
            requested=requested
            or (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
                PartitionProperty.MODE,
            ),
            table=table,
            count=count,
            mode=mode,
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
        return cls(
            strategy=strategy,
            requested=requested or (PartitionProperty.TABLE,),
            table=table,
        )


@dataclass(frozen=True)
class PartitionBuildSuggestion:
    """Suggested action chain to declare a partitioned table at CREATE time."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionAddSuggestion:
    """Suggested action chain to add/attach a partition to an existing table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionDropSuggestion:
    """Suggested action chain to drop/detach a partition from a table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionRetentionSuggestion:
    """Suggested action chain to retire old partitions (by cutoff)."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionTableDropSuggestion:
    """Suggested action chain to drop the whole partitioned table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionTableAlterSuggestion:
    """Suggested action chain to alter the table's partitioning scheme."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionSplitSuggestion:
    """Suggested action chain to split one partition into two."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionMergeSuggestion:
    """Suggested action chain to merge two adjacent partitions."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionSuggestionOutcome:
    """The consumed result of a partition suggestion, with all states distinct.

    A backend's ``operations`` is ``tuple`` (do this), ``False`` (this backend
    explicitly has no mechanism) or ``None`` (no action needed). Consumers that
    only want the expression list can use :meth:`operations_or_none`, but an
    operator-facing caller must read ``state`` to report "unsupported" rather
    than silently skipping it as "no action". The "no-protocol" state means the
    dialect does not implement the suggestion protocol at all.

    ``alternatives``, ``reason`` and ``property_reports`` are carried through
    from the backend's answer so a refusal can be explained instead of being
    silently dropped.
    """

    state: PartitionSuggestionState
    operations: Tuple["BaseExpression", ...] = ()
    alternatives: Tuple[PartitionFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.state == PartitionSuggestionState.ACTIONS

    def operations_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the expression chain, or ``None`` for every non-action state."""
        return self.operations if self.state == PartitionSuggestionState.ACTIONS else None

    def reports_cover(self, requested: Iterable[PartitionProperty]) -> bool:
        """Whether every requested property has a report in this outcome."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


class ConstraintKind(str, Enum):
    """The shape of one condition on a partition key column.

    The caller layer states what it can see -- an equality, a range, or
    something else -- and never the values, so the dialect answers from
    declaration facts alone (S15).
    """

    __str__ = str.__str__

    EQUALITY = "equality"
    RANGE = "range"
    OTHER = "other"


class PruningVerdict(str, Enum):
    """Whether an operation will use the engine's partitioning.

    ``USED`` means the declared layout does the work. ``NOT_USED`` means it
    does not -- the statement reads every partition. ``UNKNOWN`` is the honest
    answer when the request lacks the facts; it is never reported as ``USED``
    (S15).
    """

    __str__ = str.__str__

    USED = "used"
    NOT_USED = "not-used"
    UNKNOWN = "unknown"


class PartitionPruningFallback(str, Enum):
    """The mechanism kinds a not-used verdict can point at.

    A member names the kind of route the caller can take; the words stay in
    ``reason``.
    """

    __str__ = str.__str__

    #: Supply an equality on a partition key column.
    SUPPLY_EQUALITY = "supply_equality"
    #: Supply a range (a time window) on a partition key column.
    SUPPLY_RANGE = "supply_range"
    #: Address the key column itself, not a function of it and not another column.
    SUPPLY_KEY_COLUMN = "supply_key_column"
    #: The engine manages the layout itself; there is no key to address.
    ENGINE_MANAGED = "engine_managed"


@dataclass(frozen=True)
class PartitionPruningRequest:
    """The facts a dialect needs to answer the pruning question.

    Only declaration facts travel: the partition key columns and the shape of
    the conditions that mention them. No value ever does. The consumer reads
    the partition mode from the capability switches before asking, so the mode
    is not restated here.
    """

    key_columns: Tuple[str, ...] = ()
    #: The declared strategy word, when the model's partition declaration
    #: carries one this vocabulary names (None otherwise -- honest absence,
    #: never a default standing in for a fact the caller does not have).
    strategy: Optional[PartitionStrategy] = None
    subpartition: bool = False
    #: The partition key columns the statement's conditions mention.
    constrained: Tuple[str, ...] = ()
    #: The condition shape per mentioned key column.
    constraint_kinds: Mapping[str, ConstraintKind] = field(
        default_factory=lambda: MappingProxyType({})
    )
    #: Whether the declared table options make the engine refuse an unfiltered
    #: statement (BigQuery's ``require_partition_filter``).
    required_filter: bool = False


@dataclass(frozen=True)
class PartitionPruningSuggestion:
    """Whether the operation will use the partitioning, and what to do if not.

    Efficiency advice (S15): the value names the decision and the route the
    caller can take; it never rewrites the statement and never carries the
    values such a rewrite would need.
    """

    verdict: PruningVerdict
    alternatives: Tuple[PartitionPruningFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        """A verdict must carry what makes it actionable and honest."""
        if self.verdict is PruningVerdict.NOT_USED and not (self.alternatives or self.reason):
            raise ValueError("NOT_USED must name an alternative or a reason")
        if self.verdict is PruningVerdict.UNKNOWN and set(self.alternatives) - {
            PartitionPruningFallback.ENGINE_MANAGED
        }:
            raise ValueError("UNKNOWN may only carry ENGINE_MANAGED")
        if self.verdict is PruningVerdict.USED and self.alternatives:
            raise ValueError("USED carries no alternatives")


#: Reasons for the partition-change states, in operator language. No SQL is
#: stored or rendered: these are descriptions, not statements.
PARTITION_STATE_REASONS = {
    "unsupported": "the backend explicitly reported this partition intent is unsupported",
    "no-action": "the backend reported no action is needed",
    "no-protocol": "the backend does not implement the matching partition suggestion protocol",
    "engine-managed": "the engine manages partitioning itself; there is no partition DDL to target",
    "not-supported": "the backend has no table partitioning",
}


class PartitionChangeState(str, Enum):
    """What a caller is told about one partition lifecycle intent.

    Closed vocabulary (rule S16), and deliberately not
    :class:`PartitionSuggestionState`: that vocabulary names the three states a
    suggestion *value* can carry, while this one names what a caller decided
    after asking -- including the two answers that precede any question.

    A state this vocabulary does not name cannot be passed: the outcome's field
    is typed by it, so a caller comparing states across intents compares members
    of one closed set rather than strings they hope agree.
    """

    __str__ = str.__str__

    #: A concrete chain the caller may execute.
    ACTIONS = "actions"
    #: The backend answered and said nothing needs doing.
    NO_ACTION = "no-action"
    #: The backend answered and refused the intent.
    UNSUPPORTED = "unsupported"
    #: The dialect does not implement the matching protocol: nobody was asked,
    #: so nothing was refused. Belongs to the resolution layer, never to a
    #: suggestion value (SUG-02), and this outcome is a resolution.
    NO_PROTOCOL = "no-protocol"
    #: The engine manages partitioning itself; no partition DDL to address.
    ENGINE_MANAGED = "engine-managed"
    #: The backend has no table partitioning at all.
    NOT_SUPPORTED = "not-supported"


@dataclass(frozen=True)
class PartitionChangeOutcome:
    """Result of planning one partition lifecycle intent.

    ``capability`` is read from the dialect **before** any suggestion is asked.
    When it is ``AUTOMATIC`` or ``UNSUPPORTED`` there is nothing addressable by
    name, so ``operations`` is the sentinel ``False`` and ``state`` names the
    engine-managed / not-supported reason. No backend partition suggestion is
    consulted in those cases, and no DDL is fabricated.

    When the capability is ``NATIVE``, the backend's raw suggestion decides the
    state: ``actions`` (``operations`` is an expression tuple), ``no-action``
    (empty tuple), ``unsupported`` / ``no-protocol`` (``False``).

    The chain is exactly the one a dialect returned through ``\\mathcal{I}``:
    this value holds no expression it did not receive, and it renders none.
    """

    capability: "PartitionCapability"
    operations: Union[Tuple[Any, ...], bool] = False
    state: PartitionChangeState = PartitionChangeState.NOT_SUPPORTED
    intent: str = ""
    reason: str = ""
    #: What the backend offered instead of doing the thing itself -- the routes
    #: a caller can name to an operator. Empty for every state that has nothing
    #: to offer, which is why it is not the reason.
    alternatives: Tuple[Any, ...] = ()

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.state == PartitionChangeState.ACTIONS and bool(self.operations)

    @property
    def is_complete(self) -> bool:
        """True when the intent is fully addressed (or needs no action)."""
        return self.operations is not False

    def report(self) -> str:
        """A text description of the capability, state and applicability."""
        if self.state == PartitionChangeState.ACTIONS and not self.is_actionable:
            detail = "the backend returned an empty chain; nothing to apply."
        elif self.is_actionable:
            detail = f"{len(self.operations)} operation(s) ready to apply."
        elif self.operations is False:
            detail = f"unaddressable; {self.reason}."
        else:
            detail = f"nothing to apply; {self.reason}."
        return (
            f"Partition change '{self.intent}': capability={self.capability}, "
            f"state={self.state}; {detail}"
        )


__all__ = [
    "PartitionStrategy",
    "PartitionKeyForm",
    "PartitionMode",
    "PartitionProperty",
    "PartitionFallback",
    "PartitionSuggestionState",
    "PartitionSubpartition",
    "PartitionRequest",
    "PartitionPropertyReport",
    "partition_property_reports",
    "PartitionSuggestionOutcome",
    "PartitionBuildSuggestion",
    "PartitionAddSuggestion",
    "PartitionDropSuggestion",
    "PartitionRetentionSuggestion",
    "PartitionTableDropSuggestion",
    "PartitionTableAlterSuggestion",
    "PartitionSplitSuggestion",
    "PartitionMergeSuggestion",
    "ConstraintKind",
    "PruningVerdict",
    "PartitionPruningFallback",
    "PartitionPruningRequest",
    "PartitionPruningSuggestion",
    "PARTITION_STATE_REASONS",
    "PartitionChangeState",
    "PartitionChangeOutcome",
]
