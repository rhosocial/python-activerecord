# src/rhosocial/activerecord/backend/suggestion/definitions/partition.py
"""Value definitions for the eight partition-lifecycle suggestion methods.

All closed vocabularies in this family are enums (rule S16): strategies, key forms,
modes, reported properties, fallback kinds and outcome states. They are ``str``-Enums
so a caller that still passes the historical word keeps working; the enum is the
declared vocabulary, the free string is not.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, Iterable, Optional, Tuple, Union

from ...partition_state import PartitionSuggestionState
from .property import (
    SuggestionPropertyReport as PartitionPropertyReport,
    suggestion_property_reports as partition_property_reports,
)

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
            or (PartitionProperty.STRATEGY, PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS, PartitionProperty.COUNT),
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
            or (PartitionProperty.STRATEGY, PartitionProperty.TABLE,
                PartitionProperty.SOURCE, PartitionProperty.TARGET),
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
            or (PartitionProperty.STRATEGY, PartitionProperty.CUTOFF,
                PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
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
            or (PartitionProperty.TABLE, PartitionProperty.STRATEGY,
                PartitionProperty.COUNT, PartitionProperty.MODE),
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
]
