# src/rhosocial/activerecord/backend/suggestion/definitions/property.py
"""Shared property-report value used by suggestion answers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Tuple


@dataclass(frozen=True)
class SuggestionPropertyReport:
    """One requested property and whether the suggestion honours it.

    Only properties the caller actually requested should be reported; a
    property that was never asked for is not a refusal.
    """

    name: str
    honoured: bool
    reason: str = ""


def suggestion_property_reports(
    requested: Iterable[str],
    honoured: Iterable[str],
    reasons: Optional[Mapping[str, str]] = None,
) -> Tuple[SuggestionPropertyReport, ...]:
    """Create one report per requested property, in request order.

    Duplicates are collapsed and unrequested properties are never reported.
    Every entry in ``requested`` yields a report, which is what a
    ``reportsCover`` check requires.
    """
    honoured_names = set(honoured)
    reason_map = reasons or {}
    return tuple(
        SuggestionPropertyReport(
            name=name,
            honoured=name in honoured_names,
            reason="" if name in honoured_names else reason_map.get(name, ""),
        )
        for name in dict.fromkeys(requested)
    )


__all__ = ["SuggestionPropertyReport", "suggestion_property_reports"]
