# src/rhosocial/activerecord/base/conflict.py
"""The caller's conflict policy, and how a model turns it into a statement.

``ConflictPolicy`` is the 口径 half of the upsert: which uniqueness defines a
conflict, and what to do when it happens. It carries model field names and an
optional typed guard predicate, never SQL text and never dialect knowledge.

The model half asks ``suggest_upsert`` first and acts on the answer. A refusal
is raised before the statement is built, so an unsupported database fails at
the call site instead of executing a different statement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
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
    """

    action: ConflictAction
    target: Tuple[str, ...] = ()
    update_columns: Tuple[str, ...] = ()
    update_where: Optional[SQLPredicate] = field(default=None, hash=False)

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

        if self.action is ConflictAction.DO_NOTHING:
            if self.update_columns:
                raise ValueError("DO_NOTHING cannot write columns back")
            if self.update_where is not None:
                raise ValueError("DO_NOTHING cannot carry a guard")
        else:
            if not self.update_columns:
                raise ValueError("DO_UPDATE needs at least one column")

        if self.update_where is not None and not isinstance(self.update_where, SQLPredicate):
            raise TypeError(
                f"update_where must be an SQLPredicate, got {type(self.update_where).__name__}"
            )

    @classmethod
    def do_nothing(cls, *, target: Sequence[str] = ()) -> "ConflictPolicy":
        """Accept the duplicate and leave the existing row untouched."""
        return cls(action=ConflictAction.DO_NOTHING, target=target)

    @classmethod
    def do_update(
        cls,
        *,
        update_columns: Sequence[str],
        target: Sequence[str] = (),
        update_where: Optional[SQLPredicate] = None,
    ) -> "ConflictPolicy":
        """Write the proposed values of ``update_columns`` into the existing row."""
        return cls(
            action=ConflictAction.DO_UPDATE,
            target=target,
            update_columns=update_columns,
            update_where=update_where,
        )


class ConflictPolicyMixin:
    """Request construction and clause building shared by sync and async models."""

    @classmethod
    def _check_conflict_policy(cls, policy: ConflictPolicy, backend) -> None:
        """Check the policy against the model and the bound dialect.

        Only facts the model knows are checked here: every named field exists and
        is writable, and the guard was built with this model's dialect. Whether
        a target is a real unique key is the database's fact, not the model's.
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

        guard = policy.update_where
        if guard is not None and getattr(guard, "dialect", None) is not backend.dialect:
            raise ValueError(
                "the conflict guard was built with a different dialect; build it "
                "with this model's dialect so its expressions bind once"
            )

    @classmethod
    def _upsert_request(
        cls,
        policy: ConflictPolicy,
        *,
        bulk: bool,
        object_kind=None,
    ) -> UpsertRequest:
        """Project the policy into the facts the suggestion answers."""
        from ..backend.suggestion.definitions import ObjectKind

        if object_kind is None:
            object_kind = getattr(cls, "__object_kind__", ObjectKind.TABLE)
            if not isinstance(object_kind, ObjectKind):
                object_kind = ObjectKind(object_kind)
        return UpsertRequest(
            action=policy.action,
            target=policy.target,
            update_columns=policy.update_columns,
            guarded_update=policy.update_where is not None,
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
        resolution = resolve_upsert(backend.dialect, cls._upsert_request(policy, bulk=bulk))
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
        target = list(policy.target) if answer.target_mode is UpsertTargetMode.EXPLICIT else None
        assignments = None
        if policy.action is ConflictAction.DO_UPDATE:
            assignments = {
                cls.get_column_name(field): ProposedValue(dialect, cls.get_column_name(field))
                for field in policy.update_columns
            }

        return OnConflictClause(
            dialect,
            target,
            do_nothing=policy.action is ConflictAction.DO_NOTHING,
            update_assignments=assignments,
            update_where=policy.update_where,
        )


__all__ = ["ConflictPolicy", "ConflictPolicyMixin"]
