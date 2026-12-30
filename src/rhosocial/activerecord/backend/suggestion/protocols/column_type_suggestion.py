# src/rhosocial/activerecord/backend/suggestion/protocols/column_type_suggestion.py
"""ColumnTypeSuggestionSupport protocol.

Re-exported from :mod:`rhosocial.activerecord.backend.suggestion.protocols`;
see that package for the full protocol surface and the rules the conformance
tests enforce.
"""

from typing import Protocol, runtime_checkable

from ..definitions.column_types import (
    ColumnTypeRequest,
    ColumnTypeSuggestion,
    SpecificColumnTypeRequest,
    SpecificColumnTypeSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_TYPE_REQUEST = ColumnTypeRequest()
_DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST = SpecificColumnTypeRequest()

@runtime_checkable
class ColumnTypeSuggestionSupport(Protocol):
    """Which column class each common Python type means on this dialect.

    The protocol answers two questions and chooses nothing. Choosing a class
    for a field's annotation is the model layer's lookup: it normalises the
    annotation against the keys of these tables and fails, naming the field,
    when neither table answers.

    ``suggest_column_types(request)``
        The table the model layer reads when a field does not declare its own
        column class. Keys are the Python types the framework models
        (:data:`...base.framework_types.FRAMEWORK_PYTHON_TYPES`). **Every key
        must be answered.** An entry is valued with a
        :class:`~...expression.column_types.column_types.ColumnBase` subclass,
        or refused with a typed fallback and a reason -- a missing key is an
        omission, not a decision.

    ``suggest_specific_column_types(request)``
        The backend's own vocabulary. Keys are Python types the framework does
        not model; the key set is disjoint from the framework-modelled keys.
        An empty table is a legitimate ``satisfied/absent`` answer.

    Both are methods, not class attributes, so the answer may depend on the
    server version or variant; both return fresh tables so a caller cannot mutate
    what later lookups will read.
    """

    def suggest_column_types(
        self, request: ColumnTypeRequest = _DEFAULT_COLUMN_TYPE_REQUEST
    ) -> ColumnTypeSuggestion: ...

    def suggest_specific_column_types(
        self, request: SpecificColumnTypeRequest = _DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST
    ) -> SpecificColumnTypeSuggestion: ...
