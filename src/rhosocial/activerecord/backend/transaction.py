# src/rhosocial/activerecord/backend/transaction.py
"""
Transaction management for both synchronous and asynchronous backends.

To support async operations and maximize code reuse, this file was refactored to use
a base class for shared logic:

1.  **TransactionManagerBase**: Contains all the non-I/O logic for managing
    transaction state, nesting levels, and savepoints. This logic is identical
    for both sync and async operations.

2.  **TransactionManager**: The synchronous transaction manager, which inherits from
    `TransactionManagerBase` and implements the synchronous, I/O-bound `_do_*` methods
    by delegating to `backend.execute()`.

3.  **AsyncTransactionManager**: The asynchronous transaction manager, which also
    inherits from `TransactionManagerBase` and implements the asynchronous `_do_*`
    methods using `async def` and `await backend.execute()`.

This structure ensures that the complex state management of nested transactions is
written only once and shared, reducing duplication and potential for bugs.
"""

import asyncio
import logging
import threading
import time
from abc import ABC
from contextlib import contextmanager, asynccontextmanager
from enum import Enum, auto
from typing import Optional, Generator, AsyncGenerator, Tuple, Callable, Dict, List, TYPE_CHECKING

from .errors import (
    TransactionError,
    IsolationLevelError,
    UnsupportedIsolationLevelError,
)
from ..logging.defaults import _LOGGER_TRANSACTION
from ..logging.events import LogEvent, log_event
from ..logging.mixin import BackendLoggingMixin

if TYPE_CHECKING:
    from .base import StorageBackend, AsyncStorageBackend


class IsolationLevel(Enum):
    """Database transaction isolation levels.

    Defines the standard SQL levels plus ``SNAPSHOT``, the engine-managed
    snapshot level some servers spell explicitly (Firebird, SQL Server) and
    others provide as their only transaction behaviour (BigQuery).

    - READ_UNCOMMITTED: Lowest isolation, allows dirty reads
    - READ_COMMITTED: Prevents dirty reads
    - REPEATABLE_READ: Prevents non-repeatable reads
    - SERIALIZABLE: Highest isolation, prevents phantom reads
    - SNAPSHOT: Each transaction reads a consistent snapshot taken at its start
    """

    READ_UNCOMMITTED = auto()
    READ_COMMITTED = auto()
    REPEATABLE_READ = auto()
    SERIALIZABLE = auto()
    SNAPSHOT = auto()


class TransactionMode(Enum):
    """Transaction access mode.

    Defines the access mode for a transaction:
    - READ_WRITE: Transaction can read and write data (default)
    - READ_ONLY: Transaction can only read data, no modifications allowed

    Note: READ_ONLY is a transaction mode, not an isolation level.
    It can be combined with any isolation level.
    """

    READ_WRITE = auto()
    READ_ONLY = auto()


class TransactionState(Enum):
    """Transaction states"""

    INACTIVE = auto()
    ACTIVE = auto()
    COMMITTED = auto()
    ROLLED_BACK = auto()
    #: A commit/rollback statement failed (typically because the connection
    #: died). The server has already rolled the old session's work back, so the
    #: manager must not let the caller continue as if the transaction were
    #: still open; only an explicit rollback or a new begin clears it.
    FAILED = auto()


class TransactionEvent(Enum):
    """Lifecycle events for transactions.

    These events fire at the outermost transaction boundary only; nested
    savepoint commits and `rollback_to()` operations do NOT trigger
    `BEFORE_COMMIT` / `AFTER_COMMIT` / `BEFORE_ROLLBACK` / `AFTER_ROLLBACK`
    because they are not real transaction-level state transitions.

    - BEFORE_COMMIT:    outermost `commit()` is about to issue COMMIT
    - AFTER_COMMIT:     outermost `_do_commit()` succeeded
    - BEFORE_ROLLBACK:  outermost `rollback()` is about to issue ROLLBACK
    - AFTER_ROLLBACK:   outermost `_do_rollback()` succeeded

    Event handlers are registered on a `TransactionManager` instance via
    `on()` / `off()` and invoked via `_trigger_event()`. Handler signature:

    ``handler(manager: TransactionManager, **kwargs) -> None``

    Sync handlers are accepted on `AsyncTransactionManager` too;
    they are called normally. Coroutine handlers are intentionally NOT
    auto-awaited - registering a coroutine function on a sync manager
    will receive the coroutine object without awaiting, which is the
    caller's responsibility to detect and avoid. This keeps the
    TransactionEvent surface simple and side-effect-free for sync use.

    Async handlers SHOULD be registered only on AsyncTransactionManager;
    awaiting is performed in AsyncTransactionManager._trigger_event().
    """

    BEFORE_COMMIT = auto()
    AFTER_COMMIT = auto()
    BEFORE_ROLLBACK = auto()
    AFTER_ROLLBACK = auto()


def _isolation_name(level) -> Optional[str]:
    """Return the lowercase isolation-level name used in event fields."""
    if level is None:
        return None
    name = getattr(level, "name", None)
    return name.lower() if name else str(level)


class TransactionManagerBase(ABC):
    """Base class for transaction managers, containing shared non-I/O logic.

    Attributes:
        _backend: Storage backend instance.
        _transaction_level: Current nesting level of transactions.
        _isolation_level: Current isolation level setting.
        _transaction_mode: Current transaction mode (READ_WRITE or READ_ONLY).
    """

    def __init__(self, backend: "StorageBackend", logger=None):
        self._backend = backend
        self._transaction_level = 0
        self._savepoint_prefix = "SP"
        self._isolation_level: Optional[IsolationLevel] = None
        self._transaction_mode: TransactionMode = TransactionMode.READ_WRITE
        self._logger = logger or self._get_logging_config().get_logger(_LOGGER_TRANSACTION)
        self._savepoint_count = 0  # Track savepoint count
        self._active_savepoints = []  # Track active savepoints
        self._state = TransactionState.INACTIVE  # Track transaction state
        # Set when a commit or rollback failed: the connection may be dead and
        # the server may already have rolled the work back. Cleared by a
        # successful outermost end or by an explicit reconnect.
        self._failed = False
        # Per-instance transaction lifecycle event handlers.
        # Lazily initialised on first `on()` registration; absent attribute
        # means "no handlers" so the_hot path (`commit()`/`rollback()`)
        # can skip event dispatch entirely without dict lookups.
        self._event_handlers: Dict[TransactionEvent, List[Callable]] = {}

    def on(self, event: TransactionEvent, handler: Callable) -> None:
        """Register a transaction lifecycle event handler.

        Args:
            event: One of :class:`TransactionEvent` (BEFORE_COMMIT,
                AFTER_COMMIT, BEFORE_ROLLBACK, AFTER_ROLLBACK).
            handler: A callable ``handler(manager, **kwargs)``. On sync
                managers the callable is invoked synchronously; on
                async managers coroutines are awaited automatically.

        Handlers are stored per TransactionManager instance. To attach
        handlers that fire even when ``backend.transaction_manager``
        lazily re-creates the manager on a fresh backend, register after
        acquire / on each backend creation.
        """
        if not isinstance(event, TransactionEvent):
            raise TypeError(f"event must be TransactionEvent, got {type(event).__name__}")
        if not callable(handler):
            raise TypeError(f"handler must be callable, got {type(handler).__name__}")
        self._event_handlers.setdefault(event, []).append(handler)

    def off(self, event: TransactionEvent, handler: Callable) -> None:
        """Remove a previously-registered handler.

        No-op if the handler is not registered for ``event``.
        """
        if not isinstance(event, TransactionEvent):
            raise TypeError(f"event must be TransactionEvent, got {type(event).__name__}")
        handlers = self._event_handlers.get(event)
        if handlers and handler in handlers:
            handlers.remove(handler)

    def _trigger_event(self, event: TransactionEvent, **kwargs) -> None:
        """Invoke all handlers registered for ``event``.

        Order is registration order. Exceptions raised by handlers are
        allowed to propagate: a failing handler aborts the surrounding
        commit/rollback flow at the point of dispatch, which keeps
        transaction state predictable (failed BEFORE_COMMIT aborts the
        commit before _do_commit() executes; failed AFTER_COMMIT has
        already had _do_commit() succeed, so the transaction is
        committed but user code receives the exception).
        """
        handlers = self._event_handlers.get(event)
        if not handlers:
            return
        for handler in list(handlers):
            handler(self, **kwargs)

    def _get_logging_config(self):
        config = getattr(self._backend, "_logging_config", None)
        if isinstance(config, BackendLoggingMixin.__logging_config__.__class__):
            return config
        return BackendLoggingMixin.__logging_config__

    @property
    def backend(self):
        """Get the storage backend."""
        return self._backend

    @property
    def dialect(self):
        """Get the SQL dialect from backend."""
        return self._backend.dialect

    @property
    def logger(self):
        """Get the current logger"""
        return self._logger

    @logger.setter
    def logger(self, logger: Optional[logging.Logger]) -> None:
        """Set the logger for this transaction manager"""
        if logger is not None and not isinstance(logger, logging.Logger):
            raise ValueError("logger must be an instance of logging.Logger")
        self._logger = logger or self._get_logging_config().get_logger(_LOGGER_TRANSACTION)

    def log(self, level: int, msg: str, *args, **kwargs) -> None:
        """Log message with specified level.

        Args:
            level: Log level (e.g., logging.INFO)
            msg: Message to log
            *args: Additional args for logger
            **kwargs: Additional kwargs for logger
        """
        if self._logger:
            self._logger.log(level, msg, *args, **kwargs)

    @property
    def is_active(self) -> bool:
        """Check if the transaction is currently active

        The transaction is considered active if:
        1. The transaction level is greater than 0, and
        2. The state is ACTIVE

        This maintains backward compatibility with tests that directly modify
        _transaction_level for testing purposes.
        """
        return self._transaction_level > 0

    @property
    def is_failed(self) -> bool:
        """Whether a commit or rollback failed and left the state unresolved.

        A failed manager refuses to begin or commit again: the connection may
        be dead and the server may already have rolled the work back, so
        continuing would let a later statement auto-commit outside the
        caller's transaction. ``rollback()`` (or an explicit reconnect) is the
        way out.
        """
        return self._failed or self._state is TransactionState.FAILED

    @property
    def transaction_level(self) -> int:
        """Get the current transaction nesting level"""
        return self._transaction_level

    @property
    def state(self) -> TransactionState:
        """Get the current transaction state"""
        return self._state

    @property
    def isolation_level(self) -> Optional[IsolationLevel]:
        """Get the current transaction isolation level"""
        return self._isolation_level

    def _validate_isolation_level(self, level: Optional[IsolationLevel]) -> None:
        """Refuse a level the dialect does not claim, instead of downgrading it.

        The check is a capability question, so the dialect answers it; this
        method only applies the answer. A dialect without the protocol keeps
        the historical behaviour (no validation).
        """
        if level is None:
            return
        from .suggestion.definitions.isolation_levels import (
            IsolationLevelsRequest,
            IsolationVerdict,
        )
        from .suggestion.efficiency_resolution import resolve_isolation_levels
        from .suggestion.protocols import IsolationLevelsSuggestionSupport

        if not isinstance(self.dialect, IsolationLevelsSuggestionSupport):
            return
        resolution = resolve_isolation_levels(
            self.dialect,
            IsolationLevelsRequest(preferred=level, strict=True),
        )
        if not resolution.implemented:
            return
        answer = resolution.answer
        if answer.verdict(level) is IsolationVerdict.LISTED:
            return
        alternatives = ", ".join(item.name for item in answer.alternatives) or "none"
        raise UnsupportedIsolationLevelError(
            level.name,
            type(self.dialect).__name__,
            message=(
                f"supported alternatives: {alternatives}; "
                f"reason: {answer.reason or 'not stated'}"
            ),
        )

    @isolation_level.setter
    def isolation_level(self, level: Optional[IsolationLevel]):
        """Set the transaction isolation level

        Args:
            level: The isolation level to be set

        Raises:
            IsolationLevelError: If attempting to change isolation level while transaction is active
        """
        self.log(logging.DEBUG, f"Setting isolation level to {level}")
        if self.is_active:
            self.log(logging.DEBUG, "Cannot change isolation level during active transaction")
            raise IsolationLevelError("Cannot change isolation level during active transaction")
        self._validate_isolation_level(level)
        self._isolation_level = level

    @property
    def transaction_mode(self) -> TransactionMode:
        """Get the current transaction mode"""
        return self._transaction_mode

    @transaction_mode.setter
    def transaction_mode(self, mode: TransactionMode):
        """Set the transaction mode

        Args:
            mode: The transaction mode to be set (READ_WRITE or READ_ONLY)

        Raises:
            TransactionError: If attempting to change mode while transaction is active
        """
        self.log(logging.DEBUG, f"Setting transaction mode to {mode}")
        if self.is_active:
            self.log(logging.DEBUG, "Cannot change transaction mode during active transaction")
            raise TransactionError("Cannot change transaction mode during active transaction")
        self._transaction_mode = mode

    def _get_savepoint_name(self, level: int) -> str:
        """Generate savepoint name

        Args:
            level: Transaction nesting level

        Returns:
            str: The generated savepoint name
        """
        return f"{self._savepoint_prefix}_{level}"

    def _build_begin_sql(self) -> Tuple[str, tuple]:
        """Format BEGIN TRANSACTION SQL with the expression system.

        This method creates a BeginTransactionStatement and delegates
        SQL generation to the backend's dialect.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from .expression.statements.transaction import BeginTransactionStatement

        expr = BeginTransactionStatement(self._backend.dialect)

        if self._isolation_level is not None:
            expr.with_isolation_level(self._isolation_level)

        if self._transaction_mode == TransactionMode.READ_ONLY:
            expr.read_only()

        return expr.to_sql()

    def _build_commit_sql(self) -> Tuple[str, tuple]:
        """Format COMMIT SQL with the expression system.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from .expression.statements.transaction import CommitStatement

        expr = CommitStatement(self._backend.dialect)
        return expr.to_sql()

    def _build_rollback_sql(self, savepoint: Optional[str] = None) -> Tuple[str, tuple]:
        """Format ROLLBACK SQL with the expression system.

        Args:
            savepoint: Optional savepoint name to rollback to.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from .expression.statements.transaction import RollbackStatement

        expr = RollbackStatement(self._backend.dialect)
        if savepoint:
            expr.to_savepoint(savepoint)
        return expr.to_sql()

    def _build_savepoint_sql(self, name: str) -> Tuple[str, tuple]:
        """Format SAVEPOINT SQL with the expression system.

        Args:
            name: Savepoint name.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from .expression.statements.transaction import SavepointStatement

        expr = SavepointStatement(self._backend.dialect, name)
        return expr.to_sql()

    def _build_release_savepoint_sql(self, name: str) -> Tuple[str, tuple]:
        """Format RELEASE SAVEPOINT SQL with the expression system.

        Args:
            name: Savepoint name.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from .expression.statements.transaction import ReleaseSavepointStatement

        expr = ReleaseSavepointStatement(self._backend.dialect, name)
        return expr.to_sql()


class TransactionManager(TransactionManagerBase):
    """Synchronous transaction manager implementing nested transactions.

    Features:
    - Nested transaction support using save-points
    - Isolation level management
    - Context manager interface for 'with' statement
    - Automatic rollback on exceptions
    - Executes SQL via backend.execute()
    """

    def __init__(self, backend: "StorageBackend", logger=None):
        super().__init__(backend, logger)
        self._owner_thread = None  # Which thread owns the transaction

    def _do_begin(self) -> None:
        """Begin a new transaction via backend.execute()."""
        sql, params = self._build_begin_sql()
        self._backend.execute(sql, params)

    def _do_commit(self) -> None:
        """Commit the current transaction via backend.execute()."""
        sql, params = self._build_commit_sql()
        self._backend.execute(sql, params)

    def _do_rollback(self) -> None:
        """Rollback the current transaction via backend.execute()."""
        sql, params = self._build_rollback_sql()
        self._backend.execute(sql, params)

    def _do_create_savepoint(self, name: str) -> None:
        """Create a savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_savepoint_sql(name)
        self._backend.execute(sql, params)

    def _do_release_savepoint(self, name: str) -> None:
        """Release a savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_release_savepoint_sql(name)
        self._backend.execute(sql, params)

    def _do_rollback_savepoint(self, name: str) -> None:
        """Rollback to a specified savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_rollback_sql(savepoint=name)
        self._backend.execute(sql, params)

    def supports_savepoint(self) -> bool:
        """Check if savepoints are supported.

        Returns:
            bool: True if savepoints are supported, False otherwise
        """
        return self._backend.dialect.supports_savepoint()

    def begin(self) -> None:
        """Begin a transaction or create a savepoint

        For nested calls, creates a savepoint instead of starting a new transaction.

        A transaction belongs to the thread that opened it, and only that thread
        may nest it. A second thread driving the same connection would interleave
        ``BEGIN``/``COMMIT`` and make the level bookkeeping meaningless; the
        damage only shows up later as ``No active transaction to commit``, far
        from the cause.

        Raises:
            TransactionError: If begin operation fails, or another thread owns
                this connection's transaction.
        """
        owner = threading.get_ident()
        if (
            self._transaction_level > 0
            and self._owner_thread is not None
            and self._owner_thread != owner
        ):
            raise TransactionError(
                "this connection's transaction is owned by another thread; one "
                "connection cannot serve two concurrent transactions. Give each "
                "thread its own backend."
            )
        if self._transaction_level == 0:
            self._owner_thread = owner

        self.log(logging.DEBUG, f"Beginning transaction (level {self._transaction_level})")

        try:
            # Increment transaction level FIRST to prevent auto-commit during _do_begin()
            # This ensures that execute() will see in_transaction=True
            self._transaction_level += 1

            if self._transaction_level == 1:
                # Start actual transaction (now that level is 1, auto-commit won't trigger)
                start_time = time.perf_counter()
                self._do_begin()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_BEGIN,
                    isolation=_isolation_name(self._isolation_level),
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.ACTIVE
            else:
                # Create savepoint for nested transaction
                savepoint_name = self._get_savepoint_name(self._transaction_level - 1)
                self.log(logging.DEBUG, f"Creating savepoint {savepoint_name} for nested transaction")
                self._do_create_savepoint(savepoint_name)
                self._active_savepoints.append(savepoint_name)

            self.log(logging.DEBUG, f"Transaction begun at level {self._transaction_level}")
        except Exception as e:
            # Decrement level on failure since we incremented it first
            self._transaction_level -= 1
            error_msg = f"Failed to begin transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    def commit(self) -> None:
        """Commit the current transaction or release the current savepoint

        For nested transactions, releases the savepoint.
        For the outermost transaction, performs a real commit.

        Raises:
            TransactionError: If no active transaction or commit fails
        """
        self.log(logging.DEBUG, f"Committing transaction (level {self._transaction_level})")

        if self._state is TransactionState.FAILED:
            raise TransactionError(
                "the transaction has failed after a commit/rollback error; "
                "roll it back before committing again"
            )

        if not self.is_active:
            error_msg = "No active transaction to commit"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            # Store current level before decrementing
            current_level = self._transaction_level
            self._transaction_level -= 1

            if current_level <= 1:  # Was outermost transaction
                # Commit actual transaction
                # Fire BEFORE_COMMIT before _do_commit() executes. A handler
                # raising here aborts the commit; the transaction remains
                # active and the transaction level has already been decremented
                # by this point - the except block restores it on raise.
                self._trigger_event(
                    TransactionEvent.BEFORE_COMMIT,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
                start_time = time.perf_counter()
                self._do_commit()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_COMMIT,
                    isolation=_isolation_name(self._isolation_level),
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.COMMITTED
                # Reset savepoint tracking
                self._savepoint_count = 0
                self._active_savepoints = []
                # Fire AFTER_COMMIT only after _do_commit() succeeded.
                self._trigger_event(
                    TransactionEvent.AFTER_COMMIT,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
            else:
                # Release savepoint for inner transaction
                if self._active_savepoints:
                    savepoint_name = self._active_savepoints.pop()
                    self.log(logging.DEBUG, f"Releasing savepoint {savepoint_name} for nested transaction")
                    self._do_release_savepoint(savepoint_name)
                else:
                    # No active savepoint but in nested transaction - abnormal state
                    self.log(logging.WARNING, "No savepoint found for commit, continuing")

            # Update state if no more active transactions
            if self._transaction_level == 0:
                self._state = TransactionState.INACTIVE
                # The outermost transaction ended: the connection is free for
                # another thread to use.
                self._owner_thread = None

            self.log(logging.DEBUG, f"Transaction committed, new level: {self._transaction_level}")
        except Exception as e:
            error_msg = f"Failed to commit transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            # Restore transaction level on failure
            self._transaction_level += 1
            # A failed commit means the session's fate is unknown: mark the
            # transaction failed so the caller cannot continue silently.
            self._state = TransactionState.FAILED
            raise TransactionError(error_msg) from e

    def rollback(self) -> None:
        """Rollback the current transaction or to the current savepoint

        For nested transactions, rolls back to the savepoint.
        For the outermost transaction, performs a real rollback.

        Raises:
            TransactionError: If no active transaction or rollback fails
        """
        self.log(logging.DEBUG, f"Rolling back transaction (level {self._transaction_level})")

        if not self.is_active:
            error_msg = "No active transaction to rollback"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            # Store current level before decrementing
            current_level = self._transaction_level
            self._transaction_level -= 1

            if current_level <= 1:  # Was outermost transaction
                # Rollback actual transaction
                # Fire BEFORE_ROLLBACK before _do_rollback() executes. A
                # handler raising here aborts the rollback; the transaction
                # remains active and the except block restores the level.
                self._trigger_event(
                    TransactionEvent.BEFORE_ROLLBACK,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
                start_time = time.perf_counter()
                self._do_rollback()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_ROLLBACK,
                    reason="requested",
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.ROLLED_BACK
                # Reset savepoint tracking
                self._savepoint_count = 0
                self._active_savepoints = []
                # Fire AFTER_ROLLBACK only after _do_rollback() succeeded.
                self._trigger_event(
                    TransactionEvent.AFTER_ROLLBACK,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
            else:
                # Rollback to savepoint for inner transaction
                if self._active_savepoints:
                    savepoint_name = self._active_savepoints.pop()
                    self.log(logging.DEBUG, f"Rolling back to savepoint {savepoint_name} for nested transaction")
                    self._do_rollback_savepoint(savepoint_name)
                else:
                    # No active savepoint but in nested transaction - abnormal state
                    self.log(logging.WARNING, "No savepoint found for rollback, continuing")

            # Update state if no more active transactions
            if self._transaction_level == 0:
                self._state = TransactionState.INACTIVE
                self._owner_thread = None

            self.log(logging.DEBUG, f"Transaction rolled back, new level: {self._transaction_level}")
        except Exception as e:
            error_msg = f"Failed to rollback transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            # Restore transaction level on failure
            self._transaction_level += 1
            self._state = TransactionState.FAILED
            raise TransactionError(error_msg) from e

    def savepoint(self, name: Optional[str] = None) -> str:
        """Create a savepoint with an optional name or auto-generated name

        Args:
            name: Optional savepoint name, auto-generated if None

        Returns:
            str: The name of the created savepoint

        Raises:
            TransactionError: If not in a transaction or savepoint creation fails
        """
        self.log(logging.DEBUG, f"Creating savepoint (name: {name})")

        if not self.is_active:
            error_msg = "Cannot create savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            # Generate name if not provided
            if name is None:
                self._savepoint_count += 1
                name = f"{self._savepoint_prefix}_{self._savepoint_count}"

            self.log(logging.DEBUG, f"Creating savepoint: {name}")
            self._do_create_savepoint(name)
            self._active_savepoints.append(name)
            return name
        except Exception as e:
            error_msg = f"Failed to create savepoint: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    def release(self, name: str) -> None:
        """Release a savepoint

        Args:
            name: Savepoint name to release

        Raises:
            TransactionError: If not in a transaction, invalid savepoint name,
                or savepoint release fails
        """
        self.log(logging.DEBUG, f"Releasing savepoint: {name}")

        if not self.is_active:
            error_msg = "Cannot release savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        if name not in self._active_savepoints:
            error_msg = f"Invalid savepoint name: {name}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            self.log(logging.DEBUG, f"Releasing savepoint: {name}")
            self._do_release_savepoint(name)
            self._active_savepoints.remove(name)
        except Exception as e:
            error_msg = f"Failed to release savepoint {name}: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    def rollback_to(self, name: str) -> None:
        """Rollback to a savepoint

        Args:
            name: Savepoint name to rollback to

        Raises:
            TransactionError: If not in a transaction, invalid savepoint name,
                or savepoint rollback fails
        """
        self.log(logging.DEBUG, f"Rolling back to savepoint: {name}")

        if not self.is_active:
            error_msg = "Cannot rollback to savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        if name not in self._active_savepoints:
            error_msg = f"Invalid savepoint name: {name}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            self.log(logging.DEBUG, f"Rolling back to savepoint: {name}")
            self._do_rollback_savepoint(name)

            # Remove all savepoints created after this one
            index = self._active_savepoints.index(name)
            self._active_savepoints = self._active_savepoints[: index + 1]
            self.log(logging.DEBUG, f"Active savepoints after rollback: {self._active_savepoints}")
        except Exception as e:
            error_msg = f"Failed to rollback to savepoint {name}: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    @contextmanager
    def transaction(
        self,
        isolation_level: Optional[IsolationLevel] = None,
        mode: Optional[TransactionMode] = None,
    ) -> Generator[None, None, None]:
        """Context manager for transaction blocks.

        Args:
            isolation_level: Optional isolation level for this transaction.
                If not specified, uses the currently set isolation level.
            mode: Optional transaction mode (READ_WRITE or READ_ONLY).
                If not specified, uses the currently set mode.

        Usage:
            with manager.transaction():
                # Operations within transaction

            with manager.transaction(isolation_level=IsolationLevel.SERIALIZABLE):
                # Transaction with specific isolation level

            with manager.transaction(mode=TransactionMode.READ_ONLY):
                # Read-only transaction
        """
        # Save current settings
        original_isolation_level = self._isolation_level
        original_mode = self._transaction_mode

        # Apply new settings if provided
        if isolation_level is not None:
            self._validate_isolation_level(isolation_level)
            self._isolation_level = isolation_level
        if mode is not None:
            self._transaction_mode = mode

        try:
            self.begin()
            yield
            self.commit()
        except BaseException:
            # Only the owner may roll back: a refusal raised by ``begin()`` in
            # another thread must not destroy the owner's transaction.
            if self.is_active and self._owner_thread == threading.get_ident():
                self.rollback()
            raise
        finally:
            # Restore original settings
            self._isolation_level = original_isolation_level
            self._transaction_mode = original_mode


class AsyncTransactionManager(TransactionManagerBase):
    """Asynchronous transaction manager implementing nested transactions.

    Features:
    - Nested transaction support using save-points
    - Isolation level management
    - Context manager interface for 'async with' statement
    - Automatic rollback on exceptions
    - Executes SQL via await backend.execute()
    """

    def __init__(self, backend: "AsyncStorageBackend", logger=None):
        super().__init__(backend, logger)
        self._owner_task = None  # Track which async task owns the transaction

    def on(self, event: TransactionEvent, handler: Callable) -> None:
        """Register a transaction lifecycle event handler (async-aware).

        Same registration semantics as the sync base method; both sync
        callables and coroutine functions are accepted. Coroutine
        functions are awaited automatically when dispatched by
        :meth:`_trigger_event`.
        """
        super().on(event, handler)

    def off(self, event: TransactionEvent, handler: Callable) -> None:
        super().off(event, handler)

    async def _trigger_event(self, event: TransactionEvent, **kwargs) -> None:
        """Dispatch handlers, awaiting coroutines returned by async handlers.

        Sync handlers are called normally; coroutine results are
        awaited so I/O performed inside them (e.g. cache invalidation
        post-commit) actually runs. Exceptions from handlers propagate
        out, same contract as the sync base method.
        """
        import inspect

        handlers = self._event_handlers.get(event)
        if not handlers:
            return
        for handler in list(handlers):
            result = handler(self, **kwargs)
            if inspect.isawaitable(result):
                await result

    async def _do_begin(self) -> None:
        """Begin a new transaction via backend.execute()."""
        sql, params = self._build_begin_sql()
        await self._backend.execute(sql, params)

    async def _do_commit(self) -> None:
        """Commit the current transaction via backend.execute()."""
        sql, params = self._build_commit_sql()
        await self._backend.execute(sql, params)

    async def _do_rollback(self) -> None:
        """Rollback the current transaction via backend.execute()."""
        sql, params = self._build_rollback_sql()
        await self._backend.execute(sql, params)

    async def _do_create_savepoint(self, name: str) -> None:
        """Create a savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_savepoint_sql(name)
        await self._backend.execute(sql, params)

    async def _do_release_savepoint(self, name: str) -> None:
        """Release a savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_release_savepoint_sql(name)
        await self._backend.execute(sql, params)

    async def _do_rollback_savepoint(self, name: str) -> None:
        """Rollback to a specified savepoint via backend.execute().

        Args:
            name: Name of the savepoint
        """
        sql, params = self._build_rollback_sql(savepoint=name)
        await self._backend.execute(sql, params)

    async def supports_savepoint(self) -> bool:
        """Check if savepoints are supported.

        Returns:
            bool: True if savepoints are supported, False otherwise
        """
        return self._backend.dialect.supports_savepoint()

    async def begin(self) -> None:
        """Begin a transaction or create a savepoint.

        A transaction belongs to the task that opened it, and only that task may
        nest it (nesting becomes a savepoint). A second task driving the same
        connection would interleave ``BEGIN``/``COMMIT`` and make the level
        bookkeeping meaningless; the damage only shows up later as
        ``No active transaction to commit``, far from the cause.
        """
        owner = asyncio.current_task()
        if (
            self._transaction_level > 0
            and self._owner_task is not None
            and self._owner_task is not owner
        ):
            raise TransactionError(
                "this connection's transaction is owned by another task; one "
                "connection cannot serve two concurrent transactions. Give each "
                "task its own connection (AsyncBackendPool.connection() or "
                "AsyncBackendPool.transaction()) or its own backend."
            )
        if self._transaction_level == 0:
            self._owner_task = owner

        self.log(logging.DEBUG, f"Beginning transaction (level {self._transaction_level})")

        try:
            # Increment transaction level FIRST to prevent auto-commit during _do_begin()
            self._transaction_level += 1

            if self._transaction_level == 1:
                start_time = time.perf_counter()
                await self._do_begin()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_BEGIN,
                    isolation=_isolation_name(self._isolation_level),
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.ACTIVE
            else:
                savepoint_name = self._get_savepoint_name(self._transaction_level - 1)
                self.log(logging.DEBUG, f"Creating savepoint {savepoint_name} for nested transaction")
                await self._do_create_savepoint(savepoint_name)
                self._active_savepoints.append(savepoint_name)

            self.log(logging.DEBUG, f"Transaction begun at level {self._transaction_level}")
        except Exception as e:
            # Decrement level on failure since we incremented it first
            self._transaction_level -= 1
            error_msg = f"Failed to begin transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    async def commit(self) -> None:
        """Commit the current transaction or release the current savepoint"""
        self.log(logging.DEBUG, f"Committing transaction (level {self._transaction_level})")

        if not self.is_active:
            error_msg = "No active transaction to commit"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            current_level = self._transaction_level
            self._transaction_level -= 1

            if current_level <= 1:
                # Fire BEFORE_COMMIT before _do_commit() (see sync variant
                # for the rationale around handler exceptions).
                await self._trigger_event(
                    TransactionEvent.BEFORE_COMMIT,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
                start_time = time.perf_counter()
                await self._do_commit()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_COMMIT,
                    isolation=_isolation_name(self._isolation_level),
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.COMMITTED
                self._savepoint_count = 0
                self._active_savepoints = []
                await self._trigger_event(
                    TransactionEvent.AFTER_COMMIT,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
            else:
                if self._active_savepoints:
                    savepoint_name = self._active_savepoints.pop()
                    self.log(logging.DEBUG, f"Releasing savepoint {savepoint_name} for nested transaction")
                    await self._do_release_savepoint(savepoint_name)
                else:
                    self.log(logging.WARNING, "No savepoint found for commit, continuing")

            if self._transaction_level == 0:
                self._state = TransactionState.INACTIVE
                # The outermost transaction ended: the connection is free for
                # another task to use.
                self._owner_task = None

            self.log(logging.DEBUG, f"Transaction committed, new level: {self._transaction_level}")
        except Exception as e:
            error_msg = f"Failed to commit transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            self._transaction_level += 1
            raise TransactionError(error_msg) from e

    async def rollback(self) -> None:
        """Rollback the current transaction or to the current savepoint"""
        self.log(logging.DEBUG, f"Rolling back transaction (level {self._transaction_level})")

        if not self.is_active:
            error_msg = "No active transaction to rollback"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            current_level = self._transaction_level
            self._transaction_level -= 1

            if current_level <= 1:
                await self._trigger_event(
                    TransactionEvent.BEFORE_ROLLBACK,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
                start_time = time.perf_counter()
                await self._do_rollback()
                duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
                log_event(
                    self._logger,
                    LogEvent.TRANSACTION_ROLLBACK,
                    reason="requested",
                    duration_ms=duration_ms,
                )
                self._state = TransactionState.ROLLED_BACK
                self._savepoint_count = 0
                self._active_savepoints = []
                await self._trigger_event(
                    TransactionEvent.AFTER_ROLLBACK,
                    transaction_level=current_level,
                    isolation_level=self._isolation_level,
                    transaction_mode=self._transaction_mode,
                )
            else:
                if self._active_savepoints:
                    savepoint_name = self._active_savepoints.pop()
                    self.log(logging.DEBUG, f"Rolling back to savepoint {savepoint_name} for nested transaction")
                    await self._do_rollback_savepoint(savepoint_name)
                else:
                    self.log(logging.WARNING, "No savepoint found for rollback, continuing")

            if self._transaction_level == 0:
                self._state = TransactionState.INACTIVE

            self.log(logging.DEBUG, f"Transaction rolled back, new level: {self._transaction_level}")
        except Exception as e:
            error_msg = f"Failed to rollback transaction: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            self._transaction_level += 1
            raise TransactionError(error_msg) from e

    async def savepoint(self, name: Optional[str] = None) -> str:
        """Create a savepoint with an optional name or auto-generated name"""
        self.log(logging.DEBUG, f"Creating savepoint (name: {name})")

        if not self.is_active:
            error_msg = "Cannot create savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            if name is None:
                self._savepoint_count += 1
                name = f"{self._savepoint_prefix}_{self._savepoint_count}"

            self.log(logging.DEBUG, f"Creating savepoint: {name}")
            await self._do_create_savepoint(name)
            self._active_savepoints.append(name)
            return name
        except Exception as e:
            error_msg = f"Failed to create savepoint: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    async def release(self, name: str) -> None:
        """Release a savepoint"""
        self.log(logging.DEBUG, f"Releasing savepoint: {name}")

        if not self.is_active:
            error_msg = "Cannot release savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        if name not in self._active_savepoints:
            error_msg = f"Invalid savepoint name: {name}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            self.log(logging.DEBUG, f"Releasing savepoint: {name}")
            await self._do_release_savepoint(name)
            self._active_savepoints.remove(name)
        except Exception as e:
            error_msg = f"Failed to release savepoint {name}: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    async def rollback_to(self, name: str) -> None:
        """Rollback to a savepoint"""
        self.log(logging.DEBUG, f"Rolling back to savepoint: {name}")

        if not self.is_active:
            error_msg = "Cannot rollback to savepoint: no active transaction"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        if name not in self._active_savepoints:
            error_msg = f"Invalid savepoint name: {name}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg)

        try:
            self.log(logging.DEBUG, f"Rolling back to savepoint: {name}")
            await self._do_rollback_savepoint(name)

            index = self._active_savepoints.index(name)
            self._active_savepoints = self._active_savepoints[: index + 1]
            self.log(logging.DEBUG, f"Active savepoints after rollback: {self._active_savepoints}")
        except Exception as e:
            error_msg = f"Failed to rollback to savepoint {name}: {str(e)}"
            self.log(logging.DEBUG, error_msg)
            raise TransactionError(error_msg) from e

    @asynccontextmanager
    async def transaction(
        self,
        isolation_level: Optional[IsolationLevel] = None,
        mode: Optional[TransactionMode] = None,
    ) -> AsyncGenerator[None, None]:
        """Context manager for async transaction blocks.

        Args:
            isolation_level: Optional isolation level for this transaction.
                If not specified, uses the currently set isolation level.
            mode: Optional transaction mode (READ_WRITE or READ_ONLY).
                If not specified, uses the currently set mode.

        Usage:
            async with manager.transaction():
                # Operations within transaction

            async with manager.transaction(isolation_level=IsolationLevel.SERIALIZABLE):
                # Transaction with specific isolation level

            async with manager.transaction(mode=TransactionMode.READ_ONLY):
                # Read-only transaction
        """

        # Ownership is enforced by ``begin()``: a second task entering this
        # manager raises there, with a message that names the cause. The old
        # warning here was only emitted by this method, so a caller that used
        # ``pool.transaction()`` (which calls ``begin_transaction()`` directly)
        # never saw it.

        # Save current settings
        original_isolation_level = self._isolation_level
        original_mode = self._transaction_mode

        # Apply new settings if provided
        if isolation_level is not None:
            self._validate_isolation_level(isolation_level)
            self._isolation_level = isolation_level
        if mode is not None:
            self._transaction_mode = mode

        try:
            await self.begin()
            yield
            await self.commit()
        except BaseException:
            # Only the owner may roll back: a refusal raised by ``begin()`` in
            # another task must not destroy the owner's transaction.
            if self.is_active and self._owner_task is asyncio.current_task():
                await self.rollback()
            raise
        finally:
            # Restore original settings
            self._isolation_level = original_isolation_level
            self._transaction_mode = original_mode
            # Clear owner when outermost transaction completes
            if not self.is_active:
                self._owner_task = None
