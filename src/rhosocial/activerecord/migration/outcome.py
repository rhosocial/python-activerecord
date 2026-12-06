# src/rhosocial/activerecord/migration/outcome.py
"""Frozen, dialect-neutral outcomes for user-facing change planning.

The lower layers deliberately expose pieces: :func:`plan_changes` emits
single-action expressions plus frozen suggestion points, and
:func:`resolve_suggestions` returns a tri-state report. This module composes
them into a single value a migration can inspect and hand to
``ctx.apply_change()``. Nothing here renders SQL or constructs an expression:
the chains are exactly the ones a dialect returned through ``\\mathcal{I}``.

Every non-applicable point stays visible. A backend's ``False`` (explicitly
unsupported), ``None`` (no answer) and a missing protocol are different
answers and stay different here, so a planner can explain *why* a point is not
being applied instead of silently dropping it.

The partition-change outcome is **not** defined here: it is the three-state
answer to a partition suggestion, which is contract vocabulary, so it lives
beside the other suggestion values in
``backend.suggestion.definitions.partition``. It is re-exported from this
module because the migration context has always named it here, and a caller
that reads it from either place sees the same frozen value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Tuple

from ..backend.dialect.partition_capability import PartitionCapability  # noqa: F401
from ..backend.suggestion.definitions import (  # noqa: F401
    PARTITION_STATE_REASONS,
    PartitionChangeOutcome,
)
from .schema_change import ResolvedSuggestion

__all__ = ["SchemaChangeOutcome", "PartitionChangeOutcome", "PARTITION_STATE_REASONS"]


@dataclass(frozen=True)
class SchemaChangeOutcome:
    """Result of planning a model-declaration schema change.

    ``statements`` is the executable chain: one core expression per statement,
    already assembled by ``plan_changes`` and ``resolve_suggestions``. The four
    grouped fields hold the *suggestion points* classified by answer state, so
    every point considered during planning is accounted for:

    * ``supported`` — the backend returned an expression chain (applied);
    * ``unsupported`` — the backend answered ``False``;
    * ``no_answer`` — the backend answered ``None``;
    * ``missing`` — the dialect does not implement the matching protocol.

    Direct single-action statements are not suggestion points: they are already
    in ``statements``. The groups are tuples of frozen
    :class:`~rhosocial.activerecord.migration.schema_change.ResolvedSuggestion`
    entries, each retaining its point, protocol and operations.
    """

    statements: Tuple[Any, ...] = ()
    supported: Tuple[ResolvedSuggestion, ...] = ()
    unsupported: Tuple[ResolvedSuggestion, ...] = ()
    no_answer: Tuple[ResolvedSuggestion, ...] = ()
    missing: Tuple[ResolvedSuggestion, ...] = ()

    @property
    def is_complete(self) -> bool:
        """True when no suggestion point was left unresolved."""
        return not (self.unsupported or self.no_answer or self.missing)

    def report(self) -> str:
        """A text description of what can be applied and what cannot, and why.

        Deliberately SQL-free: it names statement counts, point labels and
        protocol names, never rendered SQL.
        """
        lines = [
            f"Schema change plan: {len(self.statements)} executable statement(s).",
            f"  supported: {len(self.supported)} suggestion point(s) resolved by the backend.",
        ]
        for entry in self.supported:
            lines.append(f"    - {entry.point.label} via {entry.protocol}.")
        for entry in self.unsupported:
            lines.append(
                f"  unsupported: {entry.point.label} — "
                f"the backend explicitly reported it cannot address the change "
                f"({entry.protocol})."
            )
        for entry in self.no_answer:
            lines.append(
                f"  no answer: {entry.point.label} — "
                f"the backend returned no answer ({entry.protocol})."
            )
        for entry in self.missing:
            lines.append(
                f"  missing protocol: {entry.point.label} — "
                f"the dialect does not implement {entry.protocol}."
            )
        return "\n".join(lines)
