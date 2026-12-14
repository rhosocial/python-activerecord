# src/rhosocial/activerecord/backend/impl/dummy/suggestion/function_suggestion.py
"""Dummy's function catalogue: every core function, no backend-specific one."""

from rhosocial.activerecord.backend.suggestion.definitions.functions import (
    FunctionRequest,
    FunctionSuggestion,
    function_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_FUNCTION_REQUEST = FunctionRequest()

class DummyFunctionsSuggestionMixin:
    """Dummy renders every core function and no backend-specific one."""

    def suggest_functions(
        self, request: FunctionRequest = _DEFAULT_FUNCTION_REQUEST
    ) -> FunctionSuggestion:
        """Return the SQL functions this dialect renders.

        Dummy includes every core function from
        ``rhosocial.activerecord.backend.expression.functions`` and no
        backend-specific function, because it represents an abstract,
        standard-SQL dialect.
        """
        from rhosocial.activerecord.backend.expression.functions import (
            __all__ as core_functions,
        )

        reports = type_property_reports(request.requested, request.requested)
        return function_answer(frozenset(core_functions), {}, request, reports)
