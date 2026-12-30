# src/rhosocial/activerecord/base/__init__.py
"""Base ActiveRecord implementation providing core functionality."""

from .base import BaseActiveRecord, AsyncBaseActiveRecord
from .conflict import ConflictPolicy, UpsertOutcome, UpsertStatus
from .deleted_snapshot import DeletedRecordSnapshot
from .query_mixin import QueryMixin, AsyncQueryMixin
from .field_proxy import FieldProxy, FieldAccessor, ColumnTypeResolutionError
from .column_name_mixin import ColumnNameMixin, ColumnNameAnnotationHandler
from .field_adapter_mixin import FieldAdapterMixin, AdapterAnnotationHandler
from .derived_field_mixin import DerivedFieldMixin
from .derived_field_handler import DerivedFieldHandler
from .fields import (
    DDLAnnotation,
    DerivedField,
    UseAdapter,
    UseColumn,
    UseColumnAttributes,
    UseComment,
    UseConstraint,
    UseFieldGenerator,
    UseGeneratedColumn,
    UseIndex,
    UsePartitionKey,
    UseSqlType,
    UseColumnType,
)
from .ddl import (
    CharacterSetAttribute,
    CollationAttribute,
    ColumnAttribute,
    ColumnOptions,
    DDLAnnotationHandler,
    DDLColumnDataType,
    DDLColumnType,
    DDLFieldMetadata,
    DDLGeneratedColumn,
    ModelDDLDeclaration,
    ModelDDLDeclarationMixin,
    IdentityAttribute,
    MARKER_REGISTRY,
    ObjectDeclaration,
)
from .metaclass import MetaclassMixin, ActiveRecordMetaclass
from .ddl_execution import (
    AsyncTableDDLExecutor,
    TableDDLExecutionError,
    TableDDLExecutor,
    TableDDLOperation,
    TableDDLPlan,
    TableDDLResult,
)
from .derivation import TableDeriver

__all__ = [
    "BaseActiveRecord",
    "AsyncBaseActiveRecord",
    "ConflictPolicy",
    "UpsertOutcome",
    "UpsertStatus",
    "DeletedRecordSnapshot",
    "QueryMixin",
    "AsyncQueryMixin",
    "FieldProxy",
    "FieldAccessor",
    "ColumnTypeResolutionError",
    "ColumnNameMixin",
    "ColumnNameAnnotationHandler",
    "FieldAdapterMixin",
    "AdapterAnnotationHandler",
    "DerivedFieldMixin",
    "DerivedFieldHandler",
    "DDLAnnotation",
    "UseColumn",
    "UseColumnAttributes",
    "UseComment",
    "UseAdapter",
    "UseConstraint",
    "UseFieldGenerator",
    "UseGeneratedColumn",
    "UseIndex",
    "UsePartitionKey",
    "UseSqlType",
    "UseColumnType",
    "DerivedField",
    "CharacterSetAttribute",
    "CollationAttribute",
    "ColumnAttribute",
    "ColumnOptions",
    "DDLAnnotationHandler",
    "DDLColumnDataType",
    "DDLColumnType",
    "DDLFieldMetadata",
    "DDLGeneratedColumn",
    "ModelDDLDeclaration",
    "ModelDDLDeclarationMixin",
    "ObjectDeclaration",
    "IdentityAttribute",
    "MARKER_REGISTRY",
    "MetaclassMixin",
    "ActiveRecordMetaclass",
    "TableDDLOperation",
    "TableDDLPlan",
    "TableDDLResult",
    "TableDDLExecutionError",
    "TableDDLExecutor",
    "AsyncTableDDLExecutor",
    "TableDeriver",
]
