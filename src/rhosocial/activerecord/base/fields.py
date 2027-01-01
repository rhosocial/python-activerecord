# src/rhosocial/activerecord/base/fields.py
"""
This module provides classes and functions related to field definitions and annotations.
"""

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Type, Union, TYPE_CHECKING

from ..backend.expression.statements import (
    ColumnConstraint,
    ColumnConstraintBranch,
    ColumnForeignKeyConstraint,
    ColumnGeneratedConstraint,
    ColumnPrimaryKeyConstraint,
    ColumnUniqueConstraint,
    IndexDefinition,
    TableConstraint,
    TableForeignKeyConstraint,
    TableUniqueConstraint,
)
from ..backend.type_adapter import SQLTypeAdapter

if TYPE_CHECKING:
    from ..backend.expression.bases import BaseExpression, SQLDialectBase, SQLPredicate
    from ..backend.expression.column_types import ColumnBase
    from ..backend.expression.statements import (
        ReferentialAction,
    )
    from ..backend.expression.types import DataType
    from .ddl import ColumnAttribute






if TYPE_CHECKING:
    from ..backend.expression.bases import BaseExpression, SQLDialectBase, SQLPredicate
    from ..backend.expression.column_types import ColumnBase
    from ..backend.expression.statements import (
        ReferentialAction,
    )
    from ..backend.expression.types import DataType
    from .ddl import ColumnAttribute


class DDLAnnotation:
    """Base marker for field annotations that affect DDL generation.

    Core markers and backend-owned markers use this common base so the DDL
    metadata collector can distinguish DDL declarations from unrelated
    annotation metadata.  A backend marker must be accompanied by an explicit
    handler registered in the model's ``_feature_handlers`` collection.
    """


class UseColumn:
    """
    A marker class used within `typing.Annotated` to specify a custom column name
    for a model field that differs from the Python field name.

    Example:
        from typing import Annotated

        class User(ActiveRecord):
            # Python field name is 'user_id', but database column is 'id'
            user_id: Annotated[int, UseColumn("id")]

            # Python field name is 'email_address', database column is 'email'
            email_address: Annotated[str, UseColumn("email")]

    Notes:
        - Each field can have at most one UseColumn annotation
        - Column name validation happens at metaclass time for single field
        - Cross-field uniqueness validation happens at model initialization
    """

    def __init__(self, column_name: str):
        """
        Initializes the UseColumn marker.

        Args:
            column_name: The database column name to use for this field.
                        Must be a non-empty string.

        Raises:
            TypeError: If column_name is not a string.
            ValueError: If column_name is empty.
        """
        if not isinstance(column_name, str):
            raise TypeError(
                f"Invalid type for column_name. Expected str, but received type {type(column_name).__name__}."
            )
        if not column_name.strip():
            raise ValueError("Column name cannot be empty.")
        self.column_name = column_name.strip()


class UseAdapter:
    """
    A marker class used within `typing.Annotated` to specify a concrete
    SQLTypeAdapter and its target driver-compatible type for a model field.

    Example:
        from datetime import datetime

        class User(ActiveRecord):
            # This field will use MyCustomAdapter to convert datetime to str
            custom_field: Annotated[
                UseAdapter(MyCustomAdapter(), str)
            ]
    """

    def __init__(self, adapter: SQLTypeAdapter, target_db_type: Type):
        """
        Initializes the UseAdapter marker.

        Args:
            adapter: An instance of a class that inherits from SQLTypeAdapter.
            target_db_type: The Python type that the adapter will convert the value to,
                          which must be compatible with the database driver.

        Raises:
            TypeError: If the provided adapter is not an instance of SQLTypeAdapter.
        """
        if not isinstance(adapter, SQLTypeAdapter):
            raise TypeError(
                f"Invalid type for adapter. Expected an instance of SQLTypeAdapter, "
                f"but received type {type(adapter).__name__}."
            )
        self.adapter = adapter
        self.target_db_type = target_db_type


class UseSqlType(DDLAnnotation):
    """Marker for ``Annotated[T, UseSqlType(*type_defs)]``.

    Declares the SQL ``DataType`` candidates associated with a model field.
    ``ModelDDLDeclaration`` exposes the candidates in declaration order; dialect binding,
    capability selection, and fallback policy belong to external consumers.

    Each instance may be a core generic type or a backend-specific type such as
    ``PostgresUUIDType``. Declaration order expresses backend priority without
    coupling the declaration layer to any particular dialect.

    The declaration serves the DDL, choosing the SQL type the column is
    created with. A JSON-family declaration (``JsonType`` / ``JsonBType`` or a
    backend subclass) additionally takes part in adapter selection: a ``list``
    or ``dict`` field carrying one selects the backend's JSON adapter rather
    than the adapter suggested for the Python annotation alone. Every other
    SQL type declaration does not affect runtime value conversion.

    Examples::

        # Generic — portable across backends
        status: Annotated[str, UseSqlType(VarCharType(length=50))]

        # Backend-priority: PostgreSQL UUID, generic text elsewhere
        identifier: Annotated[str, UseSqlType(
            PostgresUUIDType(), TextType(),
        )]

    Attributes:
        data_types: Tuple of the declared ``DataType`` instances (deduplicated,
            first occurrence wins), in declaration order.
        data_type: The first (primary) ``DataType`` instance — kept as a
            convenience alias for single-type use.
    """

    def __init__(self, *data_types: "DataType"):
        from ..backend.expression.types import DataType

        if not data_types:
            raise TypeError(
                "UseSqlType requires at least one DataType instance, e.g. "
                "UseSqlType(VarCharType(length=50))."
            )
        for t in data_types:
            if not isinstance(t, DataType) or type(t) is DataType:
                # Candidate types are restricted to DataType subclasses: only
                # a derived class carries the semantics of a concrete type,
                # the abstract base itself names nothing (Gate 0, §5.1).
                raise TypeError(
                    f"UseSqlType expects one or more DataType subclasses "
                    f"(not {type(t).__name__} itself), got "
                    f"{type(t).__name__}. Per-dialect string-keyed mappings are "
                    f"not supported: use a generic type (each backend resolves "
                    f"it natively), a backend-specific type, or several types "
                    f"in declaration order."
                )
        # Deduplicate by value-object equality; keep first occurrence.
        seen: list = []
        for t in data_types:
            if t not in seen:
                seen.append(t)
        self.data_types: tuple = tuple(seen)
        self.data_type = self.data_types[0]

    def __repr__(self) -> str:
        return f"UseSqlType({', '.join(repr(t) for t in self.data_types)})"


class UseFieldGenerator(DDLAnnotation):
    """Explicit per-operation value generation for a field.

    ``Annotated[T, UseFieldGenerator(before_insert=..., ...)]`` declares how a
    field gets its value on each write. The callables take the model instance
    and return the value to write. An operation with **no** callable declared
    means the field is *filtered out* of that operation's write set -- it is
    neither generated nor written, so a database default / existing value is
    left untouched.

    This is an ActiveRecord-side generator: it runs in Python before the write
    and is distinct from a database-generated key. Declaring it on a primary
    key therefore cancels the ``Optional[int]`` -> database-identity inference
    (see the field declaration).

    ``on_all`` is a convenience that supplies a generator for every operation
    that was not explicitly given. Durations conflict with field constraints
    are the caller's responsibility; the framework does not reconcile them.
    """

    _SLOTS = (
        "before_insert", "before_update", "before_soft_delete", "before_restore"
    )

    def __init__(
        self,
        *,
        before_insert: Optional[Callable] = None,
        before_update: Optional[Callable] = None,
        before_soft_delete: Optional[Callable] = None,
        before_restore: Optional[Callable] = None,
        on_all: Optional[Callable] = None,
    ):
        from ..types import WriteOperation

        given = {
            "before_insert": before_insert,
            "before_update": before_update,
            "before_soft_delete": before_soft_delete,
            "before_restore": before_restore,
        }
        if on_all is not None and not callable(on_all):
            raise TypeError("UseFieldGenerator(on_all=...) must be callable")
        for name, generator in given.items():
            if generator is not None and not callable(generator):
                raise TypeError(
                    f"UseFieldGenerator({name}=...) must be callable, "
                    f"got {type(generator).__name__}"
                )
        if on_all is not None:
            for name in self._SLOTS:
                if given[name] is None:
                    given[name] = on_all
        self._generators = {
            WriteOperation.INSERT: given["before_insert"],
            WriteOperation.UPDATE: given["before_update"],
            WriteOperation.SOFT_DELETE: given["before_soft_delete"],
            WriteOperation.RESTORE: given["before_restore"],
        }

    def generator_for(self, operation) -> Optional[Callable]:
        """The callable for *operation*, or None when the field is filtered out."""
        return self._generators.get(operation)

    def operations(self) -> tuple:
        """Operations for which this annotation declares a generator."""
        return tuple(op for op, generator in self._generators.items() if generator is not None)

    def __repr__(self) -> str:
        active = ", ".join(op.value for op in self.operations())
        return f"UseFieldGenerator({active})"


class UseColumnType:
    """Marker for ``Annotated[T, UseColumnType(*column_classes)]``.

    Declares which **column class** (the operation set a value offers) a model
    field's expressions use, instead of letting the backend suggest one. It is
    the column-side twin of :class:`UseSqlType`, and the two are **strictly
    independent**:

    * ``UseSqlType`` serves the DDL -- which ``DataType`` the column is
      constructed with -- and takes no part in expression formatting. A
      JSON-family declaration additionally influences field adapter selection
      for ``list``/``dict`` fields (see ``FieldAdapterMixin``);
    * ``UseColumnType`` serves the column operations only -- what
      ``Model.c.<field>`` can do -- and never influences DDL.

    A model may declare either, both, or neither, and the framework does not
    check them against each other. A field may say ``age: int`` with
    ``UseSqlType(VarCharType())`` or ``UseColumnType(StringColumn())`` and both
    are honoured: the first decides the stored type, the second decides the
    operations, and neither is inferred from the other. This is deliberate --
    "which operations does this value support" and "how is it stored" are
    different questions, and a model that wants an unusual answer to either one
    should be able to give it without having to lie about the other.

    It is **not** a :class:`DDLAnnotation`: the DDL collector must not see it,
    or the strict independence above would be one refactor away from being
    false.

    Exactly one column class may be declared for now. The signature is variadic
    (``UseSqlType`` is too, and for the same reason: declaration order is the
    candidate order) but multi-candidate selection needs the operation-capability
    declaration to answer "does this backend cover every operation of this
    class", which does not exist yet -- so rather than silently taking the first
    candidate and pretending the negotiation happened, a multi-candidate
    declaration is refused here, at the point of the mistake, and says what it
    is waiting for. The data-type capability tables are a different axis: they
    say how a value is *stored*, not which operations its column class offers,
    and completing them does not unblock this negotiation.

    Examples::

        # A plain text value that is stored as something other than text
        label: Annotated[str, UseColumnType(StringColumn)]
        blob: Annotated[bytes, UseColumnType(BinaryColumn)]

        # Both sides declared independently: stored as an integer, offered as
        # arithmetic on a whole number -- same thing here, and deliberately not
        # cross-checked
        qty: Annotated[int, UseSqlType(IntType()), UseColumnType(IntegerColumn)]

    Raises:
        TypeError: No column class was given, or one of them is not a
            :class:`~...backend.expression.column_types.column_types.ColumnBase` subclass.
    """

    def __init__(self, *column_classes: Type["ColumnBase"]):
        # Resolved here rather than at module level: the module keeps backend
        # imports lazy, and this is the only runtime use of the name. The
        # annotation above is a string, so it needed nothing at runtime -- the
        # issubclass check below did, and it raised NameError the moment a
        # marker was declared (see 0245b299).
        from ..backend.expression.column_types import ColumnBase

        if not column_classes:
            raise TypeError(
                "UseColumnType requires at least one ColumnBase subclass, "
                "e.g. UseColumnType(StringColumn)."
            )
        for column_class in column_classes:
            if not (isinstance(column_class, type) and issubclass(column_class, ColumnBase)):
                # Class objects only: a column class is a type, never an
                # instance. One that carried state would make the value a
                # declaration rather than a class, and the resolution layer
                # would have no way to hand the same class to every expression.
                raise TypeError(
                    f"UseColumnType expects ColumnBase subclasses (classes "
                    f"derived from ColumnBase), got "
                    f"{column_class!r}. Column classes name operations, not "
                    f"values, so pass the class itself rather than an "
                    f"instance of it."
                )
        if len(column_classes) > 1:
            # Refused rather than resolved first-wins. Choosing among several
            # candidates is a negotiation with the backend's capability
            # declaration ("does this dialect cover every operation of this
            # class"), and taking the first without asking would make the
            # declaration a lie the caller cannot see. See the multi-candidate
            # ruling in column-type-refactor.md (议题 2).
            raise TypeError(
                f"UseColumnType was given {len(column_classes)} column "
                f"classes ({', '.join(c.__name__ for c in column_classes)}), "
                f"but multi-candidate resolution needs an *operation* capability "
                f"declaration: choosing among candidates means asking whether a "
                f"dialect covers every operation of a ColumnBase class, and no "
                f"such declaration exists. The data-type capability and "
                f"suggestion protocols (format_data_type_* / "
                f"suggest_data_types / suggest_substitute_types) answer "
                f"storage questions, not operation ones, and cannot "
                f"substitute for it. Declare a "
                f"single column class for now; the signature stays variadic so "
                f"declaration order can be honoured when that mechanism lands."
            )
        self.column_classes: tuple = tuple(column_classes)
        #: The declared class — a convenience alias, since only one may be
        #: declared. Present for the same reason as ``UseSqlType.data_type``:
        #: the single-candidate case is what readers ask for, and it is what
        #: the resolution layer reads.
        self.column_class: Type[ColumnBase] = self.column_classes[0]

    def __repr__(self) -> str:
        return f"UseColumnType({', '.join(c.__name__ for c in self.column_classes)})"


class UseIndex(DDLAnnotation):
    """Marker for ``Annotated[T, UseIndex(name, ...)]``.

    Declares an index anchored on the annotated field: single-column by
    default, composite when ``columns`` is given. The DDL generator will emit
    it inline with the CREATE TABLE statement (or as a separate CREATE INDEX
    for backends that do not support inline indexes).

    ``columns`` (optional) is the authoritative column list for a composite
    index, given as **database column names** (see :class:`UseColumn` for how
    a field may rename its column). The anchor must be the leftmost prefix:

    - the annotated field's column must equal ``columns[0]`` — an anchor
      outside the list, or not first, is a contradiction and raises
      ``TypeError`` at class creation;
    - every column in ``columns`` must name an existing column of the model;
      an unknown name raises ``TypeError`` at class creation;
    - ``columns`` may list one or more names. A one-name list declares a
      table-level entry explicitly; whether a table-level entry covers one
      column or several is the caller's decision, not something this layer
      polices. Omitting ``columns`` keeps the anchor alone as the column.

    ``include_columns`` (covering columns, an index-level option) is a
    separate parameter and does not participate in the column list above.

    Legacy composite declarations on ``__table_indexes__`` remain readable
    for now; new composite indexes should be declared here.

    Example::

        email:    Annotated[str, UseIndex("idx_email", unique=True)]
        country:  Annotated[str, UseIndex("idx_email_country",
                                          columns=["email", "country"])]
    """

    def __init__(
        self,
        name: str,
        *,
        columns: Optional[Sequence[str]] = None,
        unique: bool = False,
        type: Optional[str] = None,
        partial_condition: Optional[Union["SQLPredicate", "Callable"]] = None,
        include_columns: Optional[List[str]] = None,
        if_not_exists: Optional[bool] = None,
        tablespace: Optional[str] = None,
        if_exists: Optional[bool] = None,
        concurrent: Optional[bool] = None,
    ):
        if not name:
            raise ValueError("UseIndex requires a non-empty index name.")
        self.name = name
        # Composite form: the explicit ``columns`` list is authoritative, and
        # the anchor (the annotated field) must be ``columns[0]`` — the
        # leftmost prefix.  Model membership and the anchor position are
        # validated at class creation (see DDLAnnotationHandler), where the
        # full field set is known.
        self.columns: Optional[Tuple[str, ...]] = self._normalize_columns(columns)
        self.unique = unique
        self.type = type
        # May be a ready SQLPredicate or a lazy ``(dialect) -> SQLPredicate``
        # factory, resolved by the generator at DDL-creation time.
        self.partial_condition = partial_condition
        self.include_columns = include_columns
        # Statement-level options (§5.16): ``if_not_exists`` (create path),
        # ``tablespace`` (create path), ``if_exists`` (drop path) and
        # ``concurrent`` (create/drop shared). ``None`` means "not explicitly
        # declared" — an explicit declaration wins over entry-level parameters.
        self.if_not_exists = if_not_exists
        self.tablespace = tablespace
        self.if_exists = if_exists
        self.concurrent = concurrent

    @staticmethod
    def _normalize_columns(columns: Optional[Sequence[str]]) -> Optional[Tuple[str, ...]]:
        """Normalize the explicit ``columns`` list; validate it in isolation.

        The anchor position and model membership need the class, so they are
        checked at class creation instead.
        """
        if columns is None:
            return None
        names = tuple(columns)
        if not names:
            raise TypeError(
                "UseIndex columns must not be empty; omit the parameter to "
                "declare a single-column index on the annotated field."
            )
        for column in names:
            if not isinstance(column, str) or not column:
                raise TypeError(
                    f"UseIndex columns entries must be non-empty strings, "
                    f"got {column!r}."
                )
        if len(set(names)) != len(names):
            raise TypeError(
                f"UseIndex columns repeats a column: {names!r}. An index "
                f"over the same column twice is not expressible in SQL."
            )
        return names

    def to_index_definition(self, column_name: str, dialect: "SQLDialectBase") -> "IndexDefinition":
        """Create an IndexDefinition that references *column_name*.

        The dialect is supplied by the DDL generator at creation time. When an
        explicit ``columns`` list is declared it is authoritative: the anchor
        must be ``columns[0]`` (the class-creation check has already run, so
        this guard catches direct misuse of the method).
        """
        if self.columns is not None and self.columns[0] != column_name:
            raise TypeError(
                f"UseIndex {self.name!r} anchors column {column_name!r}, but "
                f"its columns list starts with {self.columns[0]!r}: the "
                f"anchor must be the first column of the index."
            )
        columns = list(self.columns) if self.columns is not None else [column_name]
        return IndexDefinition(dialect,
            name=self.name,
            columns=columns,
            unique=self.unique,
            type=self.type,
            partial_condition=self.partial_condition,
            include_columns=self.include_columns,
            if_not_exists=self.if_not_exists,
            tablespace=self.tablespace,
            if_exists=self.if_exists,
            concurrent=self.concurrent,
        )

    def __repr__(self) -> str:
        return (
            f"UseIndex({self.name!r}, columns={self.columns!r}, "
            f"unique={self.unique!r}, type={self.type!r})"
        )


class UseConstraint(DDLAnnotation):
    """Marker for ``Annotated[T, UseConstraint(branch, ...)]``.

    Declares a constraint applied directly to the annotated column in the
    generated CREATE TABLE statement.

    The first argument is the constraint's **branch** -- the node class that
    says which kind this is (``ColumnNotNullConstraint``,
    ``ColumnCheckConstraint``, ``ColumnForeignKeyConstraint``, …) -- and the
    keyword arguments are that branch's own fields. Which fields those are is
    therefore readable from the class, and a field that belongs to another
    branch cannot be passed here at all.

    Rejected branches (declaration raises immediately):

    - ``ColumnPrimaryKeyConstraint`` — the **only** branch the marker refuses
      on semantic grounds: the primary key has a single source, the
      ``primary_key()`` accessor, which has a single source; a
      single-column PK lands on the column, a composite PK becomes a
      table-level constraint.

    Composite (table-level) form: ``columns`` (optional) lists the source
    columns -- **database column names** -- of a constraint declared at table
    level. Only the branches that have a table-level counterpart accept it
    (``ColumnUniqueConstraint`` becomes ``TableUniqueConstraint``,
    ``ColumnForeignKeyConstraint`` becomes ``TableForeignKeyConstraint``);
    other branches are column-level by nature and refuse ``columns``. The
    anchor must be ``columns[0]`` (the leftmost prefix), every column must
    name an existing column of the model, and violations raise ``TypeError``
    at class creation. A declaration with ``columns`` surfaces through
    ``table_constraints()``, not ``column_constraints()`` -- including one
    that names a single column, which is a table-level fact by declaration,
    not an error.

    For table-level constraints declared outright (CHECK spanning multiple
    columns, composite UNIQUE, composite FOREIGN KEY), ``__table_constraints__``
    on the model class also remains readable for now.

    Example::

        # Column-level CHECK (SQL-standard, generic). The condition is an
        # explicit InPredicate node: a bare Column reference offers no
        # operations by design, so the constraint creates the node itself.
        from rhosocial.activerecord.backend.expression import (
            Column, InPredicate, Parameter,
        )

        status: Annotated[str, UseConstraint(
            condition=lambda d: InPredicate(
                d, Column(d, "status"), Parameter(d, ("open", "paid"))
            ),
        )]
    """

    _TABLE_LEVEL_BRANCHES = {
        ColumnUniqueConstraint: TableUniqueConstraint,
        ColumnForeignKeyConstraint: TableForeignKeyConstraint,
    }

    def __init__(
        self,
        branch: type,
        *,
        name: Optional[str] = None,
        columns: Optional[Sequence[str]] = None,
        condition: Optional[Union["SQLPredicate", "Callable"]] = None,
        references: Optional[tuple] = None,
        value: Any = None,
        on_delete: Optional["ReferentialAction"] = None,
        on_update: Optional["ReferentialAction"] = None,
        match_type: Optional[Any] = None,
        deferrable: Optional[bool] = None,
        initially_deferred: Optional[bool] = None,
        enforced: Optional[bool] = None,
    ):
        # ``condition`` may be a ready SQLPredicate or a lazy
        # ``(dialect) -> SQLPredicate`` factory; the generator resolves it.
        # The marker is constructed at model-declaration time (no dialect
        # yet) -- the constraint node defers binding and the DDL generator
        # binds it through the dialect setter.

        if not (isinstance(branch, type) and issubclass(branch, ColumnConstraintBranch)):
            raise TypeError(
                f"UseConstraint takes a ColumnConstraintBranch class, got {branch!r}"
            )
        if branch is ColumnPrimaryKeyConstraint:
            raise ValueError(
                "UseConstraint does not accept ColumnPrimaryKeyConstraint: the "
                "primary key has a single source, the primary_key() accessor "
                "(or a primary_key() override). A single-column PK lands on the "
                "column automatically; a composite PK becomes a table-level "
                "constraint."
            )
        # Multi-column form: a composite constraint is a table-level fact, so
        # the marker creates the table-level branch node and stores it in
        # ``table_constraint`` (``constraint`` stays None). The anchor
        # position and model membership are validated at class creation,
        # where the full field set is known.
        self.columns: Optional[Tuple[str, ...]] = self._normalize_columns(columns)
        self.table_constraint: Optional[TableConstraint] = None
        if self.columns is not None:
            table_branch = self._TABLE_LEVEL_BRANCHES.get(branch)
            if table_branch is None:
                raise TypeError(
                    f"UseConstraint with columns requires a branch with a "
                    f"table-level counterpart "
                    f"({', '.join(b.__name__ for b in self._TABLE_LEVEL_BRANCHES)}), "
                    f"got {branch.__name__}: a composite declaration of that "
                    f"kind is not expressible at column level."
                )
            if branch is ColumnForeignKeyConstraint and not references:
                raise ValueError(
                    "A ColumnForeignKeyConstraint needs references: the tuple "
                    "of (Table, [column names]) it points at."
                )
            branch_kwargs: Dict[str, Any] = {"columns": list(self.columns)}
            if branch is ColumnForeignKeyConstraint:
                branch_kwargs.update(
                    references=references,
                    on_delete=on_delete,
                    on_update=on_update,
                    match_type=match_type,
                )
            self.table_constraint = TableConstraint(
                None,
                branch=table_branch(None, **branch_kwargs),
                name=name,
                deferrable=deferrable is True,
                not_deferrable=deferrable is False,
                initially_deferred=initially_deferred is True,
                initially_immediate=initially_deferred is False,
                enforced=enforced is True,
                not_enforced=enforced is False,
            )
            self.constraint: Optional[ColumnConstraint] = None
            return
        branch_fields = {
            "condition": condition,
            "references": references,
            "value": value,
            "on_delete": on_delete,
            "on_update": on_update,
            "match_type": match_type,
        }
        if branch is ColumnForeignKeyConstraint and not references:
            raise ValueError(
                "A ColumnForeignKeyConstraint needs references: the tuple of "
                "(Table, [column names]) it points at."
            )
        # Only the fields this branch declares are passed; the rest would be
        # a field the branch has no use for, which is exactly the kind of
        # request the branch nodes exist to make impossible.
        import inspect as _inspect

        accepted = set(_inspect.signature(branch.__init__).parameters) - {"self", "dialect"}
        self.constraint = ColumnConstraint(
            None,
            branch=branch(None, **{k: v for k, v in branch_fields.items() if k in accepted and v is not None}),
            name=name,
            # The AR-layer marker keeps its tri-state until the AR layer's
            # exposure of the split is decided (out of scope for this round);
            # translate it to the expression layer's two parameters.
            deferrable=deferrable is True,
            not_deferrable=deferrable is False,
            initially_deferred=initially_deferred is True,
            initially_immediate=initially_deferred is False,
            enforced=enforced is True,
            not_enforced=enforced is False,
        )

    @staticmethod
    def _normalize_columns(columns: Optional[Sequence[str]]) -> Optional[Tuple[str, ...]]:
        """Normalize the explicit ``columns`` list; validate it in isolation.

        The anchor position and model membership need the class, so they are
        checked at class creation instead.
        """
        if columns is None:
            return None
        names = tuple(columns)
        if not names:
            raise TypeError(
                "UseConstraint columns must not be empty; omit the parameter "
                "to declare a column-level constraint on the annotated field."
            )
        for column in names:
            if not isinstance(column, str) or not column:
                raise TypeError(
                    f"UseConstraint columns entries must be non-empty "
                    f"strings, got {column!r}."
                )
        if len(set(names)) != len(names):
            raise TypeError(
                f"UseConstraint columns repeats a column: {names!r}."
            )
        return names

    def __repr__(self) -> str:
        if self.table_constraint is not None:
            return (
                f"UseConstraint({type(self.table_constraint.branch).__name__}, "
                f"columns={self.columns!r})"
            )
        return f"UseConstraint({type(self.constraint.branch).__name__})"


class UseColumnAttributes(DDLAnnotation):
    """Marker for ``Annotated[T, UseColumnAttributes(attr, ...)]``.

    Declares one or more dialect-free :class:`ColumnAttribute` objects
    (identity, collation, character set, …). The AR layer collects them per
    column and hands the list to the backend dialect, which selects the
    applicable attributes and formats them in the column definition.

    Candidate types are restricted to :class:`ColumnAttribute` subclasses
    (Gate 0): each attribute kind carries its own semantics, and the three
    families (constraints / indexes / attributes) are mutually exclusive by
    design — the same semantic is never carried twice.
    """

    def __init__(self, *attributes: "ColumnAttribute"):

        from .ddl import ColumnAttribute

        if not attributes:
            raise TypeError(
                "UseColumnAttributes requires at least one ColumnAttribute "
                "instance, e.g. UseColumnAttributes(IdentityAttribute())."
            )
        seen: list = []
        for attr in attributes:
            if not isinstance(attr, ColumnAttribute):
                raise TypeError(
                    f"UseColumnAttributes expects ColumnAttribute instances, "
                    f"got {type(attr).__name__}. Constraints are declared "
                    f"through UseConstraint, indexes through UseIndex."
                )
            if attr not in seen:
                seen.append(attr)
        self.attributes: list = seen

    def __repr__(self) -> str:
        kinds = ", ".join(type(attr).__name__ for attr in self.attributes)
        return f"UseColumnAttributes({kinds})"


class UseComment(DDLAnnotation):
    """Marker for ``Annotated[T, UseComment("...")]``.

    Declares the column comment formatted with the column definition (on
    backends that support column comments). Equivalent to overriding
    :meth:`column_comment`, but declarative.
    """

    def __init__(self, comment: str):
        if not isinstance(comment, str):
            raise TypeError(
                f"UseComment expects a str, got {type(comment).__name__}."
            )
        if not comment.strip():
            raise ValueError("UseComment requires a non-empty comment.")
        self.comment = comment

    def __repr__(self) -> str:
        return f"UseComment({self.comment!r})"


class UseGeneratedColumn(DDLAnnotation):
    """Marker for ``Annotated[T, UseGeneratedColumn(expr)]``.

    Declares a generated (computed) column whose value the database derives
    from *expr*. Equivalent to overriding :meth:`generated_column`, but
    declarative.

    *expr* is either a ready :class:`ColumnGeneratedConstraint` or a lazy
    ``(dialect) -> ColumnGeneratedConstraint`` factory. A factory is the
    usual form: the annotation is evaluated at class-definition time, before
    any dialect exists, so a generated column that references other columns
    must create its expression once the deriver supplies the dialect.
    """

    def __init__(self, expression: Any):
        if not callable(expression) and not isinstance(expression, ColumnGeneratedConstraint):
            raise TypeError(
                "UseGeneratedColumn expects a ColumnGeneratedConstraint or a "
                "(dialect) -> ColumnGeneratedConstraint factory, got "
                f"{type(expression).__name__}."
            )
        self.expression = expression

    def __repr__(self) -> str:
        return f"UseGeneratedColumn({self.expression!r})"


class UsePartitionKey(DDLAnnotation):
    """Marker for ``Annotated[T, UsePartitionKey()]``.

    Declares the annotated field as a member of the table's partition key,
    in field-declaration order -- the declarative counterpart of the
    direct-write ``__partition_key__`` tuple. UseColumn-aware: a renamed
    field contributes its *column* name, because a partition key is a
    column-level fact.

    Exactly one of the two faces may declare the key. A model that both
    annotates fields and writes ``__partition_key__`` fails at class
    creation with ``TypeError`` -- two sources for one fact is how the two
    silently disagree.

    The first round accepts plain column tuples only. An expression
    partition key (ClickHouse ``toYYYYMM(...)``, BigQuery ``DATE(...)``)
    is rejected: the expression would have to be carried and formatted by
    the DDL layer, which is a later piece of work.

    Example::

        class JobLog(ActiveRecord):
            @classmethod\n            def primary_key(cls):\n                return ("id", "bucket")

            id: int
            bucket: Annotated[str, UsePartitionKey()]
    """


class DerivedField:
    """
    A marker/descriptor for declaring derived (computed) fields on ActiveRecord models.

    Derived fields are non-column fields whose values are computed by the database
    at query time. They are opt-in via the `derived` parameter on find_all/find_one.
    At query time the expression is injected into SELECT with an alias, and the
    result is mapped back to the instance by that alias.

    Derived fields are not tracked by Pydantic (declared as ClassVar) nor by dirty
    field tracking, and their values are read-only on instances.

    Expression definition approaches:

    1. Field proxy (recommended): reference columns via Model.c, which automatically
       injects the dialect. No manual dialect handling needed.

         class Product(ActiveRecord):
             c: ClassVar[FieldProxy] = FieldProxy()
             price: float
             quantity: int
             discounted: ClassVar[Annotated[float, DerivedField(
                 lambda d: Product.c.price * Parameter(d, 0.9),
             )]]

    2. Manual Column construction: use the dialect parameter (d) passed to the
       factory to create expressions directly.

         class Product(ActiveRecord):
             price: float
             total_value: ClassVar[Annotated[float, DerivedField(
                 lambda d: Column(d, "price") * Column(d, "quantity"),
             )]]

        If you need to create an expression outside the lambda, obtain the dialect
        from the backend:

         dialect = Product.backend().dialect
         expr = Column(dialect, "price") * Parameter(dialect, 2)

    3. When the value needs rows that the model's own table does not hold,
       return a scalar ``Subquery``; a plain expression cannot carry its own
       ``FROM``/``WHERE``.

         class RunAttempt(ActiveRecord):
             job_span_seconds: ClassVar[Annotated[float, DerivedField(
                 lambda d: Subquery(d, Job.query().select(...).where(...).to_sql()),
             )]]

       A scalar subquery is a nested ``SELECT`` with its own ``FROM``/``WHERE``,
       correlated to the outer row, and SQL requires it to be parenthesized.
       Every other expression -- a column, a literal, an arithmetic or function
       node over columns of the outer row -- is injected as-is. Wrapping a plain
       expression in ``Subquery`` only adds parentheses and misstates what the
       node is.
    """

    def __init__(
        self,
        expression: "Union[BaseExpression, Any]",
    ):
        if callable(expression) and not hasattr(expression, "to_sql"):
            self._factory = expression
        else:
            _e = expression
            self._factory = lambda d: _e

        self.python_type: type = Any
        self.adapter: Optional[SQLTypeAdapter] = None
        self.column_name: Optional[str] = None
        self.field_name: Optional[str] = None
        self._source_id: Optional[int] = None

    def __get__(self, instance, owner):
        if instance is None:
            return self
        return instance.__dict__.get(self.field_name, None)

    def resolve(self, dialect: "SQLDialectBase") -> "BaseExpression":
        return self._factory(dialect)