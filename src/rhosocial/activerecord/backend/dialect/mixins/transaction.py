# src/rhosocial/activerecord/backend/dialect/mixins/transaction.py
"""Transaction control statement formatting for the dialect layer.

Provides default SQL rendering for BEGIN, COMMIT, ROLLBACK, savepoints, and
SET TRANSACTION statements.
"""
from typing import Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from ...transaction import IsolationLevel
    from ...expression.statements.transaction import (
        BeginTransactionStatement,
        CommitStatement,
        ReleaseSavepointStatement,
        RollbackStatement,
        SavepointStatement,
        SetTransactionStatement,
    )


class TransactionControlMixin:
    """Mixin providing transaction control statement formatting."""
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False


    def supports_transaction_mode(self) -> bool:
        return False  # default: not supported

    def supports_isolation_level(self, level: "IsolationLevel") -> bool:
        """Whether this dialect can request *level* for a transaction.

        Defaults to False: a dialect states its supported set explicitly rather
        than inheriting an assumption. ``None`` (no level requested) is never
        passed to this probe.
        """
        return False

    def supports_isolation_level_in_begin(self) -> bool:
        return False  # default: not supported

    def supports_read_only_transaction(self) -> bool:
        return False  # default: not supported

    def supports_deferrable_transaction(self) -> bool:
        return False  # default: not supported

    def supports_transaction_wait(self) -> bool:
        return False  # default: not supported
        raise NotImplementedError(f"{self.name} dialect does not support SET TRANSACTION statement")

    def supports_savepoint(self) -> bool:
        return False  # default: not supported

    def format_begin_transaction_statement(self, expr: "BeginTransactionStatement") -> Tuple[str, tuple]:
        """Format a BEGIN transaction statement.

        Args:
            expr: The BEGIN TRANSACTION statement.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        return "BEGIN", ()

    def format_commit_statement(self, expr: "CommitStatement") -> Tuple[str, tuple]:
        """Format a COMMIT transaction statement.

        Args:
            expr: The COMMIT statement.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        return "COMMIT", ()

    def format_rollback_statement(self, expr: "RollbackStatement") -> Tuple[str, tuple]:
        """Format a ROLLBACK statement, optionally to a savepoint.

        Args:
            expr: Rollback expression exposing an optional ``savepoint``
                parameter.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        params = expr.get_params()
        savepoint = params.get("savepoint")
        if savepoint:
            return f"ROLLBACK TO SAVEPOINT {self.format_identifier(savepoint)}", ()
        return "ROLLBACK", ()

    def format_savepoint_statement(self, expr: "SavepointStatement") -> Tuple[str, tuple]:
        """Format a SAVEPOINT statement.

        Args:
            expr: Savepoint expression exposing ``name``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        return f"SAVEPOINT {self.format_identifier(expr.name)}", ()

    def format_release_savepoint_statement(self, expr: "ReleaseSavepointStatement") -> Tuple[str, tuple]:
        """Format a RELEASE SAVEPOINT statement.

        Args:
            expr: Release savepoint expression exposing ``name``.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        return f"RELEASE SAVEPOINT {self.format_identifier(expr.name)}", ()

    def format_set_transaction_statement(self, expr: "SetTransactionStatement") -> Tuple[str, tuple]:
        """Format a SET TRANSACTION statement.

        Args:
            expr: The SET TRANSACTION statement.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            NotImplementedError: Always, unless a dialect overrides this.
        """
        raise NotImplementedError(f"{self.name} dialect does not support SET TRANSACTION statement")
