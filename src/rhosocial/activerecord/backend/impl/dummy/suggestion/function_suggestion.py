# src/rhosocial/activerecord/backend/impl/dummy/suggestion/function_suggestion.py
"""Dummy's function catalogue: every core function, no backend-specific one."""

from rhosocial.activerecord.backend.suggestion import FunctionSuggestion


class DummyFunctionsSuggestionMixin:
    """Dummy renders every core function and no backend-specific one."""

    def suggest_functions(self) -> "FunctionSuggestion":
        """Return the SQL function catalogue this dialect renders.

        Dummy dialect includes all core functions from:
        rhosocial.activerecord.backend.expression.functions

        It does NOT include any backend-specific functions (like sqlite or mysql)
        since it represents an abstract/standard SQL dialect.

        Returns:
            Dict mapping function names to True (supported) or False.
        """
        from rhosocial.activerecord.backend.expression.functions import (
            __all__ as core_functions,
        )

        result = {}
        for func_name in core_functions:
            result[func_name] = True

        return FunctionSuggestion(result)