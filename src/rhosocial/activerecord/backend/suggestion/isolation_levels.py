# src/rhosocial/activerecord/backend/suggestion/isolation_levels.py
"""Derive the isolation-level collection from the per-level capability switches.

The suggestion lives in the suggestion namespace (SUG-03); the switches stay in
the capability layer. A backend overrides this method only when its set carries
a variant the switches cannot state.
"""

from .definitions.isolation_levels import IsolationLevelsSuggestion


class IsolationLevelsSuggestionMixin:
    """The generic ``suggest_isolation_levels`` answer, derived from the switches."""

    def suggest_isolation_levels(self) -> IsolationLevelsSuggestion:
        """List the levels whose capability switch answers True."""
        from ..transaction import IsolationLevel

        pairs = (
            (IsolationLevel.READ_UNCOMMITTED, self.supports_isolation_level_read_uncommitted()),
            (IsolationLevel.READ_COMMITTED, self.supports_isolation_level_read_committed()),
            (IsolationLevel.REPEATABLE_READ, self.supports_isolation_level_repeatable_read()),
            (IsolationLevel.SERIALIZABLE, self.supports_isolation_level_serializable()),
            (IsolationLevel.SNAPSHOT, self.supports_isolation_level_snapshot()),
        )
        return IsolationLevelsSuggestion(levels=tuple(level for level, on in pairs if on))


__all__ = ["IsolationLevelsSuggestionMixin"]
