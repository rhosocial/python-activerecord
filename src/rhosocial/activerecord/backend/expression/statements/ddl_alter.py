from .ddl_table import (
    ColumnDefinition,
    IndexDefinition,
    TableCheckConstraint,
    TableConstraint,
    TableForeignKeyConstraint,
)
from rhosocial.activerecord.backend.expression.objects.index import Index
from rhosocial.activerecord.backend.expression.objects.relation import Table
from ..bases.bases import BaseExpression, CategoryBase
from .executable import DDLStatement
from typing import Any, Optional, Union, TYPE_CHECKING
from enum import Enum
# src/rhosocial/activerecord/backend/expression/statements/ddl_alter.py
"""ALTER TABLE DDL statement expressions.

SQL standard reference:
    ISO/IEC 9075-2 SQL/Foundation §11.10 ``<alter table statement>``.

Vendor-extension qualifiers (``IF EXISTS`` / ``IF NOT EXISTS``):
    The SQL standard does **not** define ``IF EXISTS`` or ``IF NOT EXISTS``
    on ``ADD COLUMN`` (§11.11), ``DROP COLUMN`` (§11.18), or ``DROP
    CONSTRAINT`` (§11.20). They are vendor extensions; support varies by
    backend, version, and storage engine:

    +-------------------+---------------------+-------------------+--------------------------+
    | Backend           | ADD COLUMN INE      | DROP COLUMN IE    | DROP CONSTRAINT IE       |
    +-------------------+---------------------+-------------------+--------------------------+
    | PostgreSQL >= 9.6 |        yes          |       yes         |          yes             |
    | MariaDB >= 10.0.2 |        yes          |       yes         |          yes (PK excl.)  |
    | Snowflake         |        yes*         |       yes         |           no             |
    | SQL Server >= 2016|         no          |       yes         |          yes             |
    | MySQL 8.0+        |         no          |        no         |           no             |
    | SQLite 3.35+      |         no          |        no         |  (no named DROP CONSTR.) |
    | Oracle <= 19c     |         no          |        no         |           no             |
    | Firebird <= 5.0.4 |         no          |        no         |           no             |
    +-------------------+---------------------+-------------------+--------------------------+
    INE = IF NOT EXISTS, IE = IF EXISTS.
    (*) Snowflake: ADD COLUMN IF NOT EXISTS is **mutually exclusive** with
    DEFAULT/IDENTITY/UNIQUE/PRIMARY KEY/FOREIGN KEY on the same column.

Carrying the qualifiers:
    ``AddColumnAction``, ``DropColumnAction``, and ``DropTableConstraintAction`` expose
    ``if_not_exists`` / ``if_exists`` optional fields (default ``None``)
    so application code can request idempotent ALTER TABLE actions
    uniformly across backends. The fields are inert at the core layer:
    core formatters never emit the qualifier. Each backend dialect
    decides whether to emit it by advertising support through its local
    ``supports_add_column_if_not_exists`` /
    ``supports_drop_column_if_exists`` /
    ``supports_drop_constraint_if_exists`` capability protocol and
    overriding the corresponding ``format_*_action`` method. Backends
    that do not support the qualifier raise
    ``UnsupportedFeatureError`` when the field is set to ``True``,
    directing the application layer to pre-check the system catalog
    (``information_schema.COLUMNS`` /
    ``information_schema.TABLE_CONSTRAINTS``, ``PRAGMA table_info``,
    ``USER_TAB_COLUMNS``, ``RDB$RELATION_FIELDS``, etc.).
"""

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect import SQLDialectBase


class AlterTableActionType(str, Enum):
    """Type of action for ALTER TABLE statement.

    Each value corresponds to exactly one concrete ``AlterTableAction``
    subclass; the mapping is maintained manually and verified by tests.

    The vocabulary is closed: every word an ``ALTER TABLE`` action carries is
    a member here, and an action class declares its kind by assigning a
    member -- never a bare string. The core actions own the standard and
    MySQL/MariaDB ``MODIFY``/``CHANGE`` vocabulary; the backend-specific
    actions own their vendor words, which are carried here so the whole
    vocabulary is enumerable from one place.

    Member ↔ subclass mapping (value is the word the action formats):

    =============================  ===========================================  =========
    Member                         Subclass                                     Owner
    =============================  ===========================================  =========
    ``ADD_COLUMN``                 ``AddColumnAction``                          core
    ``DROP_COLUMN``                ``DropColumnAction``                         core
    ``ALTER_COLUMN``               ``AlterColumnAction``                        core
    ``ADD_TABLE_CONSTRAINT``       ``AddTableConstraintAction``                 core
    ``DROP_TABLE_CONSTRAINT``      ``DropTableConstraintAction``                core
    ``ALTER_CONSTRAINT``           ``AlterConstraintAction``                    core
    ``VALIDATE_CONSTRAINT``        ``ValidateConstraintAction``                 core
    ``RENAME_COLUMN``              ``RenameColumnAction``                       core
    ``RENAME_TABLE``               ``RenameTableAction``                        core
    ``ADD_INDEX``                  ``AddIndexAction``                           core
    ``DROP_INDEX``                 ``DropIndexAction``                          core
    ``MODIFY_COLUMN``              ``ModifyColumnAction``                       core
    ``CHANGE_COLUMN``              ``ChangeColumnAction``                       core
    ``RENAME_INDEX``               ``...mysql...alter_index.MySQLRenameIndexAction``                MySQL
    ``ORDER_BY``                   ``...mysql...alter_table_actions.MySQLAlterTableOrderByAction``  MySQL
    ``FORCE``                      ``...mysql...alter_table_actions.MySQLAlterTableForceAction``    MySQL
    ``DISCARD_TABLESPACE``         ``...mysql...alter_table_actions.MySQLAlterTableDiscardTablespaceAction``  MySQL
    ``IMPORT_TABLESPACE``          ``...mysql...alter_table_actions.MySQLAlterTableImportTablespaceAction``   MySQL
    ``SET_GENERATED``              ``...firebird...alter_table.FirebirdSetGeneratedAction``         Firebird
    ``RESTART_IDENTITY``           ``...firebird...alter_table.FirebirdRestartIdentityAction``      Firebird
    ``SET_INCREMENT``              ``...firebird...alter_table.FirebirdSetIncrementAction``         Firebird
    ``DROP_IDENTITY``              ``...firebird...alter_table.FirebirdDropIdentityAction``         Firebird
    ``SET_POSITION``               ``...firebird...alter_table.FirebirdSetPositionAction``          Firebird
    ``SET_COMPUTED_BY``            ``...firebird...alter_table.FirebirdSetComputedByAction``        Firebird
    =============================  ===========================================  =========

    Actions whose kind the dialect spells in the formatter -- Oracle's
    table-level clauses (``SET UNUSED``, ``MOVE``, ``SHRINK SPACE``, ...) and
    constraint-state actions, SQL Server's named default-constraint action --
    carry no ``action_type`` word at all: one class formats several spellings
    chosen by its own parameters, so there is no single word per class to
    enumerate. Dispatch for every action is by ``format_method``, never by
    ``action_type``.
    """

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    ADD_COLUMN = "ADD COLUMN"
    DROP_COLUMN = "DROP COLUMN"
    ALTER_COLUMN = "ALTER COLUMN"
    ADD_TABLE_CONSTRAINT = "ADD CONSTRAINT"
    DROP_TABLE_CONSTRAINT = "DROP CONSTRAINT"
    ALTER_CONSTRAINT = "ALTER CONSTRAINT"
    VALIDATE_CONSTRAINT = "VALIDATE CONSTRAINT"
    RENAME_COLUMN = "RENAME COLUMN"
    RENAME_TABLE = "RENAME TABLE"
    ADD_INDEX = "ADD INDEX"
    DROP_INDEX = "DROP INDEX"
    MODIFY_COLUMN = "MODIFY COLUMN"
    CHANGE_COLUMN = "CHANGE COLUMN"

    # -- Backend-owned actions. Each member is carried by the backend action
    #    subclass named in the mapping above; the value is the word that
    #    action formats, spelled exactly as the backend formatter writes it.
    #: MySQL 5.7+: ``ALTER TABLE ... RENAME INDEX old TO new``.
    RENAME_INDEX = "RENAME INDEX"
    #: MySQL: ``ALTER TABLE ... ORDER BY col [, col ...]``.
    ORDER_BY = "ORDER BY"
    #: MySQL: ``ALTER TABLE ... FORCE``.
    FORCE = "FORCE"
    #: MySQL/InnoDB: ``ALTER TABLE ... DISCARD TABLESPACE``.
    DISCARD_TABLESPACE = "DISCARD TABLESPACE"
    #: MySQL/InnoDB: ``ALTER TABLE ... IMPORT TABLESPACE``.
    IMPORT_TABLESPACE = "IMPORT TABLESPACE"
    #: Firebird: ``ALTER COLUMN ... SET GENERATED {ALWAYS | BY DEFAULT}``.
    SET_GENERATED = "SET GENERATED"
    #: Firebird: ``ALTER COLUMN ... RESTART [WITH value]``.
    RESTART_IDENTITY = "RESTART IDENTITY"
    #: Firebird: ``ALTER COLUMN ... SET INCREMENT [BY] n``.
    SET_INCREMENT = "SET INCREMENT"
    #: Firebird: ``ALTER COLUMN ... DROP IDENTITY``.
    DROP_IDENTITY = "DROP IDENTITY"
    #: Firebird: ``ALTER COLUMN ... POSITION n``.
    SET_POSITION = "SET POSITION"
    #: Firebird: ``ALTER COLUMN ... COMPUTED BY (<expr>)``.
    SET_COMPUTED_BY = "SET COMPUTED BY"


class AlterTableAction(CategoryBase, BaseExpression):
    """Abstract base class for a single action within an ALTER TABLE statement.

    All ALTER TABLE action subclasses inherit from BaseExpression, binding
    a dialect at construction time and formatting through their own declared
    formatting function (each concrete action class overrides
    ``format_method`` — one action, one dialect formatting function).
    """

    action_type: AlterTableActionType


class AddColumnAction(AlterTableAction):
    """Represents an 'ADD COLUMN' action per SQL standard.

    Note:
        The ``IF NOT EXISTS`` modifier on ``ADD COLUMN`` is **not** part
        of the SQL standard (ISO/IEC 9075-2 §11.11). It is a vendor
        extension supported by PostgreSQL (>= 9.6), MariaDB
        (>= 10.0.2), Snowflake, and a few others. To enable it, set
        ``if_not_exists=True`` and ensure the backend dialect advertises
        ``supports_add_column_if_not_exists()`` True via its local
        protocol. Backends that do not support this clause raise
        ``UnsupportedFeatureError`` when ``if_not_exists=True`` is
        passed; applications should pre-check
        ``information_schema.COLUMNS`` (or the equivalent system
        catalog) and branch in application code.

        See module docstring for the cross-backend capability matrix.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_add_column_action"

    action_type: AlterTableActionType = AlterTableActionType.ADD_COLUMN
    column: ColumnDefinition
    if_not_exists: Optional[bool]

    def __init__(
        self,
        dialect: "SQLDialectBase",
        column: ColumnDefinition,
        *,
        if_not_exists: Optional[bool] = None,
    ) -> None:
        super().__init__(dialect)
        self.column: ColumnDefinition = column
        self.if_not_exists: Optional[bool] = if_not_exists


class DropColumnAction(AlterTableAction):
    """Represents a 'DROP COLUMN' action per SQL standard.

    Note:
        ``DROP COLUMN IF EXISTS`` is a vendor extension (PostgreSQL
        >= 9.6, MariaDB >= 10.0.2, Snowflake, SQL Server 2016+); see
        backend-specific ``supports_drop_column_if_exists`` capability.
        Unsupported backends raise ``UnsupportedFeatureError`` when
        ``if_exists=True`` is set; applications should pre-check the
        system catalog (``information_schema.COLUMNS``,
        ``PRAGMA table_info``, ``USER_TAB_COLUMNS``,
        ``RDB$RELATION_FIELDS``, etc.).

        See module docstring for the cross-backend capability matrix.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_drop_column_action"

    action_type: AlterTableActionType = AlterTableActionType.DROP_COLUMN
    column_name: str
    if_exists: Optional[bool]

    def __init__(
        self,
        dialect: "SQLDialectBase",
        column_name: str,
        *,
        if_exists: Optional[bool] = None,
    ) -> None:
        super().__init__(dialect)
        self.column_name: str = column_name
        self.if_exists: Optional[bool] = if_exists


class ColumnAlterOperation(str, Enum):
    """SQL standard column operation types"""

    #: A member *is* the word it carries; see ``SortDirection.__str__``.
    __str__ = str.__str__

    SET_DEFAULT = "SET DEFAULT"
    DROP_DEFAULT = "DROP DEFAULT"
    SET_NOT_NULL = "SET NOT NULL"  # Non-standard but widely supported
    DROP_NOT_NULL = "DROP NOT NULL"  # Non-standard but widely supported
    SET_DATA_TYPE = "SET DATA TYPE"  # SQL standard: ALTER COLUMN ... SET DATA TYPE <type>


def operation_spelling(operation: Union["ColumnAlterOperation", str]) -> str:
    """The SQL spelling of an alter operation.

    An operation may be given as the enum or as its raw spelling; which one
    it is is a type question, so it is asked with isinstance rather than
    probed for a ``value`` attribute.

    Args:
        operation: The operation, as the enum member or as its spelling.

    Returns:
        The spelling, e.g. ``"SET DATA TYPE"``.
    """
    from enum import Enum

    return operation.value if isinstance(operation, Enum) else str(operation)


class AlterColumnAction(AlterTableAction):
    """Represents an 'ALTER COLUMN' action per SQL standard."""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_alter_column_action"

    action_type: AlterTableActionType = AlterTableActionType.ALTER_COLUMN
    column_name: str
    operation: Union[ColumnAlterOperation, str]
    new_value: Any
    cascade: bool

    def __init__(
        self,
        dialect: "SQLDialectBase",
        column_name: str,
        operation: Union[ColumnAlterOperation, str],
        *,
        new_value: Any = None,
        cascade: bool = False,
    ) -> None:
        super().__init__(dialect)
        self.column_name: str = column_name
        self.operation: Union[ColumnAlterOperation, str] = operation
        if operation_spelling(operation) == "SET DATA TYPE" and new_value is not None:
            from ..types import DataType

            new_value = DataType.as_type(dialect, new_value)
        self.new_value: Any = new_value
        self.cascade: bool = cascade


class AddTableConstraintAction(AlterTableAction):
    """SQL standard ADD CONSTRAINT operation"""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_add_table_constraint_action"

    action_type: AlterTableActionType = AlterTableActionType.ADD_TABLE_CONSTRAINT
    constraint: TableConstraint

    def __init__(
        self,
        dialect: "SQLDialectBase",
        constraint: TableConstraint,
    ) -> None:
        super().__init__(dialect)
        self.constraint: TableConstraint = constraint


class DropTableConstraintAction(AlterTableAction):
    """SQL standard DROP CONSTRAINT operation.

    A constraint may be addressed in one of two ways:

    * by **name** -- ``constraint_name`` -- formatted as ``DROP CONSTRAINT
      <name>``; or
    * by its **declaration** -- ``constraint`` -- which lets a dialect that
      spells the drop by kind format ``DROP PRIMARY KEY``, ``DROP UNIQUE
      (<cols>)`` or ``DROP FOREIGN KEY (<cols>)`` instead.

    The action only carries the parameters.  Which spellings a dialect can
    format is its own business: the core formatter refuses a declaration-only
    action with ``UnsupportedFeatureError`` naming ``DROP CONSTRAINT by kind``
    unless the dialect advertises ``supports_drop_constraint_by_kind()``.

    When **both** forms are given, one rule decides the address instead of a
    preferred spelling: the declaration's name, if it has one, must equal
    ``constraint_name``.  Equal names mean the declaration merely **confirms**
    the name, and the drop is formatted by name.  A different name, or an
    unnamed declaration, is an **ambiguous address** and is refused with
    ``UnsupportedFeatureError`` naming ``DROP CONSTRAINT address`` -- a formatter
    never silently picks one of them.

    Note:
        ``DROP CONSTRAINT IF EXISTS`` is a vendor extension
        (PostgreSQL, MariaDB, SQL Server 2016+). SQLite has no named
        ``DROP CONSTRAINT`` at all; Snowflake supports ``DROP
        CONSTRAINT`` but **not** with ``IF EXISTS``. See backend-specific
        ``supports_drop_constraint_if_exists`` capability.
        Unsupported backends raise ``UnsupportedFeatureError`` when
        ``if_exists=True`` is set; applications should pre-check
        ``information_schema.TABLE_CONSTRAINTS`` /
        ``USER_CONSTRAINTS`` / ``RDB$RELATION_CONSTRAINTS``.

        See module docstring for the cross-backend capability matrix.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_drop_table_constraint_action"

    action_type: AlterTableActionType = AlterTableActionType.DROP_TABLE_CONSTRAINT
    constraint_name: Optional[str]
    constraint: Optional[TableConstraint]
    if_exists: Optional[bool]
    cascade: bool

    def __init__(
        self,
        dialect: "SQLDialectBase",
        constraint_name: Optional[str] = None,
        *,
        constraint: Optional[TableConstraint] = None,
        if_exists: Optional[bool] = None,
        cascade: bool = False,
    ) -> None:
        super().__init__(dialect)
        self.constraint_name: Optional[str] = constraint_name
        self.constraint: Optional[TableConstraint] = constraint
        self.if_exists: Optional[bool] = if_exists
        self.cascade: bool = cascade


class AlterConstraintAction(AlterTableAction):
    """Typed ``ALTER CONSTRAINT`` enforcement action.

    The enforcement keyword is mandatory in the action's grammar, so exactly
    one of ``enforced`` / ``not_enforced`` must be set. Setting both, or
    neither, raises ``ValueError`` -- the action *is* the keyword.

    ``constraint_kind`` names the branch the keyword rides on: only a CHECK or
    a FOREIGN KEY can carry it, and the branch class is what says so.
    """

    action_type: AlterTableActionType = AlterTableActionType.ALTER_CONSTRAINT
    constraint_name: str
    enforced: bool
    not_enforced: bool

    #: The kinds that may carry the enforcement trait in this grammar.
    ALLOWED_BRANCHES = (TableCheckConstraint, TableForeignKeyConstraint)

    def __init__(
        self,
        dialect: "SQLDialectBase",
        constraint_name: Optional[str] = None,
        enforced: bool = False,
        not_enforced: bool = False,
        *,
        name: Optional[str] = None,
        constraint_kind: Union[type, str],
    ) -> None:
        super().__init__(dialect)
        # Collect only. The grammar this action states -- exactly one enforcement
        # keyword, a named constraint, a CHECK or FOREIGN KEY -- is checked by
        # :meth:`check_renderable` at format time, so an action read back from
        # an artifact always creates and a caller error is reported as one.
        if constraint_name is None:
            constraint_name = name
        self.constraint_name = constraint_name
        self.name = constraint_name
        self.enforced = enforced
        self.not_enforced = not_enforced
        #: The branch the keyword is spelled on. A spelling is resolved to its
        #: branch here -- that is normalisation, not judgement -- and anything
        #: else is carried as given for the format-time check to refuse.
        self.constraint_branch = self._resolve_kind(constraint_kind)

    def _resolve_kind(self, constraint_kind):
        """Map a spelling to its branch class; carry anything else unchanged."""
        if isinstance(constraint_kind, str):
            normalized = " ".join(constraint_kind.strip().upper().split()).replace(" ", "_")
            for branch in self.ALLOWED_BRANCHES:
                if branch.__name__.replace("Table", "").upper() == normalized:
                    return branch
        return constraint_kind

    def check_renderable(self) -> None:
        """The action's grammar: one enforcement keyword, a name, one kind."""
        if self.enforced and self.not_enforced:
            raise TypeError(
                f"{type(self).__name__}: enforced and not_enforced are mutually "
                "exclusive options; name exactly one enforcement keyword"
            )
        if not (self.enforced or self.not_enforced):
            raise TypeError(
                f"{type(self).__name__} requires exactly one of enforced=True or "
                "not_enforced=True: the enforcement keyword is mandatory"
            )
        if not isinstance(self.constraint_name, str) or not self.constraint_name.strip():
            raise TypeError(
                f"{type(self).__name__}.constraint_name must be a non-empty string, "
                f"got {self.constraint_name!r}"
            )
        if self.constraint_branch not in self.ALLOWED_BRANCHES:
            raise TypeError(
                f"{type(self).__name__}.constraint_kind must name a CHECK or FOREIGN "
                f"KEY constraint, got {self.constraint_branch!r}"
            )

    @property
    def constraint_kind(self) -> str:
        """The kind's spelling, which is what the constructor accepts back.

        The parameter is declared as ``constraint_kind`` and the resolved
        branch is what the formatter reads, so the two have to stay reachable
        under their own names. ``get_params`` reads each declared parameter off
        an attribute of the same name, and a class object is not something any
        of the three artifact channels can encode -- so the wire form is the
        spelling the constructor matches against, derived by that same rule.
        An unresolved spelling is carried as given, so a malformed artifact
        round-trips far enough to be refused by name.
        """
        branch = self.constraint_branch
        return getattr(branch, "__name__", str(branch)).replace("Table", "")

    @property
    def format_method(self) -> str:
        return "format_alter_constraint_action"


class ValidateConstraintAction(AlterTableAction):
    """Typed ``VALIDATE CONSTRAINT`` action."""

    action_type: AlterTableActionType = AlterTableActionType.VALIDATE_CONSTRAINT
    constraint_name: str

    def __init__(
        self,
        dialect: "SQLDialectBase",
        constraint_name: str,
        *,
        name: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        if constraint_name is None:
            constraint_name = name
        elif name is not None and name != constraint_name:
            raise ValueError("name and constraint_name must match")
        if not isinstance(constraint_name, str) or not constraint_name.strip():
            raise ValueError("constraint_name must be a non-empty string")
        self.constraint_name = constraint_name
        self.name = constraint_name

    @property
    def format_method(self) -> str:
        return "format_validate_constraint_action"

class RenameTableAction(AlterTableAction):
    """SQL standard RENAME TABLE operation"""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_rename_table_action"

    action_type: AlterTableActionType = AlterTableActionType.RENAME_TABLE
    old_name: str
    new_name: str

    def __init__(
        self,
        dialect: "SQLDialectBase",
        old_name: str,
        new_name: str,
    ) -> None:
        super().__init__(dialect)
        self.old_name: str = old_name
        self.new_name: str = new_name


class RenameColumnAction(AlterTableAction):
    """A ``RENAME COLUMN`` action. Renaming a table is :class:`RenameTableAction`."""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_rename_column_action"

    action_type: AlterTableActionType = AlterTableActionType.RENAME_COLUMN
    old_name: str
    new_name: str

    def __init__(
        self,
        dialect: "SQLDialectBase",
        old_name: str,
        new_name: str,
    ) -> None:
        super().__init__(dialect)
        self.old_name: str = old_name
        self.new_name: str = new_name


class AddIndexAction(AlterTableAction):
    """Represents an 'ADD INDEX' action."""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_add_index_action"

    action_type: AlterTableActionType = AlterTableActionType.ADD_INDEX
    index: IndexDefinition

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: IndexDefinition,
    ) -> None:
        super().__init__(dialect)
        self.index: IndexDefinition = index


class DropIndexAction(AlterTableAction):
    """Represents a 'DROP INDEX' action."""

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_drop_index_action"

    action_type: AlterTableActionType = AlterTableActionType.DROP_INDEX
    index: "Index"
    if_exists: bool

    def __init__(
        self,
        dialect: "SQLDialectBase",
        index: "Index",
        *,
        if_exists: bool = False,
    ) -> None:
        super().__init__(dialect)
        self.index: Index = index
        self.if_exists: bool = if_exists


class ModifyColumnAction(AlterTableAction):
    """Represents a 'MODIFY COLUMN' action.

    Redefines a column with a complete new specification.
    This is MySQL/MariaDB specific syntax; the SQL standard
    uses ALTER COLUMN for individual property changes.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_modify_column_action"

    action_type: AlterTableActionType = AlterTableActionType.MODIFY_COLUMN
    column: ColumnDefinition
    first: bool
    after_column: Optional[str]

    def __init__(
        self,
        dialect: "SQLDialectBase",
        column: ColumnDefinition,
        *,
        first: bool = False,
        after_column: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        self.column: ColumnDefinition = column
        self.first: bool = first
        self.after_column: Optional[str] = after_column


class ChangeColumnAction(AlterTableAction):
    """Represents a 'CHANGE COLUMN' action.

    Renames a column and redefines it with a complete new specification.
    This is MySQL/MariaDB specific syntax.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting function that formats this action."""
        return "format_change_column_action"

    action_type: AlterTableActionType = AlterTableActionType.CHANGE_COLUMN
    old_name: str
    column: ColumnDefinition
    first: bool
    after_column: Optional[str]

    def __init__(
        self,
        dialect: "SQLDialectBase",
        old_name: str,
        column: ColumnDefinition,
        *,
        first: bool = False,
        after_column: Optional[str] = None,
    ) -> None:
        super().__init__(dialect)
        self.old_name: str = old_name
        self.column: ColumnDefinition = column
        self.first: bool = first
        self.after_column: Optional[str] = after_column


class AlterTableStatement(DDLStatement):
    """
    One ``ALTER TABLE`` statement, carrying exactly one action.

    An expression describes one SQL statement (``format : E -> 𝕊``), and that
    statement carries one action: the action is the unit a caller plans,
    authorizes and reports, so folding several into one statement would hide
    every action but the first. A caller with several changes creates one
    ``AlterTableStatement`` per action and orders them; the migration spec's
    ``μ.up`` is exactly that sequence.

    This class collects the statement's parameters and delegates the actual SQL
    generation to the backend dialect.

    Examples:
        # Add column
        alter_expr = AlterTableStatement(
            dialect,
            Table(dialect, "users"),
            AddColumnAction(
                dialect,
                column=ColumnDefinition(dialect, "email", "VARCHAR(100)"),
            ),
        )

        # Drop column
        alter_expr = AlterTableStatement(
            dialect,
            Table(dialect, "products"),
            DropColumnAction(dialect, column_name="description"),
        )

        # Add constraint
        alter_expr = AlterTableStatement(
            dialect,
            Table(dialect, "users"),
            AddTableConstraintAction(
                dialect,
                constraint=TableConstraint(
                    dialect,
                    constraint_kind=TableCheckConstraint,
                    check_condition=Column(dialect, "age") > Parameter(dialect, 0),
                ),
            ),
        )

        # Alter column properties
        alter_expr = AlterTableStatement(
            dialect,
            Table(dialect, "products"),
            AlterColumnAction(
                dialect,
                column_name="price",
                operation=ColumnAlterOperation.SET_DEFAULT,
                new_value="0.00",
            ),
        )
    """

    table: "Table"
    action: AlterTableAction

    def __init__(
        self,
        dialect: "SQLDialectBase",
        table: "Table",
        action: AlterTableAction,
    ) -> None:
        """
        Initialize an ALTER TABLE expression carrying one action.

        Args:
            dialect: The SQL dialect instance that determines query generation rules
            table: The Table being altered
            action: The single action the statement performs

        Note:
            The kind of ``table`` and of ``action`` is checked by the dialect
            formatter that consumes them, not here, so that the dialect that
            would format the wrong thing gets to say so.
        """
        super().__init__(dialect)
        self.table: "Table" = table
        self.action: AlterTableAction = action

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_alter_table_statement"

