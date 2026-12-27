# src/rhosocial/activerecord/backend/dialect/mixins/__init__.py
"""
SQL dialect mixins package.

All mixin classes are re-exported here to maintain backward compatibility.
Existing code using `from .mixins import XxxMixin` will continue to work.
"""

from .xml import (
    SQLXMLParsingMixin,
    SQLXMLSerializationMixin,
    SQLXMLConstructionMixin,
    SQLXMLAggregationMixin,
    SQLXMLQueryingMixin,
    SQLXMLMixin,
)
from .collation import CollationMixin
from .window import WindowFunctionMixin
from .cte import CTEMixin
from .upsert import UpsertMixin
from .insert_or_clause import InsertOrClauseMixin
from .join import LateralJoinMixin, JoinMixin
from .array import ArrayMixin
from .trim import TrimMixin
from .string_ops import LpadMixin, RepeatMixin, RpadMixin
from .json import JSONMixin
from .uuid import UUIDMixin
from .explain import ExplainMixin
from .graph import GraphMixin, GraphTableMixin
from .merge import MergeMixin
from .temporal import TemporalTableMixin
from .pivot import PivotMixin
from .set_operation import SetOperationMixin
from .partition import PartitionMixin
from .partition_maintenance import PartitionMaintenanceMixin
from .partition_selection import (
    PartitionSelectionDeleteMixin,
    PartitionSelectionInsertMixin,
    PartitionSelectionMergeMixin,
    PartitionSelectionMixin,
    PartitionSelectionOptionsMixin,
    PartitionSelectionSelectMixin,
    PartitionSelectionUpdateMixin,
)
from .subpartition_maintenance import SubpartitionMaintenanceMixin
from .ddl_table import TableMixin
from .create_table import CreateTableMixin
from .drop_table import DropTableMixin
from .constraint import ConstraintMixin
from .ddl_comment import CommentMixin
from .ddl_schema import SchemaMixin
from .ddl_index import IndexMixin
from .ddl_sequence import SequenceMixin
from .ilike import ILIKEMixin
from .ddl_trigger import TriggerMixin
from .generated_column import GeneratedColumnMixin
from .auto_increment import AutoIncrementColumnMixin
from .identity_column import IdentityColumnMixin
from .introspection import (
    IntrospectionContainerMixin,
    StructureIntrospectionMixin,
    OperationalStatsIntrospectionMixin,
    DataProfileIntrospectionMixin,
    DdlExtractionIntrospectionMixin,
    IntrospectionMixin,
)
from .predicate import PredicateMixin
from .operator_predicate import OperatorPredicateMixin
from .ddl_routine import FunctionMixin
from .function_call import FunctionCallMixin
from .named_argument import NamedArgumentMixin
from .expression import ExpressionMixin
from .relation_source import RelationSourceMixin
from .schema_namespace import NamespaceMixin
from .object_table_name import TableObjectMixin
from .object_view_name import ViewObjectMixin
from .object_materialized_view_name import MaterializedViewObjectMixin
from .object_foreign_table_name import ForeignTableObjectMixin
from .object_index_name import IndexObjectMixin
from .object_database_name import DatabaseNameMixin
from .object_property_graph_name import PropertyGraphNameMixin
from .object_schema_name import SchemaNameMixin
from .object_sequence_name import SequenceObjectMixin
from .object_trigger_name import TriggerObjectMixin
from .object_synonym_name import SynonymObjectMixin
from .datetime import DateTimeMixin
from .dql import DQLMixin
from .ddl_view import ViewMixin
from .truncate import TruncateMixin
from .dml import DMLMixin
from .ddl_column import DDLColumnMixin
from .data_type import DataTypeMixin
from .ddl_type import TypeMixin
from .user_defined_type import UserDefinedTypeMixin
from .ddl_domain import DomainMixin
from .ddl_database import DatabaseMixin
from .transaction import TransactionControlMixin


from .type_object_mixin import TypeObjectMixin
from .routine_object_mixin import RoutineObjectMixin

from .qualify_clause_mixin import QualifyClauseMixin
from .locking_mixin import LockingMixin
from .advanced_grouping_mixin import AdvancedGroupingMixin
from .dql_order_mixin import DqlOrderMixin
from .wildcard_mixin import WildcardMixin
from .ordered_set_aggregation_mixin import OrderedSetAggregationMixin
from .filter_clause_mixin import FilterClauseMixin
from .transactional_d_d_l_mixin import TransactionalDDLMixin
from .timestamp_mixin import TimestampMixin
from .database_assigned_column_mixin import DatabaseAssignedColumnMixin
from .returning_mixin import (
    ReturningDeleteMixin,
    ReturningInsertMixin,
    ReturningMixin,
    ReturningOptionsMixin,
    ReturningUpdateMixin,
)
from .column_attribute_mixin import ColumnAttributeMixin

__all__ = [
    "SQLXMLParsingMixin",
    "SQLXMLSerializationMixin",
    "SQLXMLConstructionMixin",
    "SQLXMLAggregationMixin",
    "SQLXMLQueryingMixin",
    "SQLXMLMixin",
    "CollationMixin",
    "WindowFunctionMixin",
    "CTEMixin",
    "UpsertMixin",
    "InsertOrClauseMixin",
    "LateralJoinMixin",
    "JoinMixin",
    "ArrayMixin",
    "JSONMixin",
    "UUIDMixin",
    "ExplainMixin",
    "GraphMixin",
    "GraphTableMixin",
    "MergeMixin",
    "TemporalTableMixin",
    "PivotMixin",
    "SetOperationMixin",
    "PartitionMixin",
    "PartitionMaintenanceMixin",
    "PartitionSelectionDeleteMixin",
    "PartitionSelectionInsertMixin",
    "PartitionSelectionMergeMixin",
    "PartitionSelectionMixin",
    "PartitionSelectionOptionsMixin",
    "PartitionSelectionSelectMixin",
    "PartitionSelectionUpdateMixin",
    "SubpartitionMaintenanceMixin",
    "TableMixin",
    "CreateTableMixin",
    "DropTableMixin",
    "ConstraintMixin",
    "CommentMixin",
    "ViewMixin",
    "TruncateMixin",
    "SchemaMixin",
    "IndexMixin",
    "SequenceMixin",
    "ILIKEMixin",
    "TriggerMixin",
    "GeneratedColumnMixin",
    "AutoIncrementColumnMixin",
    "IdentityColumnMixin",
    "IntrospectionContainerMixin",
    "IntrospectionMixin",
    "StructureIntrospectionMixin",
    "OperationalStatsIntrospectionMixin",
    "DataProfileIntrospectionMixin",
    "DdlExtractionIntrospectionMixin",
    "PredicateMixin",
    "OperatorPredicateMixin",
    "ExpressionMixin",
    "NamespaceMixin",
    "RelationSourceMixin",
    "TableObjectMixin",
    "ViewObjectMixin",
    "MaterializedViewObjectMixin",
    "ForeignTableObjectMixin",
    "IndexObjectMixin",
    "PropertyGraphNameMixin",
    "SchemaNameMixin",
    "DatabaseNameMixin",
    "SequenceObjectMixin",
    "TriggerObjectMixin",
    "RoutineObjectMixin",
    "TypeObjectMixin",
    "SynonymObjectMixin",
    "DateTimeMixin",
    "DQLMixin",
    "DMLMixin",
    "DDLColumnMixin",
    "DataTypeMixin",
    "TypeMixin",
    "UserDefinedTypeMixin",
    "DomainMixin",
    "DatabaseMixin",
    "TransactionControlMixin",
    "TrimMixin",
    "LpadMixin",
    "RepeatMixin",
    "RpadMixin",
    "QualifyClauseMixin",
    "LockingMixin",
    "AdvancedGroupingMixin",
    "DqlOrderMixin",
    "WildcardMixin",
    "OrderedSetAggregationMixin",
    "FilterClauseMixin",
    "TransactionalDDLMixin",
    "TimestampMixin",
    "DatabaseAssignedColumnMixin",
    "ReturningDeleteMixin",
    "ReturningInsertMixin",
    "ReturningMixin",
    "ReturningOptionsMixin",
    "ReturningUpdateMixin",
    "ColumnAttributeMixin",
    "FunctionMixin",
    "FunctionCallMixin",
    "NamedArgumentMixin",
]
