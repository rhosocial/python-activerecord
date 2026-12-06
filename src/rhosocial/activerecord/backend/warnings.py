# src/rhosocial/activerecord/backend/warnings.py
"""
Custom warning classes for the backend module.
"""



class IdentifierQuotingWarning(UserWarning):
    """Warning issued when an unquoted identifier is a reserved word.

    This warning is emitted when a user explicitly sets ``need_quote=False``
    for an identifier that is a reserved word in the target SQL dialect.
    The unquoted identifier may cause SQL syntax errors at runtime.
    """
    pass


class PartitionPruningWarning(UserWarning):
    """Warning issued when an operation will not use the table's partitioning.

    Efficiency advice (rule S15): the backend answered ``not-used`` for the
    partition layout, and the caller could not follow the advice from the
    facts it holds -- for example no predicate on a partition key column, so
    the statement reads every partition. The operation still runs, unoptimized:
    this warning never refuses, and it names the action that would prune.
    """
    pass


class StatementScaleWarning(UserWarning):
    """Warning issued when a statement exceeds a scale its backend declares.

    The bound parameter count, the rendered SQL length, or both, exceed what
    the backend's batch-limits suggestion declares. The statement runs as
    given: the batch sizing layers shape ordinary writes, and this is the
    backstop for the shapes they do not see (a hand-built statement, a literal
    IN list carrying no parameters at all). It never refuses, and a dimension
    the backend did not declare never fires it.
    """
    pass
