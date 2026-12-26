# src/rhosocial/activerecord/backend/impl/sqlite/expression/query_parts/__init__.py
"""SQLite-specific query-part expressions."""

from .auto_increment import SQLiteAutoIncrementClause

__all__ = ["SQLiteAutoIncrementClause"]