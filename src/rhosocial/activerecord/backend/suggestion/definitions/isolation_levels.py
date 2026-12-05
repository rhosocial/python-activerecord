# src/rhosocial/activerecord/backend/suggestion/definitions/isolation_levels.py
"""The isolation levels a backend can request for a transaction."""

from dataclasses import dataclass
from typing import Tuple

from ...transaction import IsolationLevel


@dataclass(frozen=True)
class IsolationLevelsSuggestion:
    """The supported set, including any level a backend adds beyond the standard four.

    A collection suggestion: ``levels`` lists the members and ``published``
    separates "this backend publishes no set" from "the set exists and the
    member is absent". The generic answer is derived from the per-level
    capability switches; a backend overrides it only when its set carries a
    variant the switches cannot state.
    """

    levels: Tuple[IsolationLevel, ...] = ()
    published: bool = True

    def listed(self, level: IsolationLevel) -> bool:
        """Whether *level* is a declared member of this collection."""
        return level in self.levels

    def verdict(self, level: IsolationLevel) -> str:
        """``listed`` / ``unlisted`` / ``unpublished`` for one level."""
        if not self.published:
            return "unpublished"
        return "listed" if self.listed(level) else "unlisted"


__all__ = ["IsolationLevelsSuggestion"]
