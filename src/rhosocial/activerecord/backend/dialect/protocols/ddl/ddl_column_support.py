# src/rhosocial/activerecord/backend/dialect/protocols/ddl/ddl_column_support.py
"""Protocol for base DDL column/action formatting. Pure-format family group."""

from typing import runtime_checkable, Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.bases.bases import BaseExpression
    from ....expression.column_types.column import Column
    from ....expression.statements.ddl_alter import (
        AddColumnAction,
        AddIndexAction,
        AddTableConstraintAction,
        AlterColumnAction,
        ChangeColumnAction,
        DropColumnAction,
        DropIndexAction,
        DropTableConstraintAction,
        ModifyColumnAction,
        RenameColumnAction,
        RenameTableAction,
    )
    from ....expression.statements.ddl_table import (
        CharacterSetClause,
        CollationClause,
        ColumnCheckConstraint,
        ColumnCommentClause,
        ColumnConstraint,
        ColumnDefaultConstraint,
        ColumnDefinition,
        ColumnGeneratedConstraint,
        ColumnNotNullConstraint,
        ColumnNullableConstraint,
        ColumnPrimaryKeyConstraint,
        ColumnUniqueConstraint,
        DefaultValueClause,
        IndexDefinition,
        StorageOptionsExpression,
        TableCheckConstraint,
        TableConstraint,
        TableExcludeConstraint,
        TableForeignKeyConstraint,
        TablePrimaryKeyConstraint,
        TableUniqueConstraint,
    )


@runtime_checkable
class DDLColumnSupport(Protocol):
    def validate_column_comment(self, expr: "ColumnCommentClause") -> bool:
        """One check: inline COLUMN COMMENT is supported."""
        ...  # pragma: no cover

    def format_column_comment_clause(self, expr: "ColumnCommentClause") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_column(self, expr: "Column") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_column_attributes(self, expr: "ColumnDefinition") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_collation_clause(self, expr: "CollationClause") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_character_set_clause(
    self, expr: "CharacterSetClause"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_column_definition(self, expr: "ColumnDefinition") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_generated_columns(self, expr: "ColumnGeneratedConstraint") -> bool:
        """One check: generated columns are supported."""
        ...  # pragma: no cover

    def validate_stored_generated_columns(self, expr: "ColumnGeneratedConstraint") -> bool:
        """One check: STORED generated columns are supported."""
        ...  # pragma: no cover

    def validate_virtual_generated_columns(self, expr: "ColumnGeneratedConstraint") -> bool:
        """One check: VIRTUAL generated columns are supported."""
        ...  # pragma: no cover

    def format_column_generated_constraint(
    self, expr: "ColumnGeneratedConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_constraint_enforced(self, expr: "ColumnConstraint") -> bool:
        """One check: ENFORCED / NOT ENFORCED is supported."""
        ...  # pragma: no cover

    def format_constraint_enforcement(self, expr: "ColumnConstraint") -> str:
        ...  # pragma: no cover

    def validate_constraint_novalidate(self, expr: "TableConstraint") -> bool:
        """One check: NOT VALID is supported."""
        ...  # pragma: no cover

    def format_constraint_validation(self, expr: "TableConstraint") -> str:
        ...  # pragma: no cover

    def validate_column_constraint_naming(self, expr: "ColumnConstraint") -> bool:
        """One check: a column constraint may be named."""
        ...  # pragma: no cover

    def format_column_constraint(self, expr: "ColumnConstraint") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_constraint_branch(self, expr: "BaseExpression") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_column_deferral(self, expr: "ColumnConstraint") -> bool:
        """One check: a column constraint may be deferrable."""
        ...  # pragma: no cover

    def format_constraint_traits(self, expr: "ColumnConstraint") -> Tuple[str, str]:
        ...  # pragma: no cover

    def validate_column_primary_key_constraint(self, expr: "ColumnPrimaryKeyConstraint") -> bool:
        """One check: column PRIMARY KEY is supported."""
        ...  # pragma: no cover

    def format_column_primary_key_constraint(
    self, expr: "ColumnPrimaryKeyConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_column_unique_constraint(self, expr: "ColumnUniqueConstraint") -> bool:
        """One check: column UNIQUE is supported."""
        ...  # pragma: no cover

    def format_column_unique_constraint(
    self, expr: "ColumnUniqueConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_column_not_null_constraint(self, expr: "ColumnNotNullConstraint") -> bool:
        """One check: column NOT NULL is supported."""
        ...  # pragma: no cover

    def format_column_not_null_constraint(
    self, expr: "ColumnNotNullConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_column_nullable_constraint(
    self, expr: "ColumnNullableConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_column_check_constraint(self, expr: "ColumnCheckConstraint") -> bool:
        """One check: column CHECK is supported."""
        ...  # pragma: no cover

    def format_column_check_constraint(
    self, expr: "ColumnCheckConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_default_has_no_bind_params(self, expr: "DefaultValueClause") -> bool:
        """One check: the DEFAULT value formats without bind parameters."""
        ...  # pragma: no cover

    def format_default_value_clause(self, expr: "DefaultValueClause") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_column_default_constraint(
    self, expr: "ColumnDefaultConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_pk_has_columns(self, expr: "TablePrimaryKeyConstraint") -> bool:
        """One check: a table PRIMARY KEY names at least one column."""
        ...  # pragma: no cover

    def format_table_primary_key_constraint(
    self, expr: "TablePrimaryKeyConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_unique_has_columns(self, expr: "TableUniqueConstraint") -> bool:
        """One check: a table UNIQUE names at least one column."""
        ...  # pragma: no cover

    def format_table_unique_constraint(
    self, expr: "TableUniqueConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_check_has_condition(self, expr: "TableCheckConstraint") -> bool:
        """One check: a table CHECK carries a condition."""
        ...  # pragma: no cover

    def format_table_check_constraint(
    self, expr: "TableCheckConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_fk_has_local_columns(self, expr: "TableForeignKeyConstraint") -> bool:
        """One check: a table FOREIGN KEY names at least one local column."""
        ...  # pragma: no cover

    def validate_fk_has_referenced_columns(self, expr: "TableForeignKeyConstraint") -> bool:
        """One check: a table FOREIGN KEY references at least one column."""
        ...  # pragma: no cover

    def validate_fk_has_referenced_table(self, expr: "TableForeignKeyConstraint") -> bool:
        """One check: a table FOREIGN KEY references a table."""
        ...  # pragma: no cover

    def format_table_foreign_key_constraint(
    self, expr: "TableForeignKeyConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_exclude_constraint(self, expr: "TableExcludeConstraint") -> bool:
        """One check: EXCLUDE constraints are supported."""
        ...  # pragma: no cover

    def format_table_exclude_constraint(
    self, expr: "TableExcludeConstraint"
    ) -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_table_constraint_naming(self, expr: "TableConstraint") -> bool:
        """One check: a table constraint may be named."""
        ...  # pragma: no cover

    def validate_table_deferral(self, expr: "TableConstraint") -> bool:
        """One check: a table constraint may be deferrable."""
        ...  # pragma: no cover

    def format_table_constraint(self, expr: "TableConstraint") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_storage_options_expression(self, expr: "StorageOptionsExpression") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_add_column_if_not_exists(self, expr: "AddColumnAction") -> bool:
        """One check: ADD COLUMN IF NOT EXISTS is supported."""
        ...  # pragma: no cover

    def format_add_column_action(self, expr: "AddColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_drop_column(self, expr: "DropColumnAction") -> bool:
        """One check: DROP COLUMN is supported."""
        ...  # pragma: no cover

    def validate_drop_column_if_exists(self, expr: "DropColumnAction") -> bool:
        """One check: DROP COLUMN IF EXISTS is supported."""
        ...  # pragma: no cover

    def format_drop_column_action(self, expr: "DropColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_alter_column_type(self, expr: "AlterColumnAction") -> bool:
        """One check: ALTER COLUMN SET DATA TYPE is supported."""
        ...  # pragma: no cover

    def validate_alter_column_default(self, expr: "AlterColumnAction") -> bool:
        """One check: ALTER COLUMN SET/DROP DEFAULT is supported."""
        ...  # pragma: no cover

    def validate_alter_column_nullability(self, expr: "AlterColumnAction") -> bool:
        """One check: ALTER COLUMN nullability changes are supported."""
        ...  # pragma: no cover

    def validate_alter_column_value_has_no_bind_params(
        self, expr: "AlterColumnAction"
    ) -> bool:
        """One check: an expression ALTER COLUMN value formats without bind params."""
        ...  # pragma: no cover

    def format_alter_column_action(self, expr: "AlterColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_add_constraint(self, expr: "AddTableConstraintAction") -> bool:
        """One check: ALTER TABLE ADD CONSTRAINT is supported."""
        ...  # pragma: no cover

    def format_add_table_constraint_action(self, expr: "AddTableConstraintAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_drop_constraint(self, expr: "DropTableConstraintAction") -> bool:
        """One check: ALTER TABLE DROP CONSTRAINT is supported."""
        ...  # pragma: no cover

    def validate_drop_constraint_if_exists(self, expr: "DropTableConstraintAction") -> bool:
        """One check: DROP CONSTRAINT IF EXISTS is supported."""
        ...  # pragma: no cover

    def format_drop_table_constraint_action(self, expr: "DropTableConstraintAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_index_type(self, expr: "IndexDefinition") -> bool:
        """One check: index types (USING) are supported."""
        ...  # pragma: no cover

    def format_index_definition(self, expr: "IndexDefinition") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_add_index_action(self, expr: "AddIndexAction") -> bool:
        """One check: ALTER TABLE ADD INDEX is supported."""
        ...  # pragma: no cover

    def format_add_index_action(self, expr: "AddIndexAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_drop_index_action(self, expr: "DropIndexAction") -> bool:
        """One check: ALTER TABLE DROP INDEX is supported."""
        ...  # pragma: no cover

    def format_drop_index_action(self, expr: "DropIndexAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_rename_column(self, expr: "RenameColumnAction") -> bool:
        """One check: ALTER TABLE RENAME COLUMN is supported."""
        ...  # pragma: no cover

    def format_rename_column_action(self, expr: "RenameColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def validate_rename_table(self, expr: "RenameTableAction") -> bool:
        """One check: ALTER TABLE RENAME TO is supported."""
        ...  # pragma: no cover

    def format_rename_table_action(self, expr: "RenameTableAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_modify_column_action(self, expr: "ModifyColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover

    def format_change_column_action(self, expr: "ChangeColumnAction") -> "Tuple[str, tuple]":
        ...  # pragma: no cover






