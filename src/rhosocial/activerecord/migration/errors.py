# src/rhosocial/activerecord/migration/errors.py
"""Errors a migration raises to stop the runner.

``IrreversibleMigrationError`` is the one fixed marker: a migration raises it
(usually through ``ctx.mark_irreversible``) before any work that cannot be
undone.  Any occurrence, however deep in the migration's own logic, means the
same thing -- the runner must not continue without an explicit confirmation.
"""


class IrreversibleMigrationError(RuntimeError):
    """The migration is about to do something that cannot be undone.

    ``reason`` explains what will be lost; it is shown to the operator who has
    to confirm the run.
    """

    def __init__(self, reason: str = ""):
        super().__init__(reason or "this migration is irreversible")
        self.reason = reason
