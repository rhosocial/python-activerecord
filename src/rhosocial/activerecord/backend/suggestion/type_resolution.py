# src/rhosocial/activerecord/backend/suggestion/type_resolution.py
"""Resolve a type-suggestion request to its protocol and answer.

One helper per decision point. A dialect that does not implement the protocol
gets ``implemented=False`` -- a structural skip, not an ``absent`` value: the
decision point does not exist for this backend. When the protocol is present,
its typed answer is carried through unchanged.
"""

from __future__ import annotations

from typing import Any, Callable

from .definitions.column_types import (
    ColumnTypeRequest,
    ColumnTypeSuggestion,
    SpecificColumnTypeRequest,
    SpecificColumnTypeSuggestion,
)
from .definitions.data_adapters import (
    DataAdapterRequest,
    DataAdapterSuggestion,
    SpecificDataAdapterRequest,
    SpecificDataAdapterSuggestion,
)
from .definitions.data_types import (
    DataTypeRequest,
    DataTypeSuggestion,
    SpecificDataTypeRequest,
    SpecificDataTypeSuggestion,
    SubstituteTypeRequest,
    SubstituteTypeSuggestion,
)
from .definitions.functions import FunctionRequest, FunctionSuggestion
from .definitions.type_suggestion import TypeSuggestionResolution
from .protocols.column_type_suggestion import ColumnTypeSuggestionSupport
from .protocols.data_adapter_suggestion import DataAdapterSuggestionSupport
from .protocols.data_type_suggestion import DataTypeSuggestionSupport
from .protocols.function_suggestion import FunctionSuggestionSupport


def _resolve(
    dialect: Any,
    protocol: type,
    request: Any,
    call: Callable[[Any, Any], Any],
    answer_type: type,
    method: str,
) -> TypeSuggestionResolution:
    if not isinstance(dialect, protocol):
        return TypeSuggestionResolution(implemented=False)
    answer = call(dialect, request)
    if not isinstance(answer, answer_type):
        raise TypeError(
            f"{type(dialect).__name__} must answer {method} with "
            f"{answer_type.__name__}, got {type(answer).__name__}"
        )
    return TypeSuggestionResolution(implemented=True, answer=answer)


def resolve_column_types(
    dialect: Any, request: ColumnTypeRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_column_types``."""
    return _resolve(
        dialect,
        ColumnTypeSuggestionSupport,
        request,
        lambda target, req: target.suggest_column_types(req),
        ColumnTypeSuggestion,
        "suggest_column_types",
    )


def resolve_specific_column_types(
    dialect: Any, request: SpecificColumnTypeRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_specific_column_types``."""
    return _resolve(
        dialect,
        ColumnTypeSuggestionSupport,
        request,
        lambda target, req: target.suggest_specific_column_types(req),
        SpecificColumnTypeSuggestion,
        "suggest_specific_column_types",
    )


def resolve_data_types(
    dialect: Any, request: DataTypeRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_data_types``."""
    return _resolve(
        dialect,
        DataTypeSuggestionSupport,
        request,
        lambda target, req: target.suggest_data_types(req),
        DataTypeSuggestion,
        "suggest_data_types",
    )


def resolve_specific_data_types(
    dialect: Any, request: SpecificDataTypeRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_specific_data_types``."""
    return _resolve(
        dialect,
        DataTypeSuggestionSupport,
        request,
        lambda target, req: target.suggest_specific_data_types(req),
        SpecificDataTypeSuggestion,
        "suggest_specific_data_types",
    )


def resolve_substitute_types(
    dialect: Any, request: SubstituteTypeRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_substitute_types``."""
    return _resolve(
        dialect,
        DataTypeSuggestionSupport,
        request,
        lambda target, req: target.suggest_substitute_types(req),
        SubstituteTypeSuggestion,
        "suggest_substitute_types",
    )


def resolve_data_adapters(
    dialect: Any, request: DataAdapterRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_data_adapters``."""
    return _resolve(
        dialect,
        DataAdapterSuggestionSupport,
        request,
        lambda target, req: target.suggest_data_adapters(req),
        DataAdapterSuggestion,
        "suggest_data_adapters",
    )


def resolve_specific_data_adapters(
    dialect: Any, request: SpecificDataAdapterRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_specific_data_adapters``."""
    return _resolve(
        dialect,
        DataAdapterSuggestionSupport,
        request,
        lambda target, req: target.suggest_specific_data_adapters(req),
        SpecificDataAdapterSuggestion,
        "suggest_specific_data_adapters",
    )


def resolve_functions(
    dialect: Any, request: FunctionRequest
) -> TypeSuggestionResolution:
    """Resolve ``suggest_functions``; a catalogue-less dialect is a skip."""
    return _resolve(
        dialect,
        FunctionSuggestionSupport,
        request,
        lambda target, req: target.suggest_functions(req),
        FunctionSuggestion,
        "suggest_functions",
    )


__all__ = [
    "resolve_column_types",
    "resolve_data_adapters",
    "resolve_data_types",
    "resolve_functions",
    "resolve_specific_column_types",
    "resolve_specific_data_adapters",
    "resolve_specific_data_types",
    "resolve_substitute_types",
]
