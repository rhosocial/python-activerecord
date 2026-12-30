# src/rhosocial/activerecord/base/conflict.py
"""The caller's conflict policy, and how a model turns it into a statement.

``ConflictPolicy`` is the 口径 half of the upsert: which uniqueness defines a
conflict, and what to do when it happens. It carries model field names and
typed predicates, never SQL text and never dialect knowledge.

The model half asks ``suggest_upsert`` first and acts on the answer. A refusal
is raised before the statement is built, so an unsupported database fails at
the call site instead of executing a different statement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional, Sequence, Tuple

from ..backend.expression import SQLPredicate
from ..backend.expression.value_types.proposed import ProposedValue
from ..backend.suggestion.definitions import (
    ConflictAction,
    UpsertRequest,
    UpsertTargetMode,
)
from ..backend.suggestion.upsert_resolution import resolve_upsert

if TYPE_CHECKING:  # pragma: no cover
    from ..backend.expression import OnConflictClause


@dataclass(frozen=True)
class ConflictPolicy:
    """What the caller wants when an INSERT would duplicate a unique key.

    Attributes:
        action: ``DO_NOTHING`` or ``DO_UPDATE``.
        target: Model field names whose uniqueness defines the conflict; empty
            explicitly means "accept any unique violation".
        update_columns: Model fields whose proposed value is written back.
        update_where: Optional typed guard on the update branch, built with the
            model's own dialect.
        target_where: Optional index predicate of a partial unique index, built
            with the model's own dialect; requires ``target``.
        constraint: Name of a unique constraint to use as the target instead of
            a column list (PostgreSQL's ``ON CONFLICT ON CONSTRAINT``).
    """

    action: ConflictAction
    target: Tuple[str, ...] = ()
    update_columns: Tuple[str, ...] = ()
    update_where: Optional[SQLPredicate] = field(default=None, hash=False)
    target_where: Optional[SQLPredicate] = field(default=None, hash=False)
    constraint: Optional[str] = None

    def __post_init__(self) -> None:
        """Reject a policy that is typed loosely or contradicts itself."""
        if not isinstance(self.action, ConflictAction):
            raise TypeError(f"action must be a ConflictAction, got {type(self.action).__name__}")
        for name in ("target", "update_columns"):
            value = getattr(self, name)
            if isinstance(value, str):
                raise TypeError(
                    f"{name} must be a sequence of model field names, not a bare string"
                )
            value = tuple(value)
            for item in value:
                if not isinstance(item, str):
                    raise TypeError(f"{name} entries must be strings")
                if not item:
                    raise ValueError(f"{name} entries must not be empty")
            if len(value) != len(set(value)):
                raise ValueError(f"{name} contains a duplicate field name")
            object.__setattr__(self, name, value)

        if self.constraint is not None:
            if not isinstance(self.constraint, str) or not self.constraint:
                raise TypeError("constraint must be a non-empty constraint name")
            if self.target:
                raise ValueError("a constraint and a column target are alternatives")

        if self.target_where is not None and not self.target:
            raise ValueError(
                "a target predicate describes a partial index over columns; it "
                "needs a target column list, not a constraint name"
            )

        if self.action is ConflictAction.DO_NOTHING:
            if self.update_columns:
                raise ValueError("DO_NOTHING cannot write columns back")
            if self.update_where is not None:
                raise ValueError("DO_NOTHING cannot carry an update guard")
        else:
            if not self.update_columns:
                raise ValueError("DO_UPDATE needs at least one column")

        for name in ("update_where", "target_where"):
            predicate = getattr(self, name)
            if predicate is not None and not isinstance(predicate, SQLPredicate):
                raise TypeError(
                    f"{name} must be an SQLPredicate, got {type(predicate).__name__}"
                )

    @classmethod
    def do_nothing(
        cls,
        *,
        target: Sequence[str] = (),
        constraint: Optional[str] = None,
        target_where: Optional[SQLPredicate] = None,
    ) -> "ConflictPolicy":
        """Accept the duplicate and leave the existing row untouched."""
        return cls(
            action=ConflictAction.DO_NOTHING,
            target=target,
            constraint=constraint,
            target_where=target_where,
        )

    @classmethod
    def do_update(
        cls,
        *,
        update_columns: Sequence[str],
        target: Sequence[str] = (),
        constraint: Optional[str] = None,
        update_where: Optional[SQLPredicate] = None,
        target_where: Optional[SQLPredicate] = None,
    ) -> "ConflictPolicy":
        """Write the proposed values of ``update_columns`` into the existing row."""
        return cls(
            action=ConflictAction.DO_UPDATE,
            target=target,
            update_columns=update_columns,
            update_where=update_where,
            target_where=target_where,
            constraint=constraint,
        )


class UpsertStatus(str, Enum):
    """What the conflict policy actually did, as far as the engine can tell.

    ``INSERTED`` and ``IGNORED`` are decided for ``DO NOTHING`` from the
    affected count: a conflict that did nothing reports 0, an inserted row
    reports a positive count. ``WRITTEN`` means ``DO UPDATE`` executed and a
    row exists, but the engine does not say whether that row was created or
    updated (PostgreSQL returns the row either way); ``UNCHANGED`` is the
    engine reporting zero affected rows for an update that changed nothing.
    """

    __str__ = str.__str__

    INSERTED = "inserted"
    IGNORED = "ignored"
    WRITTEN = "written"
    UNCHANGED = "unchanged"


@dataclass(frozen=True)
class UpsertOutcome:
    """What a conflict policy did, beside the affected row count.

    ``save(on_conflict=...)`` still returns the affected row count as an
    ``int``; this value is published as ``record.upsert_outcome`` for the caller
    that needs the semantics. ``record_is_new`` is the instance state after the
    write: ``False`` means the instance now stands for a row (its key was
    reported or supplied); ``True`` means it is still a proposal (ignored, or
    written without a key).
    """

    status: UpsertStatus
    affected_rows: int
    action: ConflictAction
    record_is_new: bool

    def __post_init__(self) -> None:
        """Reject a value whose parts do not agree."""
        if not isinstance(self.status, UpsertStatus):
            raise TypeError(f"status must be an UpsertStatus, got {type(self.status).__name__}")
        if not isinstance(self.action, ConflictAction):
            raise TypeError(f"action must be a ConflictAction, got {type(self.action).__name__}")
        if self.affected_rows < 0:
            raise ValueError("affected_rows cannot be negative")
        expected = (
            (UpsertStatus.IGNORED, UpsertStatus.INSERTED)
            if self.action is ConflictAction.DO_NOTHING
            else (UpsertStatus.UNCHANGED, UpsertStatus.WRITTEN)
        )
        if self.affected_rows == 0 and self.status is not expected[0]:
            raise ValueError(
                f"{self.action.value} with 0 affected rows must report {expected[0].value}"
            )
        if self.affected_rows > 0 and self.status is not expected[1]:
            raise ValueError(
                f"{self.action.value} with affected rows must report {expected[1].value}"
            )

    @classmethod
    def for_policy(
        cls,
        action: ConflictAction,
        affected_rows: int,
        *,
        record_is_new: bool,
    ) -> "UpsertOutcome":
        """Build the outcome a policy's action and its row count imply."""
        if not isinstance(action, ConflictAction):
            raise TypeError(f"action must be a ConflictAction, got {type(action).__name__}")
        if affected_rows < 0:
            raise ValueError("affected_rows cannot be negative")
        if action is ConflictAction.DO_NOTHING:
            status = UpsertStatus.IGNORED if affected_rows == 0 else UpsertStatus.INSERTED
        else:
            status = UpsertStatus.UNCHANGED if affected_rows == 0 else UpsertStatus.WRITTEN
        return cls(
            status=status,
            affected_rows=int(affected_rows),
            action=action,
            record_is_new=record_is_new,
        )


class ConflictPolicyMixin:
    """Request construction and clause building shared by sync and async models."""

    @property
    def upsert_outcome(self) -> Optional[UpsertOutcome]:
        """What the last policy-driven save did, or ``None``.

        ``save(on_conflict=...)`` returns the affected row count; this property
        publishes the typed interpretation of that count beside it.
        """
        return getattr(self, "_upsert_outcome", None)
    @classmethod
    def _check_conflict_policy(cls, policy: ConflictPolicy, backend) -> None:
        """Check the policy against the model and the bound dialect.

        Only facts the model knows are checked here: every named field exists and
        is writable, and both predicates were built with this model's dialect.
        Whether a target is a real unique key, a partial index or a constraint is
        the database's fact, not the model's.
        """
        if not isinstance(policy, ConflictPolicy):
            raise TypeError(f"on_conflict must be a ConflictPolicy, got {type(policy).__name__}")
        generated = set(cls.get_generated_columns())
        for field_name in policy.target + policy.update_columns:
            if field_name not in cls.model_fields:
                raise ValueError(f"{field_name!r} is not a field of {cls.__name__}")
            if cls.get_column_name(field_name) in generated:
                raise ValueError(
                    f"{field_name!r} is a database-generated column; it cannot take "
                    "part in a conflict policy"
                )

        for name in ("update_where", "target_where"):
            predicate = getattr(policy, name)
            if predicate is not None and getattr(predicate, "dialect", None) is not backend.dialect:
                raise ValueError(
                    f"{name} was built with a different dialect; build it with this "
                    "model's dialect so its expressions bind once"
                )

    @classmethod
    def _upsert_request(
        cls,
        policy: ConflictPolicy,
        *,
        bulk: bool,
        object_kind=None,
    ) -> UpsertRequest:
        """Project the policy into the facts the suggestion answers.

        The policy speaks model field names; the suggestion speaks column names.
        The mapping happens here, once, so no backend ever sees a Python field
        name and a custom ``UseColumn`` mapping cannot leak into the clause.
        """
        from ..backend.suggestion.definitions import ObjectKind

        if object_kind is None:
            object_kind = getattr(cls, "__object_kind__", ObjectKind.TABLE)
            if not isinstance(object_kind, ObjectKind):
                object_kind = ObjectKind(object_kind)
        return UpsertRequest(
            action=policy.action,
            target=tuple(cls.get_column_name(field) for field in policy.target),
            update_columns=tuple(
                cls.get_column_name(field) for field in policy.update_columns
            ),
            guarded_update=policy.update_where is not None,
            target_guarded=policy.target_where is not None,
            constraint=policy.constraint,
            object_kind=object_kind,
            bulk=bulk,
        )

    @classmethod
    def _build_on_conflict_clause(
        cls, policy: ConflictPolicy, backend, *, bulk: bool
    ) -> "OnConflictClause":
        """Ask the dialect, then build the decided clause node.

        A refusal or a dialect with no decision point raises
        ``UnsupportedFeatureError`` here, before any statement exists.
        """
        from ..backend.dialect.exceptions import UnsupportedFeatureError
        from ..backend.expression import OnConflictClause
        from ..backend.suggestion.definitions import SuggestionAnswerStatus

        cls._check_conflict_policy(policy, backend)
        request = cls._upsert_request(policy, bulk=bulk)
        resolution = resolve_upsert(backend.dialect, request)
        if not resolution.implemented:
            raise UnsupportedFeatureError(
                cls.__name__,
                "upsert",
                "This dialect implements no upsert suggestion, so the framework "
                "cannot answer how the conflict would be handled.",
            )
        answer = resolution.answer
        if answer.status is not SuggestionAnswerStatus.SATISFIED:
            raise UnsupportedFeatureError(
                cls.__name__,
                "upsert",
                f"{backend.dialect.name} refused this conflict policy: {answer.reason}",
            )

        dialect = backend.dialect
        target = list(request.target) if answer.target_mode is UpsertTargetMode.EXPLICIT else None
        assignments = None
        if policy.action is ConflictAction.DO_UPDATE:
            assignments = {
                column: ProposedValue(dialect, column)
                for column in request.update_columns
            }

        return OnConflictClause(
            dialect,
            target,
            do_nothing=policy.action is ConflictAction.DO_NOTHING,
            update_assignments=assignments,
            update_where=policy.update_where,
            conflict_target_where=policy.target_where,
            conflict_constraint=request.constraint,
        )


__all__ = ["ConflictPolicy", "ConflictPolicyMixin", "UpsertOutcome", "UpsertStatus"]
