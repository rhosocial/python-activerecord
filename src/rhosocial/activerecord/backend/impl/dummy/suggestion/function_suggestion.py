# src/rhosocial/activerecord/backend/impl/dummy/suggestion/function_suggestion.py
"""Dummy's function catalogue: every core function, no backend-specific one."""

from rhosocial.activerecord.backend.suggestion import FunctionSuggestion


class DummyFunctionsSuggestionMixin:
    """Dummy renders every core function and no backend-specific one."""

    def suggest_functions(self) -> "FunctionSuggestion":
        """Return the SQL functions this dialect renders.

        Dummy includes every core function from
        ``rhosocial.activerecord.backend.expression.functions`` and no
        backend-specific function, because it represents an abstract,
        standard-SQL dialect. The answer is the supported set itself, so no
        name carries a False entry.
        """
        from rhosocial.activerecord.backend.expression.functions import (
            __all__ as core_functions,
        )

        return FunctionSuggestion(frozenset(core_functions))
