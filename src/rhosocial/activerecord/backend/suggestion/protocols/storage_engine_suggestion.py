# src/rhosocial/activerecord/backend/suggestion/protocols/storage_engine_suggestion.py
"""StorageEngineSuggestionSupport -- the storage engine a backend recommends."""

from typing import Protocol, runtime_checkable

from ..definitions.table_options import StorageEngineRequest, StorageEngineSuggestion



#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_STORAGE_ENGINE_REQUEST = StorageEngineRequest()

@runtime_checkable
class StorageEngineSuggestionSupport(Protocol):
    """A dialect's preferred storage engine for a table shape."""

    def suggest_storage_engine(
        self, request: StorageEngineRequest = _DEFAULT_STORAGE_ENGINE_REQUEST
    ) -> StorageEngineSuggestion:
        """Return the engine profile this dialect recommends, or a refusal."""
        ...  # pragma: no cover
