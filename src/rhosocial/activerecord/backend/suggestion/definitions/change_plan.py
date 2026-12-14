# src/rhosocial/activerecord/backend/suggestion/definitions/change_plan.py
"""Requests and answers for the four multi-step migration change points.

These are the decision points an A-side planner cannot resolve on its own:
column reorder, table constraint change, table index change and partition
scheme change. Each family has exactly one request class, one protocol, one
method and one answer class:

* a request carries facts only -- table name, old/new declarations, live typed
  projections -- and never an answer field (``operations``, ``alternatives``,
  ``reason``, ``property_reports``, ``status``, ``state``);
* an answer carries the ordered operation chain and the status/state
  vocabulary shared with every other suggestion family;
* a structural skip (no protocol) is a ``ChangePointSuggestionResolution``
  with ``implemented=False`` -- never an ``absent`` answer.

The ``requested`` tuple is a subset of the family's ``PROPERTIES`` and drives
``property_reports``; an empty tuple becomes the family's declared defaults.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, ClassVar, Mapping, Optional, Tuple, Union

from .property import SuggestionPropertyReport, suggestion_property_reports
from .state import SuggestionAnswerStatus, SuggestionValueState


class ChangePointProperty(str, Enum):
    """One fact a change-point request can carry and a report can name."""

    __str__ = str.__str__

    TABLE_NAME = "table_name"
    OLD_FIELDS = "old_fields"
    NEW_FIELDS = "new_fields"
    OLD_CONSTRAINTS = "old_constraints"
    NEW_CONSTRAINTS = "new_constraints"
    OLD_CONSTRAINT_DECLARATIONS = "old_constraint_declarations"
    NEW_CONSTRAINT_DECLARATIONS = "new_constraint_declarations"
    OLD_INDEXES = "old_indexes"
    NEW_INDEXES = "new_indexes"
    OLD_INDEX_DECLARATIONS = "old_index_declarations"
    NEW_INDEX_DECLARATIONS = "new_index_declarations"
    OLD_PARTITION = "old_partition"
    NEW_PARTITION = "new_partition"
    OLD_PARTITION_DECLARATION = "old_partition_declaration"
    NEW_PARTITION_DECLARATION = "new_partition_declaration"


class ChangePointFallback(str, Enum):
    """The mechanism kinds a change-point refusal can point at.

    ``alternatives`` names what the caller can do instead, never how it is
    spelled: the words stay in ``reason``.
    """

    __str__ = str.__str__

    #: Take the change outside this statement (a migration step, its own
    #: statement, a named object addressed directly).
    MIGRATION = "migration"
    SEPARATE_STATEMENT = "separate_statement"
    #: Rebuild the object with the target shape.
    REBUILD = "rebuild"
    #: The request is missing a named fact (table name, constraint name, ...).
    SUPPLY_FIELD = "supply_field"
    #: Supply the declaration the change point could not resolve on its own.
    SUPPLY_DECLARATION = "supply_declaration"
    #: The engine offers a different clause for the same intent.
    OTHER_CLAUSE = "other_clause"
    #: An explicitly authorised plan is required before the change is taken.
    AUTHORISED_PLAN = "authorised_plan"


def _normalise_requested(requested, properties: Tuple[ChangePointProperty, ...]):
    normalised = tuple(
        ChangePointProperty(item) if isinstance(item, str) else item for item in requested
    )
    unknown = [item for item in normalised if item not in properties]
    if unknown:
        raise ValueError(
            f"properties {unknown!r} are not declared by this request; "
            f"it knows {list(properties)!r}"
        )
    return normalised


def change_point_reports(
    requested,
    honoured=(),
    reasons=None,
) -> Tuple[SuggestionPropertyReport, ...]:
    """One report per requested change-point property, in request order."""
    honoured_names = {
        item.value if isinstance(item, ChangePointProperty) else str(item)
        for item in honoured
    }
    reason_map = {
        key.value if isinstance(key, ChangePointProperty) else str(key): text
        for key, text in (reasons or {}).items()
    }
    return suggestion_property_reports(
        [item.value if isinstance(item, ChangePointProperty) else str(item) for item in requested],
        honoured_names,
        reason_map,
    )


@dataclass(frozen=True)
class ChangePointRequestBase:
    """The facts shared by the four change-point requests."""

    table_name: str = ""
    requested: Tuple[ChangePointProperty, ...] = ()
    LABEL: ClassVar[str] = ""
    PROPERTIES: ClassVar[Tuple[ChangePointProperty, ...]] = ()
    _DEFAULT_REQUESTED: ClassVar[Tuple[ChangePointProperty, ...]] = ()

    def __post_init__(self) -> None:
        properties = _normalise_requested(self.requested, self.PROPERTIES)
        object.__setattr__(
            self, "requested", properties or self._DEFAULT_REQUESTED
        )

    @property
    def label(self) -> str:
        """The family's label, as a read-only projection of ``LABEL``."""
        return self.LABEL


@dataclass(frozen=True)
class ColumnReorderRequest(ChangePointRequestBase):
    """Decision point: a table's column order changed between declarations."""

    LABEL = "column_reorder"
    PROPERTIES = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_FIELDS,
        ChangePointProperty.NEW_FIELDS,
    )
    _DEFAULT_REQUESTED = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_FIELDS,
        ChangePointProperty.NEW_FIELDS,
    )

    old_order: Tuple[str, ...] = ()
    new_order: Tuple[str, ...] = ()
    reordered_columns: Tuple[str, ...] = ()
    # Live typed column declarations keyed by column name. A backend that can
    # reorder non-destructively needs the whole column specification.
    old_fields: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )
    new_fields: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True)
class TableConstraintChangeRequest(ChangePointRequestBase):
    """Decision point: a table's constraints changed between declarations."""

    LABEL = "table_constraint_change"
    PROPERTIES = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_CONSTRAINTS,
        ChangePointProperty.NEW_CONSTRAINTS,
        ChangePointProperty.OLD_CONSTRAINT_DECLARATIONS,
        ChangePointProperty.NEW_CONSTRAINT_DECLARATIONS,
    )
    _DEFAULT_REQUESTED = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_CONSTRAINTS,
        ChangePointProperty.NEW_CONSTRAINTS,
    )

    old_constraints: Tuple[Any, ...] = ()
    new_constraints: Tuple[Any, ...] = ()
    old_constraint_declarations: Tuple[Any, ...] = ()
    new_constraint_declarations: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class TableIndexChangeRequest(ChangePointRequestBase):
    """Decision point: a table's indexes changed between declarations."""

    LABEL = "table_index_change"
    PROPERTIES = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_INDEXES,
        ChangePointProperty.NEW_INDEXES,
        ChangePointProperty.OLD_INDEX_DECLARATIONS,
        ChangePointProperty.NEW_INDEX_DECLARATIONS,
    )
    _DEFAULT_REQUESTED = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_INDEXES,
        ChangePointProperty.NEW_INDEXES,
    )

    old_indexes: Tuple[Any, ...] = ()
    new_indexes: Tuple[Any, ...] = ()
    old_index_declarations: Tuple[Any, ...] = ()
    new_index_declarations: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class PartitionSchemeChangeRequest(ChangePointRequestBase):
    """Decision point: a table's partitioning scheme changed."""

    LABEL = "partition_scheme_change"
    PROPERTIES = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_PARTITION,
        ChangePointProperty.NEW_PARTITION,
        ChangePointProperty.OLD_PARTITION_DECLARATION,
        ChangePointProperty.NEW_PARTITION_DECLARATION,
    )
    _DEFAULT_REQUESTED = (
        ChangePointProperty.TABLE_NAME,
        ChangePointProperty.OLD_PARTITION,
        ChangePointProperty.NEW_PARTITION,
    )

    old_partition: Any = None
    new_partition: Any = None
    # The live ``table_partition()`` value, kept as returned.
    old_partition_declaration: Any = None
    new_partition_declaration: Any = None


@dataclass(frozen=True)
class ChangePointAnswerBase:
    """The answer shared by the four change-point families.

    Invariants, enforced here:

    * ``valued`` <=> ``operations`` is non-empty;
    * ``satisfied/absent`` and ``absorbed`` carry no operations;
    * ``refused`` => ``absent``, no operations, non-empty
      ``ChangePointFallback`` alternatives and a reason.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    operations: Tuple[Any, ...] = ()
    alternatives: Tuple[ChangePointFallback, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.operations, tuple):
            raise TypeError(
                f"operations must be a tuple of expressions, got {type(self.operations).__name__}"
            )
        for alternative in self.alternatives:
            if not isinstance(alternative, ChangePointFallback):
                raise ValueError(
                    f"alternatives must be ChangePointFallback members, got {alternative!r}"
                )
        if len(set(self.alternatives)) != len(self.alternatives):
            raise ValueError("alternatives must not repeat")
        operations = bool(self.operations)
        valued = self.state is SuggestionValueState.VALUED
        if valued != operations:
            raise ValueError(
                "a valued answer carries an operation chain and a chain is valued: "
                f"got state={self.state!r}, operations={self.operations!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if self.status is SuggestionAnswerStatus.SATISFIED and valued and self.alternatives:
            raise ValueError("a satisfied answer carries no alternatives")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.operations:
                raise ValueError("a refusal carries no operations")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")

    @property
    def is_actionable(self) -> bool:
        """Whether the answer carries an executable chain."""
        return self.state is SuggestionValueState.VALUED

    def operations_or_none(self) -> Optional[Tuple[Any, ...]]:
        """The chain, or ``None`` when there is no action."""
        return self.operations or None

    def reports_cover(self, requested) -> bool:
        """Whether every requested property has a report (and no other)."""
        names = {report.name for report in self.property_reports}
        wanted = {
            item.value if isinstance(item, ChangePointProperty) else str(item)
            for item in requested
        }
        return names == wanted


@dataclass(frozen=True)
class ColumnReorderSuggestion(ChangePointAnswerBase):
    """Answer for :class:`ColumnReorderRequest`."""


@dataclass(frozen=True)
class TableConstraintChangeSuggestion(ChangePointAnswerBase):
    """Answer for :class:`TableConstraintChangeRequest`."""


@dataclass(frozen=True)
class TableIndexChangeSuggestion(ChangePointAnswerBase):
    """Answer for :class:`TableIndexChangeRequest`."""


@dataclass(frozen=True)
class PartitionSchemeChangeSuggestion(ChangePointAnswerBase):
    """Answer for :class:`PartitionSchemeChangeRequest`."""


SuggestionPoint = Union[
    ColumnReorderRequest,
    TableConstraintChangeRequest,
    TableIndexChangeRequest,
    PartitionSchemeChangeRequest,
]


@dataclass(frozen=True)
class ChangePointSuggestionResolution:
    """Whether a dialect has the change-point protocol, and its answer.

    ``implemented=True`` <=> ``answer`` is the family's answer class;
    ``implemented=False`` carries no answer. This is the only expression of a
    structural skip.
    """

    implemented: bool
    answer: Optional[ChangePointAnswerBase] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


__all__ = [
    "ChangePointAnswerBase",
    "ChangePointFallback",
    "ChangePointProperty",
    "ChangePointRequestBase",
    "ChangePointSuggestionResolution",
    "change_point_reports",
    "ColumnReorderRequest",
    "ColumnReorderSuggestion",
    "PartitionSchemeChangeRequest",
    "PartitionSchemeChangeSuggestion",
    "SuggestionPoint",
    "TableConstraintChangeRequest",
    "TableConstraintChangeSuggestion",
    "TableIndexChangeRequest",
    "TableIndexChangeSuggestion",
]
