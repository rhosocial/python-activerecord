# src/rhosocial/activerecord/backend/impl/sqlite/mixins/dql.py
class SQLiteDQLMixin:
    __capability_kind__ = "container"

    def supports_having_without_group_by(self) -> bool:
        """SQLite allows HAVING without GROUP BY (the whole result is one group)."""
        return True
