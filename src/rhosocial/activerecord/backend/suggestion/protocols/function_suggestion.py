# src/rhosocial/activerecord/backend/suggestion/protocols/function_suggestion.py
"""FunctionSuggestionSupport -- the SQL functions a backend renders."""
from typing import Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ..definitions import FunctionSuggestion


@runtime_checkable
class FunctionSuggestionSupport(Protocol):
    """A dialect's SQL function catalogue.

    The answer is the **supported set**: the names this dialect can render
    here. A name absent from the set is not claimed, and there is no per-name
    availability flag in the value. A backend that tracks version windows or
    extension availability keeps that reasoning in its own probe; the
    suggestion value only says which names survive it.

    ``state`` still separates a published catalogue (``"actions"``) from a
    backend that deliberately keeps none (``"no-protocol"``), so a
    function-gated test can skip instead of reading an empty set as "renders
    nothing".
    """

    def suggest_functions(self) -> "FunctionSuggestion":
        """Return the set of function names this dialect renders."""
        ...  # pragma: no cover
