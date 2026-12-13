# src/rhosocial/activerecord/backend/impl/dummy/backend.py
"""
Dummy Backend for SQL generation without a real database connection.
"""


import logging
from typing import Any, List, Optional, Tuple

from rhosocial.activerecord.backend.base import StorageBackend, AsyncStorageBackend
from rhosocial.activerecord.backend.config import ConnectionConfig
from rhosocial.activerecord.backend.dialect import SQLDialectBase
from rhosocial.activerecord.backend.errors import DatabaseError
from rhosocial.activerecord.backend.type_adapter import SQLTypeAdapter
from rhosocial.activerecord.backend.transaction import TransactionManager, AsyncTransactionManager

from .dialect import DummyDialect
from .suggestion.data_adapter_suggestion import DummyDataAdapterSuggestionMixin
from .suggestion.specific_data_adapter_suggestion import DummySpecificDataAdapterSuggestionMixin


# Error message constants
DUMMY_BACKEND_ERROR_MSG = (
    "DummyBackend does not support real database operations. Did you forget to configure a concrete backend?"
)
ASYNC_DUMMY_BACKEND_ERROR_MSG = (
    "AsyncDummyBackend does not support real database operations. Did you forget to configure a concrete backend?"
)


class DummyBackend(DummyDataAdapterSuggestionMixin, DummySpecificDataAdapterSuggestionMixin, StorageBackend):
    """
    A dummy backend for ActiveRecord that generates SQL without connecting to a real database.
    All operations requiring a database connection will raise NotImplementedError.
    """

    def __init__(self, connection_config: Optional[ConnectionConfig] = None, **kwargs: Any) -> None:
        # Ensure a default logger for DummyBackend if not explicitly provided
        if "logger" not in kwargs:
            kwargs["logger"] = logging.getLogger("dummy_backend")
        super().__init__(connection_config=connection_config or ConnectionConfig(), **kwargs)
        self._dialect = DummyDialect()

    def get_type_adapters(self) -> List[SQLTypeAdapter]:
        """Dummy backends provide no adapters: the catalogue is explicitly empty."""
        return []

    @property
    def dialect(self) -> SQLDialectBase:
        return self._dialect

    def connect(self) -> None:
        raise NotImplementedError(DUMMY_BACKEND_ERROR_MSG)

    def disconnect(self) -> None:
        pass  # Disconnecting a dummy backend is a no-op

    def ping(self, reconnect: bool = True) -> bool:
        raise NotImplementedError(DUMMY_BACKEND_ERROR_MSG)

    def _handle_error(self, error: Exception) -> None:
        # Re-raise the NotImplementedError or any other error that occurred.
        # This backend doesn't map specific database errors.
        if isinstance(error, NotImplementedError):
            raise error
        raise DatabaseError(f"An unexpected error occurred in DummyBackend: {error}") from error

    def get_server_version(self) -> Tuple[int, int, int]:
        # Return a dummy version, as this backend doesn't connect to a real server.
        return (0, 0, 0)  # Indicates a dummy/mock version

    def introspect_and_adapt(self) -> None:
        """Introspect backend and adapt backend instance.

        For DummyBackend, no adaptation is needed as it doesn't connect to a real server.
        This method exists to satisfy the interface contract.
        """
        pass

    def _get_cursor(self) -> Any:
        raise NotImplementedError(DUMMY_BACKEND_ERROR_MSG)

    def _execute_query(self, cursor: Any, sql: str, params: Optional[Tuple]) -> Any:
        raise NotImplementedError(DUMMY_BACKEND_ERROR_MSG)

    def _handle_auto_commit(self) -> None:
        pass  # No real database, so no commit needed

    @property
    def transaction_manager(self) -> TransactionManager:
        raise NotImplementedError(DUMMY_BACKEND_ERROR_MSG)


# Async Dummy Backend
class AsyncDummyBackend(DummyDataAdapterSuggestionMixin, DummySpecificDataAdapterSuggestionMixin, AsyncStorageBackend):
    """
    An async dummy backend for ActiveRecord that generates SQL without connecting to a real database.
    All operations requiring a database connection will raise NotImplementedError.
    """

    def __init__(self, connection_config: Optional[ConnectionConfig] = None, **kwargs: Any) -> None:
        # Ensure a default logger for AsyncDummyBackend if not explicitly provided
        if "logger" not in kwargs:
            kwargs["logger"] = logging.getLogger("async_dummy_backend")
        super().__init__(connection_config=connection_config or ConnectionConfig(), **kwargs)
        self._dialect = DummyDialect()

    def get_type_adapters(self) -> List[SQLTypeAdapter]:
        """Dummy backends provide no adapters: the catalogue is explicitly empty."""
        return []

    @property
    def dialect(self) -> SQLDialectBase:
        return self._dialect

    async def connect(self) -> None:
        raise NotImplementedError(ASYNC_DUMMY_BACKEND_ERROR_MSG)

    async def disconnect(self) -> None:
        pass  # Disconnecting a dummy backend is a no-op

    async def ping(self, reconnect: bool = True) -> bool:
        raise NotImplementedError(ASYNC_DUMMY_BACKEND_ERROR_MSG)

    async def _handle_error(self, error: Exception) -> None:
        if isinstance(error, NotImplementedError):
            raise error
        raise DatabaseError(f"An unexpected error occurred in AsyncDummyBackend: {error}") from error

    async def get_server_version(self) -> Tuple[int, int, int]:
        return (0, 0, 0)

    async def introspect_and_adapt(self) -> None:
        """Introspect backend and adapt backend instance.

        For AsyncDummyBackend, no adaptation is needed as it doesn't connect to a real server.
        This method exists to satisfy the interface contract.
        """
        pass

    async def _get_cursor(self) -> Any:
        raise NotImplementedError(ASYNC_DUMMY_BACKEND_ERROR_MSG)

    async def _execute_query(self, cursor: Any, sql: str, params: Optional[Tuple]) -> Any:
        raise NotImplementedError(ASYNC_DUMMY_BACKEND_ERROR_MSG)

    async def _handle_auto_commit(self) -> None:
        pass  # No real database, so no commit needed

    @property
    def transaction_manager(self) -> AsyncTransactionManager:
        raise NotImplementedError(ASYNC_DUMMY_BACKEND_ERROR_MSG)
