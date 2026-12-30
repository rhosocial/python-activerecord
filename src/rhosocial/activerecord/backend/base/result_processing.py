# src/rhosocial/activerecord/backend/base/result_processing.py
from typing import List, Optional, Dict
from ..result import QueryResult


class ResultProcessingMixin:
    """Mixin for query result processing."""

    def _build_query_result(self, cursor, data: Optional[List[Dict]], duration: float) -> QueryResult:
        affected = getattr(cursor, "rowcount", 0)
        # A driver that cannot count before the rows are consumed reports 0 or
        # -1. When a result set came back, the rows returned are the rows the
        # statement touched, so that count is the honest answer.
        if data and affected is not None and affected <= 0:
            affected = len(data)
        return QueryResult(
            data=data,
            affected_rows=affected,
            last_insert_id=getattr(cursor, "lastrowid", None),
            duration=duration,
        )
