# src/rhosocial/activerecord/backend/analysis/__init__.py
"""Static analysis over backend metadata -- no database, no SQL.

A backend can answer structural questions about an index (its columns, their
order, whether a prefix is stored) without a connection, and those answers
combine into judgements a suggestion can never be: a suggestion is a backend
declaring what *it* would do, while coverage follows from the metadata whoever
read it.

This package therefore sits beside the suggestion namespace, not inside it.  It
holds no protocol a backend implements, no dialect, no formatter and no I/O; the
only input is the core introspection types.  A caller collects metadata through
the ordinary introspection surface and hands it here.

The first analysis is :class:`IndexCoverageAnalyzer`: given a query's column
facts and a table's indexes, it says which indexes store every referenced
column, which need a table lookup, and which cannot be judged from metadata.
Its module docstring states the exact rules -- implicit primary-key suffix,
INCLUDE columns, prefix and expression keys, partial indexes and visibility.
"""

from .index_coverage import (
    CoveringIndexAdvice,
    IndexCoverageAnalyzer,
    IndexCoverageReport,
    IndexCoverageRequest,
    IndexCoverageRules,
    IndexCoverageVerdict,
    QueryColumnFact,
    QueryColumnRole,
)

__all__ = [
    "CoveringIndexAdvice",
    "IndexCoverageAnalyzer",
    "IndexCoverageReport",
    "IndexCoverageRequest",
    "IndexCoverageRules",
    "IndexCoverageVerdict",
    "QueryColumnFact",
    "QueryColumnRole",
]
