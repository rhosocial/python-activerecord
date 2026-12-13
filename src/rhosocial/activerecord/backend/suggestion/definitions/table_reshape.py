# src/rhosocial/activerecord/backend/suggestion/definitions/table_reshape.py
"""Value definitions for the table-reshape suggestion family.

Three protocols share this module because they answer one question from three
angles: how a backend reshapes a table, how it swaps the old and new names, and
how it copies the rows.  The answer is a value, never SQL text and never a
callback; the ActiveRecord layer turns the value into a phase plan and applies
it.  A satisfied value must carry the expressions it claims are executable.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple

from .change_plan import ChangePointFallback
from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState

__all__ = [
    "DataCopyRequest",
    "DataCopyRoute",
    "DataCopySuggestion",
    "DependentsPolicy",
    "IdentityPolicy",
    "NativeRebuildPlan",
    "ReshapeMode",
    "ReshapeProperty",
    "ReshapeRoute",
    "ReshapeStep",
    "ReshapeStepRole",
    "ReshapeStrategy",
    "SwapStrategy",
    "TableReshapeRequest",
    "TableReshapeSuggestion",
    "TableSwapRequest",
    "TableSwapSuggestion",
]


class ReshapeMode(str, Enum):
    """Which table-set operation the request describes."""

    __str__ = str.__str__

    RESHAPE = "reshape"
    SPLIT = "split"
    MERGE = "merge"


class ReshapeStrategy(str, Enum):
    """The caller's preference for the route."""

    __str__ = str.__str__

    AUTO = "auto"
    NATIVE = "native"
    SHADOW = "shadow"


class ReshapeRoute(str, Enum):
    """How the backend answered the reshape."""

    __str__ = str.__str__

    NATIVE = "native"
    SHADOW = "shadow"
    PARTITION_EXCHANGE = "partition_exchange"
    SPLIT_MERGE = "split_merge"


class SwapStrategy(str, Enum):
    """How the backend swaps the old and new table names."""

    __str__ = str.__str__

    ATOMIC_MULTI_RENAME = "atomic_multi_rename"
    TRANSACTIONAL_RENAMES = "transactional_renames"
    SWAP_WITH = "swap_with"
    SEQUENTIAL_WINDOW = "sequential_window"
    NATIVE = "native"
    UNSUPPORTED = "unsupported"


class DataCopyRoute(str, Enum):
    """How the backend moves rows from the source to the target."""

    __str__ = str.__str__

    INSERT_SELECT = "insert_select"
    PARTITION_EXCHANGE = "partition_exchange"
    PARTITION_ATTACH = "partition_attach"
    NATIVE = "native"
    UNSUPPORTED = "unsupported"


class ReshapeStepRole(str, Enum):
    """The phase a reshape step belongs to."""

    __str__ = str.__str__

    CREATE_STAGING = "create_staging"
    COPY = "copy"
    BACKFILL = "backfill"
    VALIDATE = "validate"
    SWAP_BEFORE = "swap_before"
    SWAP_AFTER = "swap_after"
    POST_SWAP = "post_swap"
    CLEANUP = "cleanup"
    ROLLBACK = "rollback"


class DependentsPolicy(str, Enum):
    """What the backend reports about dependent objects."""

    __str__ = str.__str__

    FOLLOW = "follow"
    RECREATE = "recreate"
    BLOCK = "block"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DependentObject:
    """One object that depends on a reshaped table, with what rebuilds it.

    ``kind`` names the object family (``view``, ``trigger``, ...) and
    ``definition`` is the backend expression that recreates it -- for a view,
    the query it selects.  The suggestion stage is offline, so the caller
    supplies the definition; a backend that cannot rebuild this kind must
    refuse instead of claiming to follow it.
    """

    kind: str
    name: str
    definition: Any = None

    def __post_init__(self) -> None:
        _require_non_empty(self.kind, "kind")
        _require_non_empty(self.name, "name")


class IdentityPolicy(str, Enum):
    """How a copy preserves generated keys."""

    __str__ = str.__str__

    PRESERVE = "preserve"
    RESET = "reset"
    SET_IDENTITY_INSERT = "set_identity_insert"
    UNSUPPORTED = "unsupported"


class ReshapeProperty(str, Enum):
    """A property a reshape caller may ask the backend to report."""

    __str__ = str.__str__

    ROUTE = "route"
    NATIVE = "native"
    SWAP = "swap"
    COPY = "copy"
    DEPENDENTS = "dependents"
    VALIDATION = "validation"
    IDENTITY = "identity"


def _require_enum(value: Any, enum_type: Any, label: str) -> None:
    if not isinstance(value, enum_type):
        raise TypeError(f"{label} must be a {enum_type.__name__}")


def _require_tuple(value: Any, label: str) -> None:
    if not isinstance(value, tuple):
        raise TypeError(f"{label} must be a tuple")


def _require_non_empty(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")


def _require_reports(reports: Any) -> None:
    _require_tuple(reports, "property_reports")
    for report in reports:
        if not isinstance(report, SuggestionPropertyReport):
            raise TypeError("property_reports must contain SuggestionPropertyReport values")


def _require_alternatives(alternatives: Any) -> None:
    _require_tuple(alternatives, "alternatives")
    for item in alternatives:
        _require_enum(item, ChangePointFallback, "alternative")


@dataclass(frozen=True)
class ReshapeStep:
    """One ordered step of a reshape plan.

    ``statement`` is the expression the backend supplies for this step.  A
    satisfied reshape answer must supply it for every step it reports; a step
    without one is a reporting placeholder and is not executable.
    """

    role: ReshapeStepRole
    statement: Optional[Any] = None
    target: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.role, ReshapeStepRole, "role")


@dataclass(frozen=True)
class NativeRebuildPlan:
    """The backend's own in-place rewrite route.

    The statements are the backend's; the flags describe what the caller must
    expect: whether the chain joins a transaction, whether it keeps the table
    writable, what lock/space it needs, and how to undo it.
    """

    statements: Tuple[Any, ...] = ()
    atomic: bool = False
    online: bool = False
    locks: str = ""
    space: str = ""
    rollback_statements: Tuple[Any, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        _require_tuple(self.statements, "statements")
        _require_tuple(self.rollback_statements, "rollback_statements")
        if not isinstance(self.atomic, bool) or not isinstance(self.online, bool):
            raise TypeError("atomic and online must be bools")

    @property
    def is_actionable(self) -> bool:
        return bool(self.statements)


@dataclass(frozen=True)
class TableSwapRequest:
    """A request to make one staging table visible under its final name.

    ``table`` is the old table when the final name is the old name (a replace);
    it is ``None`` when the target is a new table name (a split branch or a
    merged target).  A replace needs a backup name; a new-name swap has no old
    table to back up.
    """

    staging_name: str
    final_name: Optional[str] = None
    table: Optional[Any] = None
    backup_name: Optional[str] = None
    require_atomic: bool = True

    def __post_init__(self) -> None:
        _require_non_empty(self.staging_name, "staging_name")
        resolved_name = self.final_name or (
            self.table.name if self.table is not None else ""
        )
        _require_non_empty(resolved_name, "final_name")
        if self.table is None:
            if self.backup_name is not None:
                raise ValueError("a new-name swap has no old table to back up")
        elif not self.backup_name:
            raise ValueError("replacing an existing table needs a backup name")
        if not isinstance(self.require_atomic, bool):
            raise TypeError("require_atomic must be a bool")

    @property
    def resolved_final_name(self) -> str:
        return self.final_name or self.table.name


@dataclass(frozen=True)
class TableSwapSuggestion:
    """The backend's swap answer: the exact statement sequence and its window."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    strategy: SwapStrategy
    atomic: bool = False
    window: str = ""
    steps: Tuple[ReshapeStep, ...] = ()
    statements: Tuple[Any, ...] = ()
    rollback_statements: Tuple[Any, ...] = ()
    reason: str = ""
    alternatives: Tuple[ChangePointFallback, ...] = ()
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _require_enum(self.status, SuggestionAnswerStatus, "status")
        _require_enum(self.state, SuggestionValueState, "state")
        _require_enum(self.strategy, SwapStrategy, "strategy")
        _require_tuple(self.steps, "steps")
        _require_tuple(self.statements, "statements")
        _require_tuple(self.rollback_statements, "rollback_statements")
        _require_reports(self.property_reports)
        _require_alternatives(self.alternatives)
        for step in self.steps:
            if not isinstance(step, ReshapeStep):
                raise TypeError("steps must contain ReshapeStep values")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused swap answer must be absent")
            if self.statements or self.steps or self.rollback_statements:
                raise ValueError("a refused swap answer must not carry a payload")
            if not self.alternatives:
                raise ValueError("a refused swap answer must name an alternative")
            if not self.reason:
                raise ValueError("a refused swap answer must explain the refusal")
        elif self.state is SuggestionValueState.VALUED:
            if not self.statements:
                raise ValueError("a valued swap answer must carry its statement chain")
            if any(step.statement is None for step in self.steps):
                raise ValueError("every reported swap step must carry its statement")
            if self.strategy is SwapStrategy.SEQUENTIAL_WINDOW and not self.window:
                raise ValueError("a sequential-window swap must describe its window")
        elif self.state is SuggestionValueState.ABSORBED:
            raise ValueError("a swap answer is either valued or refused")

    @property
    def is_actionable(self) -> bool:
        return self.state is SuggestionValueState.VALUED and bool(self.statements)


@dataclass(frozen=True)
class DataCopyRequest:
    """The facts a backend needs to answer how rows move.

    ``source_filter`` and ``target_partition`` are opaque declaration values:
    the backend decides how they affect the copy; the request does not spell
    them.
    """

    source: Any
    target: Any
    columns: Tuple[Tuple[str, str], ...] = ()
    chunk_key: Tuple[str, ...] = ()
    batch_size: Optional[int] = None
    order_key: Tuple[str, ...] = ()
    source_filter: Optional[Any] = None
    target_partition: Optional[Any] = None
    online: bool = False
    preserve_identity: bool = False

    def __post_init__(self) -> None:
        if self.source is None or self.target is None:
            raise ValueError("a copy request needs both source and target")
        _require_tuple(self.columns, "columns")
        for pair in self.columns:
            if (
                not isinstance(pair, tuple)
                or len(pair) != 2
                or not all(isinstance(item, str) and item for item in pair)
            ):
                raise TypeError("columns must contain (source, target) name pairs")
        _require_tuple(self.chunk_key, "chunk_key")
        _require_tuple(self.order_key, "order_key")
        if any(not isinstance(item, str) or not item for item in self.chunk_key + self.order_key):
            raise TypeError("chunk_key and order_key must contain non-empty names")
        if self.batch_size is not None and (
            not isinstance(self.batch_size, int) or self.batch_size < 1
        ):
            raise ValueError("batch_size must be a positive int or None")
        if not isinstance(self.online, bool) or not isinstance(self.preserve_identity, bool):
            raise TypeError("online and preserve_identity must be bools")


@dataclass(frozen=True)
class DataCopySuggestion:
    """The backend's copy answer: route, batch limits, identity, validation."""

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    route: DataCopyRoute
    chunk_key: Tuple[str, ...] = ()
    batch_limit: Optional[int] = None
    order_key: Tuple[str, ...] = ()
    #: The backend's own row filter for this copy (a split branch predicate, a
    #: merge source rule).  The ActiveRecord layer ANDs it into each batch's
    #: WHERE clause without reading it; ``None`` means "every source row".
    source_filter: Optional[Any] = None
    identity_policy: IdentityPolicy = IdentityPolicy.PRESERVE
    copy_statements: Tuple[Any, ...] = ()
    post_copy_statements: Tuple[Any, ...] = ()
    validation: Tuple[Any, ...] = ()
    requires_quiesce: bool = False
    requires_data: bool = True
    reason: str = ""
    alternatives: Tuple[ChangePointFallback, ...] = ()
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _require_enum(self.status, SuggestionAnswerStatus, "status")
        _require_enum(self.state, SuggestionValueState, "state")
        _require_enum(self.route, DataCopyRoute, "route")
        _require_enum(self.identity_policy, IdentityPolicy, "identity_policy")
        _require_tuple(self.chunk_key, "chunk_key")
        _require_tuple(self.order_key, "order_key")
        _require_tuple(self.copy_statements, "copy_statements")
        _require_tuple(self.post_copy_statements, "post_copy_statements")
        _require_tuple(self.validation, "validation")
        _require_reports(self.property_reports)
        _require_alternatives(self.alternatives)
        if self.batch_limit is not None and (
            not isinstance(self.batch_limit, int) or self.batch_limit < 1
        ):
            raise ValueError("batch_limit must be a positive int or None")
        if not isinstance(self.requires_quiesce, bool) or not isinstance(
            self.requires_data, bool
        ):
            raise TypeError("requires_quiesce and requires_data must be bools")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused copy answer must be absent")
            if self.copy_statements or self.post_copy_statements:
                raise ValueError("a refused copy answer must not carry statements")
            if not self.alternatives:
                raise ValueError("a refused copy answer must name an alternative")
            if not self.reason:
                raise ValueError("a refused copy answer must explain the refusal")
        elif self.state is SuggestionValueState.VALUED:
            if self.route is DataCopyRoute.UNSUPPORTED:
                raise ValueError("a valued copy answer cannot route to unsupported")
            if self.route is not DataCopyRoute.INSERT_SELECT and not self.copy_statements:
                raise ValueError(
                    "an exchange/attach/native copy must carry its statements"
                )
            if self.route is DataCopyRoute.INSERT_SELECT and not self.chunk_key:
                raise ValueError("an insert-select copy must name a chunk key")
        elif self.state is SuggestionValueState.ABSORBED:
            raise ValueError("a copy answer is either valued or refused")

    @property
    def is_actionable(self) -> bool:
        if self.state is not SuggestionValueState.VALUED:
            return False
        if self.route is DataCopyRoute.INSERT_SELECT:
            return bool(self.chunk_key)
        return bool(self.copy_statements)


@dataclass(frozen=True)
class TableReshapeRequest:
    """The facts-only request for a table reshape.

    The mode fixes the source/target cardinality: one→one for a reshape,
    one→many for a split, many→one for a merge.  ``targets`` are the final
    table names; ``staging_names`` are the shadow names the backend creates
    first.  ``target_declarations`` carries the caller's full ``CREATE TABLE``
    expression per target, so a backend can reconstruct the staging statement
    with exact columns, keys and constraints; an absent declaration means the
    structure is unchanged and the backend may carry it forward.
    """

    mode: ReshapeMode
    sources: Tuple[Any, ...]
    targets: Tuple[Any, ...]
    target_declarations: Tuple[Any, ...] = ()
    target_partition: Optional[Any] = None
    strategy: ReshapeStrategy = ReshapeStrategy.AUTO
    online: bool = False
    staging_names: Tuple[str, ...] = ()
    backup_names: Tuple[str, ...] = ()
    column_mappings: Tuple[Tuple[Tuple[str, str], ...], ...] = ()
    split_rules: Tuple[Any, ...] = ()
    merge_rules: Tuple[Any, ...] = ()
    dependents: Tuple[Any, ...] = ()
    requested: Tuple[ReshapeProperty, ...] = ()

    def __post_init__(self) -> None:
        _require_enum(self.mode, ReshapeMode, "mode")
        _require_enum(self.strategy, ReshapeStrategy, "strategy")
        _require_tuple(self.sources, "sources")
        _require_tuple(self.targets, "targets")
        _require_tuple(self.target_declarations, "target_declarations")
        _require_tuple(self.staging_names, "staging_names")
        _require_tuple(self.backup_names, "backup_names")
        _require_tuple(self.column_mappings, "column_mappings")
        _require_tuple(self.split_rules, "split_rules")
        _require_tuple(self.merge_rules, "merge_rules")
        _require_tuple(self.dependents, "dependents")
        _require_tuple(self.requested, "requested")
        for item in self.requested:
            _require_enum(item, ReshapeProperty, "requested item")
        if not isinstance(self.online, bool):
            raise TypeError("online must be a bool")

        if self.mode is ReshapeMode.RESHAPE:
            if len(self.sources) != 1 or len(self.targets) != 1:
                raise ValueError("a reshape request takes one source and one target")
        elif self.mode is ReshapeMode.SPLIT:
            if len(self.sources) != 1 or len(self.targets) < 2:
                raise ValueError("a split request takes one source and at least two targets")
            if self.split_rules and len(self.split_rules) != len(self.targets):
                raise ValueError("split_rules must match the target count")
        else:
            if len(self.sources) < 2 or len(self.targets) != 1:
                raise ValueError("a merge request takes at least two sources and one target")
            if self.merge_rules and len(self.merge_rules) != len(self.sources):
                raise ValueError("merge_rules must match the source count")

        if self.target_declarations and len(self.target_declarations) != len(self.targets):
            raise ValueError("target_declarations must match the target count")
        if self.staging_names and len(self.staging_names) != len(self.targets):
            raise ValueError("staging_names must match the target count")
        if self.backup_names and len(self.backup_names) != len(self.sources):
            raise ValueError("backup_names must match the source count")
        if self.column_mappings and len(self.column_mappings) != len(self.targets):
            raise ValueError("column_mappings must match the target count")


@dataclass(frozen=True)
class TableReshapeSuggestion:
    """The backend's reshape answer: route, phase payloads, and its limits.

    ``native``, ``swap`` and ``data`` are sub-answers.  A satisfied value must
    carry at least one executable payload; the caller executes the phase steps
    and sub-plans in the order the backend reported.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    mode: ReshapeMode
    route: ReshapeRoute
    native: Optional[NativeRebuildPlan] = None
    swaps: Tuple[TableSwapSuggestion, ...] = ()
    copies: Tuple[DataCopySuggestion, ...] = ()
    steps: Tuple[ReshapeStep, ...] = ()
    statements: Tuple[Any, ...] = ()
    window: str = ""
    rollback_statements: Tuple[Any, ...] = ()
    requires_quiesce: bool = False
    requires_data: bool = False
    dependents_policy: DependentsPolicy = DependentsPolicy.UNKNOWN
    reason: str = ""
    alternatives: Tuple[ChangePointFallback, ...] = ()
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        _require_enum(self.status, SuggestionAnswerStatus, "status")
        _require_enum(self.state, SuggestionValueState, "state")
        _require_enum(self.mode, ReshapeMode, "mode")
        _require_enum(self.route, ReshapeRoute, "route")
        _require_enum(self.dependents_policy, DependentsPolicy, "dependents_policy")
        _require_tuple(self.steps, "steps")
        _require_tuple(self.statements, "statements")
        _require_tuple(self.rollback_statements, "rollback_statements")
        _require_reports(self.property_reports)
        _require_alternatives(self.alternatives)
        for step in self.steps:
            if not isinstance(step, ReshapeStep):
                raise TypeError("steps must contain ReshapeStep values")
        if self.native is not None and not isinstance(self.native, NativeRebuildPlan):
            raise TypeError("native must be a NativeRebuildPlan or None")
        _require_tuple(self.swaps, "swaps")
        _require_tuple(self.copies, "copies")
        for swap in self.swaps:
            if not isinstance(swap, TableSwapSuggestion):
                raise TypeError("swaps must contain TableSwapSuggestion values")
        for copy in self.copies:
            if not isinstance(copy, DataCopySuggestion):
                raise TypeError("copies must contain DataCopySuggestion values")
        if not isinstance(self.requires_quiesce, bool) or not isinstance(
            self.requires_data, bool
        ):
            raise TypeError("requires_quiesce and requires_data must be bools")

        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refused reshape answer must be absent")
            if self.native or self.swaps or self.copies or self.steps or self.statements:
                raise ValueError("a refused reshape answer must not carry a payload")
            if not self.alternatives:
                raise ValueError("a refused reshape answer must name an alternative")
            if not self.reason:
                raise ValueError("a refused reshape answer must explain the refusal")
        elif self.state is SuggestionValueState.VALUED:
            if self.route is ReshapeRoute.NATIVE and not (
                self.native is not None and self.native.is_actionable
            ):
                raise ValueError("a native route must carry an actionable NativeRebuildPlan")
            if self.route in (
                ReshapeRoute.SHADOW,
                ReshapeRoute.PARTITION_EXCHANGE,
                ReshapeRoute.SPLIT_MERGE,
            ) and not (
                self.swaps and all(item.is_actionable for item in self.swaps)
            ):
                raise ValueError("a shadow/partition/split-merge route must carry a swap")
            if self.route in (
                ReshapeRoute.SHADOW,
                ReshapeRoute.PARTITION_EXCHANGE,
                ReshapeRoute.SPLIT_MERGE,
            ) and not (
                self.copies and all(item.is_actionable for item in self.copies)
            ):
                raise ValueError("a shadow/partition/split-merge route must carry a copy")
            if not self.is_actionable:
                raise ValueError("a valued reshape answer must carry an executable payload")
            if any(step.statement is None for step in self.steps):
                raise ValueError("every reported reshape step must carry its statement")
        elif self.state is SuggestionValueState.ABSORBED:
            raise ValueError("a reshape answer is either valued or refused")

    @property
    def is_actionable(self) -> bool:
        if self.state is not SuggestionValueState.VALUED:
            return False
        return bool(
            self.statements
            or (self.native is not None and self.native.is_actionable)
            or any(swap.is_actionable for swap in self.swaps)
            or any(copy.is_actionable for copy in self.copies)
        )

    def reports_cover(self, requested: Tuple[ReshapeProperty, ...]) -> bool:
        reported = {report.name for report in self.property_reports}
        return all(str(item) in reported for item in requested)
