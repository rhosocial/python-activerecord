# src/rhosocial/activerecord/backend/suggestion/protocols/data_type_suggestion.py
"""DataTypeSuggestionSupport -- the DDL-side type suggestion (second layer).

The core declares only the shape of the answer: a table keyed by the 26
framework-modelled Python types (``FRAMEWORK_PYTHON_TYPES``), each mapped to
the ``DataType`` a bare field should be declared with. Every key must be
answered -- the framework promises a bare field always has a declaration.

Each backend supplies its own table keyed by FRAMEWORK_PYTHON_TYPES; the core
supplies no implementation. The suggestion is a value (a ``DataType``), not
SQL -- formatting stays in the capability-side ``DataTypeSupport``.
"""

from typing import Protocol, runtime_checkable

from ..definitions.data_types import (
    DataTypeRequest,
    DataTypeSuggestion,
    SpecificDataTypeRequest,
    SpecificDataTypeSuggestion,
    SubstituteTypeRequest,
    SubstituteTypeSuggestion,
)



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_TYPE_REQUEST = DataTypeRequest()
_DEFAULT_SUBSTITUTE_TYPE_REQUEST = SubstituteTypeRequest()
_DEFAULT_SPECIFIC_DATA_TYPE_REQUEST = SpecificDataTypeRequest()

@runtime_checkable
class DataTypeSuggestionSupport(Protocol):
    """The storage-type suggestion table for the framework-committed types."""

    def suggest_data_types(
        self, request: DataTypeRequest = _DEFAULT_DATA_TYPE_REQUEST
    ) -> DataTypeSuggestion:
        """The declaration suggested for each framework-modelled type.

        Keys must cover ``FRAMEWORK_PYTHON_TYPES`` (26 entries); every key must
        be answered. Return a fresh table; values are read-only templates.
        """
        ...  # pragma: no cover

    def suggest_substitute_types(
        self, request: SubstituteTypeRequest = _DEFAULT_SUBSTITUTE_TYPE_REQUEST
    ) -> SubstituteTypeSuggestion:
        """Concept-name -> class this backend stores when it cannot render the concept."""
        ...  # pragma: no cover

    def suggest_specific_data_types(
        self, request: SpecificDataTypeRequest = _DEFAULT_SPECIFIC_DATA_TYPE_REQUEST
    ) -> SpecificDataTypeSuggestion:
        """Suggestions for this backend's own Python types."""
        ...  # pragma: no cover
