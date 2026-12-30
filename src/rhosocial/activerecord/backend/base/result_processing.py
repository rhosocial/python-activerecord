# src/rhosocial/activerecord/backend/base/result_processing.py
from typing import List, Optional, Dict
from ..result import QueryResult


class ResultProcessingMixin:
    """Mixin for query result processing."""

    def _build_query_result(self, cursor, data: Optional[List[Dict]], duration: float) -> QueryResult:
        affected = getattr(cursor, "rowcount", 0)
        # A statement that returned rows affected exactly those rows, and a
        # driver that reports the count only after the rows are consumed
        # returns 0, -1 or a stale 1. The returned rows are the honest answer.
        if data:
            affected = len(data)
        return QueryResult(
            data=data,
            affected_rows=affected,
            last_insert_id=getattr(cursor, "lastrowid", None),
            duration=duration,
        )
