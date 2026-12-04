# src/rhosocial/activerecord/backend/suggestion/definitions/partition.py
"""Value definitions for the eight partition-lifecycle suggestion methods."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Optional, Tuple, Union

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression


@dataclass(frozen=True)
class PartitionPropertyReport:
    """One requested property and whether the suggestion honours it.

    Only properties the caller actually requested should be reported; a
    property that was never asked for is not a refusal.
    """

    name: str
    honoured: bool
    reason: str = ""


def partition_property_reports(
    requested: Iterable[str],
    honoured: Iterable[str],
    reasons: Optional[Mapping[str, str]] = None,
) -> Tuple[PartitionPropertyReport, ...]:
    """Build one report per requested property, in request order.

    Duplicates are collapsed and unrequested properties are never reported, so
    a refusal cannot invent a property the caller never asked about. The
    coverage property is structural: every entry in ``requested`` yields a
    report, which is what a ``reportsCover`` check requires.
    """
    honoured_names = set(honoured)
    reason_map = reasons or {}
    return tuple(
        PartitionPropertyReport(
            name=name,
            honoured=name in honoured_names,
            reason="" if name in honoured_names else reason_map.get(name, ""),
        )
        for name in dict.fromkeys(requested)
    )


@dataclass(frozen=True)
class PartitionRequest:
    """An explicit partition-suggestion request.

    Replaces the old ``(strategy, plan)`` pair: every input the suggestion may
    read is a named field, and ``requested`` lists the properties the caller
    wants reported. A caller may narrow ``requested``; the intent constructors
    provide a sensible default per lifecycle verb.
    """

    strategy: Any
    requested: Tuple[str, ...]
    table: Any = None
    keys: Tuple[Any, ...] = ()
    definitions: Tuple[Any, ...] = ()
    names: Tuple[str, ...] = ()
    source: Optional[str] = None
    target: Tuple[Any, ...] = ()
    cutoff: Any = None
    count: Optional[int] = None
    mode: Optional[str] = None
    partitions: Tuple[Any, ...] = ()

    @classmethod
    def for_build(
        cls,
        strategy: Any,
        *,
        keys: Any = (),
        definitions: Any = (),
        count: Optional[int] = None,
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to declare a partitioned table at CREATE time."""
        return cls(
            strategy=strategy,
            requested=requested or ("strategy", "keys", "definitions", "count"),
            keys=tuple(keys),
            definitions=tuple(definitions),
            count=count,
        )

    @classmethod
    def for_add(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        definitions: Any = (),
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to add or attach a partition."""
        return cls(
            strategy=strategy,
            requested=requested or ("table", "definitions"),
            table=table,
            definitions=tuple(definitions),
        )

    @classmethod
    def for_drop(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        names: Any = (),
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to drop or detach partitions."""
        return cls(
            strategy=strategy,
            requested=requested or ("table", "names"),
            table=table,
            names=tuple(names),
        )

    @classmethod
    def for_split(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to split one partition into replacements."""
        return cls(
            strategy=strategy,
            requested=requested or ("table", "source", "target"),
            table=table,
            source=source,
            target=tuple(target),
        )

    @classmethod
    def for_merge(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        source: Optional[str] = None,
        target: Any = (),
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to merge adjacent partitions."""
        return cls(
            strategy=strategy,
            requested=requested or ("strategy", "table", "source", "target"),
            table=table,
            source=source,
            target=tuple(target),
        )

    @classmethod
    def for_retention(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        definitions: Any = (),
        cutoff: Any = None,
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to retire partitions older than a cutoff."""
        return cls(
            strategy=strategy,
            requested=requested or ("strategy", "cutoff", "table", "definitions"),
            table=table,
            definitions=tuple(definitions),
            cutoff=cutoff,
        )

    @classmethod
    def for_table_alter(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        count: Optional[int] = None,
        mode: Optional[str] = None,
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to alter the table's partitioning scheme."""
        return cls(
            strategy=strategy,
            requested=requested or ("table", "strategy", "count", "mode"),
            table=table,
            count=count,
            mode=mode,
        )

    @classmethod
    def for_table_drop(
        cls,
        strategy: Any,
        *,
        table: Any = None,
        requested: Optional[Tuple[str, ...]] = None,
    ) -> "PartitionRequest":
        """A request to drop the whole partitioned table."""
        return cls(
            strategy=strategy,
            requested=requested or ("table",),
            table=table,
        )


@dataclass(frozen=True)
class PartitionBuildSuggestion:
    """Suggested action chain to declare a partitioned table at CREATE time."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionAddSuggestion:
    """Suggested action chain to add/attach a partition to an existing table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionDropSuggestion:
    """Suggested action chain to drop/detach a partition from a table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionRetentionSuggestion:
    """Suggested action chain to retire old partitions (by cutoff)."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionTableDropSuggestion:
    """Suggested action chain to drop the whole partitioned table."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionTableAlterSuggestion:
    """Suggested action chain to alter the table's partitioning scheme."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionSplitSuggestion:
    """Suggested action chain to split one partition into two."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionMergeSuggestion:
    """Suggested action chain to merge two adjacent partitions."""

    operations: Union[Tuple["BaseExpression", ...], bool, None] = None
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()


@dataclass(frozen=True)
class PartitionSuggestionOutcome:
    """The consumed result of a partition suggestion, with all three states kept distinct.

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

    # One of: "actions", "unsupported", "no-action", "no-protocol".
    state: str
    operations: Tuple["BaseExpression", ...] = ()
    alternatives: Tuple[str, ...] = ()
    reason: str = ""
    property_reports: Tuple[PartitionPropertyReport, ...] = ()

    @property
    def is_actionable(self) -> bool:
        """True only when there is a concrete expression chain to apply."""
        return self.state == "actions"

    def operations_or_none(self) -> Tuple["BaseExpression", ...] | None:
        """Return the expression chain, or ``None`` for every non-action state.

        Kept for callers that only need "something to apply or not" and want
        the historical ``None``-means-skip behaviour.
        """
        return self.operations if self.state == "actions" else None

    def reports_cover(self, requested: Iterable[str]) -> bool:
        """Whether every requested property has a report in this outcome."""
        reported = {report.name for report in self.property_reports}
        return all(name in reported for name in requested)


__all__ = [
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
