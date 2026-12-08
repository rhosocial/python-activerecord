# src/rhosocial/activerecord/base/partition.py
"""Compose a model's partition facts with a dialect's partition answer.

This is the ActiveRecord-side composition point for the partition family: the
model declares facts (key columns, a ``table_partition()`` specification), the
dialect answers capability and suggestion, and this service joins the two. It
never imports a concrete backend -- only ``backend.suggestion``, the dialect
protocols and the public introspection API are touched.

The outcome vocabulary keeps four situations apart:

* ``not-applicable`` -- the dialect has no partition DDL to target
  (engine-managed storage, or no partitioning at all). No suggestion is called.
* ``not-implemented`` -- the dialect is capable but does not implement the
  operation's own protocol. A structural skip, never an ``absent`` value.
* ``refused`` -- the backend answered a request it could not satisfy, naming
  alternatives and per-property reports.
* ``absent`` / ``valued`` / ``absorbed`` -- the backend's own value state.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any, Optional, Tuple, TYPE_CHECKING

from ..backend.dialect.exceptions import UnsupportedFeatureError
from ..backend.dialect.partition_capability import PartitionCapability
from ..backend.expression.bases import BaseExpression
from ..backend.expression.column_types import Column
from ..backend.expression.objects import Table
from ..backend.expression.statements import PartitionClause
from ..backend.suggestion.definitions import (
    PartitionOperation,
    PartitionRequest,
    PartitionStrategy,
    SuggestionValueState,
)
from ..backend.suggestion.protocols import PartitionSchemeChangeSuggestionSupport

if TYPE_CHECKING:  # pragma: no cover
    from ..backend.introspection.types import PartitionState

__all__ = ["PartitionService", "PartitionServiceOutcome"]

#: Live introspection scheme words that name a suggestion strategy. A scheme
#: the vocabulary does not name (``composite``) maps to nothing: the caller
#: falls back to a neutral request value rather than inventing a strategy.
_SCHEME_STRATEGIES = {
    "range": PartitionStrategy.RANGE,
    "list": PartitionStrategy.LIST,
    "hash": PartitionStrategy.HASH,
    "key": PartitionStrategy.KEY,
    "interval": PartitionStrategy.INTERVAL,
    "expression": PartitionStrategy.EXPRESSION,
}


def _first_clause(declaration: Any) -> Any:
    """The first declared partition clause, or ``None``.

    ``table_partition()`` may answer one clause or a sequence; every consumer
    of the declaration wants the same single value, so the normalisation lives
    here once.
    """
    if isinstance(declaration, (list, tuple)):
        return declaration[0] if declaration else None
    return declaration


def _answer_state(answer: Any) -> Optional[SuggestionValueState]:
    """The value state of either answer shape, or ``None`` without an answer.

    Maintenance answers carry a ``SuggestionValueState`` directly. A
    scheme-change point is a frozen decision object instead: its ``state`` is a
    plain tri-state word (``actions``/``unaddressable``/``absent``) and its
    ``operations`` field is the answer -- a sequence is a suggested chain,
    ``False`` an explicit refusal and ``None`` no action.
    """
    if answer is None:
        return None
    state = getattr(answer, "state", None)
    if isinstance(state, SuggestionValueState):
        return state
    if state is not None:
        try:
            return SuggestionValueState(state)
        except ValueError:
            pass
    operations = getattr(answer, "operations", None)
    if isinstance(operations, (list, tuple)):
        return SuggestionValueState.VALUED
    if operations is False or operations is None:
        return SuggestionValueState.ABSENT
    return None


@dataclass(frozen=True)
class PartitionServiceOutcome:
    """What the service decided for one partition operation.

    ``capability`` is read from the dialect before any suggestion is asked.
    ``applicable`` is false when there is no partition DDL to target, in which
    case ``implemented`` is false and ``answer`` is empty -- no suggestion was
    called. ``implemented`` is false when the dialect is capable but lacks the
    operation's protocol; that is a structural skip, not an ``absent`` value.
    """

    capability: PartitionCapability
    operation: Optional[PartitionOperation] = None
    applicable: bool = False
    implemented: bool = False
    answer: Optional[Any] = None
    request: Optional[PartitionRequest] = None
    key_columns: Tuple[str, ...] = ()

    # -- structure -------------------------------------------------------

    @property
    def declared(self) -> bool:
        """Whether the caller declared something for this operation."""
        return self.request is not None

    @property
    def protocol_name(self) -> str:
        """The suggestion protocol this operation's decision point belongs to."""
        if self.operation is None:
            return "PartitionSchemeChangeSuggestionSupport"
        suffix = "".join(
            part.capitalize() for part in self.operation.value.split("_")
        )
        return f"Partition{suffix}SuggestionSupport"

    @property
    def kind(self) -> str:
        """The normalised outcome: skip, structural, or the answer's own state."""
        if not self.applicable:
            return "not-applicable"
        if not self.implemented:
            return "not-implemented"
        if self.answer is None:
            return "absent"
        if self.answer is False:
            return "refused"
        status = getattr(self.answer, "status", None)
        if status is not None and getattr(status, "value", status) == "refused":
            return "refused"
        # A scheme-change point spells its answer in ``operations``: a chain
        # is valued, ``False`` is an explicit refusal, ``None`` is no action.
        if getattr(self.answer, "operations", None) is False:
            return "refused"
        state = _answer_state(self.answer)
        if state is not None:
            return state.value
        return "absent"

    @property
    def status(self) -> str:
        """``not-applicable`` / ``not-implemented`` / the backend's own status."""
        if not self.applicable:
            return "not-applicable"
        if not self.implemented:
            return "not-implemented"
        status = getattr(self.answer, "status", None)
        if status is not None:
            return getattr(status, "value", str(status))
        return self.kind

    @property
    def state(self) -> Optional[SuggestionValueState]:
        """The value state, or ``None`` when the point was structurally skipped."""
        if not self.implemented:
            return None
        return _answer_state(self.answer)

    @property
    def is_valued(self) -> bool:
        return self.kind == "valued"

    @property
    def is_refused(self) -> bool:
        return self.kind == "refused"

    @property
    def is_absent(self) -> bool:
        """An answer with no action -- not a refusal and not a structural skip."""
        return self.kind == "absent"

    # -- payload ---------------------------------------------------------

    @property
    def operations(self) -> Tuple[Any, ...]:
        """The suggested expression chain; empty unless the answer is valued."""
        operations = getattr(self.answer, "operations", None)
        if isinstance(operations, (list, tuple)):
            return tuple(operations)
        return ()

    @property
    def alternatives(self) -> Tuple[Any, ...]:
        """The fallback mechanisms named by a refusal."""
        return tuple(getattr(self.answer, "alternatives", ()) or ())

    @property
    def property_reports(self) -> Tuple[Any, ...]:
        """The per-property reports the backend attached to its answer."""
        return tuple(getattr(self.answer, "property_reports", ()) or ())

    @property
    def reason(self) -> str:
        """An operator-facing explanation, SQL-free."""
        if self.answer is not None:
            return getattr(self.answer, "reason", "") or ""
        if not self.applicable:
            if self.capability is PartitionCapability.AUTOMATIC:
                return (
                    "the engine manages partitioning itself; "
                    "there is no partition DDL to target"
                )
            return "the dialect has no table partitioning"
        if not self.implemented:
            return f"the dialect does not implement {self.protocol_name}"
        return "the backend suggested no action"

    @property
    def partition_clauses(self) -> Tuple[PartitionClause, ...]:
        """The ``PARTITION BY`` clauses carried by a valued build answer."""
        return tuple(
            operation
            for operation in self.operations
            if isinstance(operation, PartitionClause)
        )

    def report(self) -> str:
        """A text description of capability, status and why nothing applies."""
        operation = self.operation.value if self.operation is not None else "scheme_change"
        lines = [
            f"Partition {operation}: capability={self.capability.value}, "
            f"status={self.status}, state={self.state or 'none'}."
        ]
        if self.kind == "refused":
            alternatives = [
                getattr(item, "value", str(item)) for item in self.alternatives
            ]
            if alternatives:
                lines.append("  alternatives: " + ", ".join(alternatives))
            for report in self.property_reports:
                name = getattr(report.name, "value", report.name)
                mark = "honoured" if report.honoured else "refused"
                detail = f" -- {report.reason}" if report.reason else ""
                lines.append(f"  property {name}: {mark}{detail}")
        else:
            lines.append(f"  {self.reason}")
        return "\n".join(lines)


class PartitionService:
    """The one place where a model's partition facts meet a dialect's answer."""

    # -- capability ------------------------------------------------------

    @staticmethod
    def capability(dialect: Any) -> PartitionCapability:
        """Derive NATIVE / AUTOMATIC / UNSUPPORTED from the dialect's own probes.

        ``supports_automatic_partitioning()`` answers first (engine-managed
        storage has no DDL to target), then ``supports_table_partitioning()``.
        A target exposing neither probe is UNSUPPORTED, so no DDL is ever
        invented for an unknown backend.
        """
        automatic = getattr(dialect, "supports_automatic_partitioning", None)
        if callable(automatic) and automatic() is True:
            return PartitionCapability.AUTOMATIC
        native = getattr(dialect, "supports_table_partitioning", None)
        if callable(native) and native() is True:
            return PartitionCapability.NATIVE
        return PartitionCapability.UNSUPPORTED

    # -- live state ------------------------------------------------------

    @staticmethod
    def live_state(
        backend: Any,
        table_name: str,
        schema: Optional[str] = None,
        *,
        include_stats: bool = False,
    ) -> Optional["PartitionState"]:
        """Read live partition state through the public introspector API.

        Returns ``None`` when the backend cannot answer -- no introspector, no
        metadata support, or a table that does not exist. Live facts are only
        ever read through ``introspector.get_partition_state``; a caller that
        needs the failure itself reads the introspector directly.
        """
        introspector = getattr(backend, "introspector", None)
        reader = getattr(introspector, "get_partition_state", None)
        if reader is None:
            return None
        kwargs = {"schema": schema}
        if include_stats:
            kwargs["include_stats"] = True
        try:
            return reader(table_name, **kwargs)
        except Exception:  # noqa: BLE001 -- best effort: a missing table reads as unknown
            return None

    # -- request construction -------------------------------------------

    @classmethod
    def build_request(
        cls, source: Any, dialect: Any
    ) -> Optional[PartitionRequest]:
        """A build request from the model's declared specification.

        The model supplies the facts: the clause's strategy word and keys, or
        its partition-key columns when the clause names no keys. Boundaries,
        count, interval, subpartition and cluster keys travel only when the
        declared clause exposes them under their request names. No live state
        is read: a CREATE has no table yet.
        """
        clause = _first_clause(source.table_partition())
        if clause is None:
            return None
        clause.dialect = dialect
        keys = tuple(getattr(clause, "keys", ()) or ())
        if not keys:
            keys = tuple(
                Column(dialect, name) for name in source.partition_key_columns()
            )
        for key in keys:
            if isinstance(key, BaseExpression):
                key.dialect = dialect
        return PartitionRequest.for_build(
            getattr(clause, "method", None),
            keys=keys,
            definitions=getattr(clause, "definitions", ()),
            count=getattr(clause, "count", None),
            interval=getattr(clause, "interval", None),
            subpartition=getattr(clause, "subpartition", None),
            cluster_keys=getattr(clause, "cluster_keys", ()),
            source=source.table_name(),
        )

    @classmethod
    def table_drop_request(
        cls,
        source: Any,
        dialect: Any,
        *,
        backend: Any = None,
    ) -> PartitionRequest:
        """A table-drop request carrying the model's table identity.

        The strategy comes from the declared clause when there is one, else
        from live state, else the neutral ``RANGE`` -- the drop answer reads
        the table, not the strategy, but the request still requires a value.
        """
        strategy = cls._declared_strategy(source)
        if strategy is None and backend is not None:
            state = cls.live_state(
                backend, source.table_name(), source.schema_name()
            )
            scheme = getattr(state, "scheme", None)
            word = str(getattr(scheme, "value", scheme)).lower() if scheme else ""
            strategy = _SCHEME_STRATEGIES.get(word)
        if strategy is None:
            strategy = PartitionStrategy.RANGE
        return PartitionRequest.for_table_drop(
            strategy,
            table=Table(dialect, source.table_name(), schema_name=source.schema_name()),
        )

    @staticmethod
    def _declared_strategy(source: Any) -> Optional[PartitionStrategy]:
        clause = _first_clause(source.table_partition())
        method = getattr(clause, "method", None) if clause is not None else None
        if not isinstance(method, str):
            return None
        try:
            return PartitionStrategy(method)
        except ValueError:
            return None

    # -- answers ---------------------------------------------------------

    @classmethod
    def resolve(
        cls, dialect: Any, request: PartitionRequest
    ) -> PartitionServiceOutcome:
        """Ask the dialect for one request, gated by capability.

        AUTOMATIC and UNSUPPORTED targets never reach a suggestion: there is no
        partition DDL to target. A capable dialect that lacks the operation's
        protocol yields ``implemented=False`` (a structural skip, not absent).
        """
        capability = cls.capability(dialect)
        if capability is not PartitionCapability.NATIVE:
            return PartitionServiceOutcome(
                capability=capability,
                operation=request.operation,
                request=request,
            )
        from .derivation import partition_suggestion_outcome

        resolution = partition_suggestion_outcome(dialect, request)
        return PartitionServiceOutcome(
            capability=capability,
            operation=request.operation,
            applicable=True,
            implemented=resolution.implemented,
            answer=resolution.answer,
            request=request,
        )

    @classmethod
    def build(cls, source: Any, dialect: Any) -> PartitionServiceOutcome:
        """Resolve the CREATE-time partition build for *source*."""
        request = cls.build_request(source, dialect)
        capability = cls.capability(dialect)
        if request is None:
            return PartitionServiceOutcome(
                capability=capability,
                operation=PartitionOperation.BUILD,
                key_columns=tuple(source.partition_key_columns()),
            )
        outcome = cls.resolve(dialect, request)
        return PartitionServiceOutcome(
            capability=outcome.capability,
            operation=outcome.operation,
            applicable=outcome.applicable,
            implemented=outcome.implemented,
            answer=outcome.answer,
            request=outcome.request,
            key_columns=tuple(source.partition_key_columns()),
        )

    @classmethod
    def table_drop(
        cls, source: Any, dialect: Any, *, backend: Any = None
    ) -> PartitionServiceOutcome:
        """Resolve the partition-aware table drop for *source*.

        The backend's table-drop answer is the ordinary DROP TABLE answer
        adapted to this operation; this method adds no drop logic of its own.
        """
        return cls.resolve(
            dialect, cls.table_drop_request(source, dialect, backend=backend)
        )

    @classmethod
    def scheme_change(
        cls, dialect: Any, point: Any
    ) -> PartitionServiceOutcome:
        """Resolve one partition-scheme change point (ALTER TABLE).

        AUTOMATIC is skipped: the engine owns the scheme, so there is no DDL to
        target. UNSUPPORTED is deliberately not skipped here: this point is
        declaration-driven (no live DDL target), and a backend without
        partitioning answers it explicitly -- ``False`` (cannot address) or
        ``None`` (no action) -- which the caller reports as unsupported or
        no-answer. Suppressing the call would collapse those two into one
        silent skip.
        """
        capability = cls.capability(dialect)
        if capability is PartitionCapability.AUTOMATIC:
            return PartitionServiceOutcome(capability=capability)
        if not isinstance(dialect, PartitionSchemeChangeSuggestionSupport):
            return PartitionServiceOutcome(capability=capability, applicable=True)
        answer = dialect.suggest_partition_scheme_change(point)
        return PartitionServiceOutcome(
            capability=capability,
            applicable=True,
            implemented=True,
            answer=answer,
        )

    # -- CREATE policy ---------------------------------------------------

    @classmethod
    def create_partition(cls, source: Any, dialect: Any) -> Optional[PartitionClause]:
        """The clause CREATE TABLE embeds, or ``None`` when there is none.

        A declared specification is never silently lost:

        * ``valued`` -> exactly one clause is embedded;
        * ``refused`` -> ``ValueError`` carrying status, alternatives and the
          per-property reports, before any DDL is produced;
        * UNSUPPORTED -> ``UnsupportedFeatureError``: the dialect cannot create
          a partitioned table;
        * every other non-valued outcome (AUTOMATIC, structural skip, absent)
          -> a warning, and the table is created without a partition clause.
        """
        outcome = cls.build(source, dialect)
        table = source.table_name()
        if not outcome.declared:
            if outcome.key_columns:
                warnings.warn(
                    f"{table} declares partition key column(s) "
                    f"{list(outcome.key_columns)!r} but no table_partition() "
                    f"specification; CREATE TABLE emits no partition clause "
                    f"(the table may be partitioned externally).",
                    stacklevel=2,
                )
            return None
        if outcome.is_valued:
            clauses = outcome.partition_clauses
            if len(clauses) == 1:
                clause = clauses[0]
                clause.dialect = dialect
                return clause
            if len(clauses) > 1:
                raise ValueError(
                    f"{table}: the partition build suggestion returned "
                    f"{len(clauses)} partition clauses; exactly one clause is "
                    f"embedded in CREATE TABLE and none is dropped silently."
                )
            warnings.warn(
                f"{table} declares a partition specification, but the "
                f"dialect's build answer carries no partition clause; "
                f"CREATE TABLE emits none.",
                stacklevel=2,
            )
            return None
        if outcome.is_refused:
            raise ValueError(outcome.report())
        if outcome.capability is PartitionCapability.UNSUPPORTED:
            raise UnsupportedFeatureError(
                getattr(dialect, "name", type(dialect).__name__),
                "table partitioning",
                f"{table} declares a partition specification, but the "
                f"dialect has no table partitioning.",
            )
        warnings.warn(outcome.report(), stacklevel=2)
        return None
