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



class StatementScaleWarning(UserWarning):
    """Warning issued when a statement exceeds a scale its backend declares.

    The bound parameter count, the formatted SQL length, or both, exceed what
    the backend's batch-limits suggestion declares. The statement runs as
    given: the batch sizing layers shape ordinary writes, and this is the
    backstop for the shapes they do not see (a statement assembled by hand, a literal
    IN list carrying no parameters at all). It never refuses, and a dimension
    the backend did not declare never fires it.
    """
    pass
