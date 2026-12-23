# src/rhosocial/activerecord/backend/suggestion/protocols/function_suggestion.py
"""FunctionSuggestionSupport -- the SQL functions a backend renders."""

from typing import Protocol, runtime_checkable

from ..definitions.functions import FunctionRequest, FunctionSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_FUNCTION_REQUEST = FunctionRequest()

@runtime_checkable
class FunctionSuggestionSupport(Protocol):
    """A dialect's SQL function catalogue.

    The answer's ``functions`` is the **supported set**: the names this
    dialect can render here. ``entries`` answers only the names the request
    named, so a name that a version window, an extension or a spelling keeps
    out can carry a reason instead of silently disappearing.

    A backend that publishes no catalogue at all does not implement this
    protocol: the resolution layer reports the structural skip.
    """

    def suggest_functions(
        self, request: FunctionRequest = _DEFAULT_FUNCTION_REQUEST
    ) -> FunctionSuggestion:
        """Return the function catalogue and the entries the request named."""
        ...  # pragma: no cover
