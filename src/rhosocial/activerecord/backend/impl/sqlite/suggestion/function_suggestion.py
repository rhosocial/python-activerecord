# src/rhosocial/activerecord/backend/impl/sqlite/suggestion/function_suggestion.py
"""SQLite's function-catalogue answer.

The catalogue this dialect renders is a *suggestion* -- which spellings exist
here -- so it belongs in the fixed suggestion namespace. The version table
itself is data that also feeds the version gate, and stays with the function
mixin that declares it; the gate helper reads it lazily so this module never
imports the mixin package at import time.
"""

from rhosocial.activerecord.backend.suggestion.definitions.functions import (
    FunctionEntry,
    FunctionRequest,
    FunctionSuggestion,
    function_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)

__all__ = ["SQLiteFunctionSuggestionMixin"]



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_FUNCTION_REQUEST = FunctionRequest()

class SQLiteFunctionSuggestionMixin:
    """SQLite's answer to "which function names does this dialect render"."""

    def suggest_functions(
        self, request: FunctionRequest = _DEFAULT_FUNCTION_REQUEST
    ) -> FunctionSuggestion:
        """Return the SQL function catalogue this dialect renders."""
        from rhosocial.activerecord.backend.expression.functions import (
            __all__ as core_functions,
        )
        from rhosocial.activerecord.backend.impl.sqlite import functions as sqlite_functions

        expression_constructors = {
            "xmlagg", "xmlattributes", "xmlcomment", "xmlconcat", "xmlelement",
            "xmlexists", "xmlforest", "xmlparse", "xmlpi", "xmlquery",
            "xmlroot", "xmlserialize", "xmltable",
        }
        supported = set()
        for func_name in core_functions:
            if func_name in expression_constructors:
                continue
            if self._is_sqlite_function_supported(func_name):
                supported.add(func_name)

        for func_name in sqlite_functions.__all__:
            if self._is_sqlite_function_supported(func_name):
                supported.add(func_name)

        entries = {}
        for name in request.functions:
            if name in supported:
                entries[name] = FunctionEntry(
                    SuggestionAnswerStatus.SATISFIED,
                    SuggestionValueState.VALUED,
                )
            else:
                entries[name] = FunctionEntry(
                    SuggestionAnswerStatus.SATISFIED,
                    SuggestionValueState.ABSENT,
                    reason="not available at this SQLite version",
                )
        reports = type_property_reports(request.requested, request.requested)
        return function_answer(supported, entries, request, reports)

    def _is_sqlite_function_supported(self, func_name: str) -> bool:
        """Check if a SQLite-specific function is supported based on version."""
        # The version table is a class attribute of the function mixin and is
        # read through it, so this module imports no mixin name at module level
        # (that would close an import cycle through ``sqlite.mixins``).
        from ..mixins.function import SQLiteFunctionMixin

        version_range = SQLiteFunctionMixin._SQLITE_FUNCTION_VERSIONS.get(func_name)
        if version_range is None:
            return True

        min_version, max_version = version_range

        if min_version is not None and self.version < min_version:
            return False

        if max_version is not None and self.version > max_version:
            return False

        return True
