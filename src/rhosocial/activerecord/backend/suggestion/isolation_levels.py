# src/rhosocial/activerecord/backend/suggestion/isolation_levels.py
"""Derive the isolation-level collection from the per-level capability switches.

The suggestion lives in the suggestion namespace (SUG-03); the switches stay in
the capability layer. A backend overrides this method only when its set carries
a variant the switches cannot state.
"""

from .definitions.isolation_levels import (
    IsolationLevelsRequest,
    IsolationLevelsSuggestion,
)
from .definitions.property import suggestion_property_reports
from .definitions.state import SuggestionAnswerStatus, SuggestionValueState



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_ISOLATION_LEVELS_REQUEST = IsolationLevelsRequest()

class IsolationLevelsSuggestionMixin:
    """The generic ``suggest_isolation_levels`` answer, derived from the switches."""

    def suggest_isolation_levels(
        self, request: IsolationLevelsRequest = _DEFAULT_ISOLATION_LEVELS_REQUEST
    ) -> IsolationLevelsSuggestion:
        """List the levels whose capability switch answers True, then resolve."""
        from ..transaction import IsolationLevel

        pairs = (
            (IsolationLevel.READ_UNCOMMITTED, self.supports_isolation_level_read_uncommitted()),
            (IsolationLevel.READ_COMMITTED, self.supports_isolation_level_read_committed()),
            (IsolationLevel.REPEATABLE_READ, self.supports_isolation_level_repeatable_read()),
            (IsolationLevel.SERIALIZABLE, self.supports_isolation_level_serializable()),
            (IsolationLevel.SNAPSHOT, self.supports_isolation_level_snapshot()),
        )
        levels = tuple(level for level, on in pairs if on)
        chosen = request.preferred
        if chosen is not None and chosen in levels:
            return IsolationLevelsSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.VALUED,
                levels,
                level=chosen,
                property_reports=self._isolation_reports(request, chosen),
            )
        if chosen is not None and request.strict and levels:
            return IsolationLevelsSuggestion(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                levels,
                alternatives=levels,
                reason=(
                    f"{type(self).__name__} cannot request isolation level "
                    f"{chosen.name!r}; it supports "
                    f"{[level.name for level in levels]!r}"
                ),
                property_reports=self._isolation_reports(request, None),
            )
        reason = ""
        if not levels:
            reason = f"{type(self).__name__} has no transaction isolation levels"
        elif chosen is not None:
            reason = (
                f"{chosen.name!r} is not available; the dialect keeps its default "
                f"instead of refusing a lenient request"
            )
        return IsolationLevelsSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            levels,
            reason=reason,
            property_reports=self._isolation_reports(request, None),
        )

    @staticmethod
    def _isolation_reports(request, chosen) -> tuple:
        """One report per requested property, never inventing an answer."""
        honoured = []
        reasons = {}
        for property_ in request.requested:
            if property_.value == "level" and chosen is not None:
                honoured.append(property_.value)
            elif property_.value == "levels":
                honoured.append(property_.value)
            else:
                reasons[property_.value] = (
                    "the BEGIN clause is rendered by the dialect, not reported here"
                )
        return suggestion_property_reports(
            requested=[property_.value for property_ in request.requested],
            honoured=honoured,
            reasons=reasons,
        )


__all__ = ["IsolationLevelsSuggestionMixin"]
