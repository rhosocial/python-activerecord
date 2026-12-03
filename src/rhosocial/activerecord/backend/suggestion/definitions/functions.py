# src/rhosocial/activerecord/backend/suggestion/definitions/functions.py
"""Value definition for the SQL-function catalogue suggestion."""
from dataclasses import dataclass
from typing import FrozenSet


@dataclass(frozen=True)
class FunctionSuggestion:
    """The SQL functions this dialect renders.

    ``functions`` is the **supported set**: it holds only the names this
    dialect can render here. A name absent from the set is not claimed; there
    is no per-name boolean and no per-name reason in this value. When a backend
    tracks version windows or extension availability, its own probe (for
    example ``is_json_function_available``) remains the place that explains
    why a name is absent.

    ``state`` separates a published catalogue from a backend that deliberately
    keeps none: ``"actions"`` means the set is the dialect's vocabulary (an
    empty set then means it renders no catalogue function), while
    ``"no-protocol"`` means the backend publishes no catalogue at all and a
    function-gated test must skip rather than assume absence.
    """

    functions: FrozenSet[str]
    state: str = "actions"

    def __post_init__(self) -> None:
        """Normalise any iterable of names to the frozen set this value holds."""
        if not isinstance(self.functions, frozenset):
            object.__setattr__(self, "functions", frozenset(self.functions))

    def __contains__(self, name: str) -> bool:
        """Answer membership directly, so ``"concat" in suggestion`` works."""
        return name in self.functions


__all__ = ["FunctionSuggestion"]
