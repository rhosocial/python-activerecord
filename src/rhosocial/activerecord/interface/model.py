# src/rhosocial/activerecord/interface/model.py
"""
Core ActiveRecord model interface definition.
"""

import logging
from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Callable, ClassVar, Dict, List, Optional, Set, Tuple, Type, Union

from pydantic import BaseModel

from ..backend.base import AsyncStorageBackend, StorageBackend
from ..backend.config import ConnectionConfig
from ..backend.errors import DatabaseError, ReadOnlyError, RecordNotFound, UnaddressableRecordError
from ..types import PrimaryKeyDef, WriteOperation
from .base import ModelEvent


class ActiveRecordBase(BaseModel, ABC):
    """Base class for ActiveRecord models (Sync and Async).

    Defines core functionality common to both synchronous and asynchronous ActiveRecord models, including:
    - Database connection and configuration
    - Field tracking for changes
    - Event handling
    - Validation
    - Data preparation for saving

    Attributes:
        __table_name__ (str): Database table name
        __primary_key__ (str): Primary key column name (single-column primary keys only)
        __backend__ (StorageBackend): Database storage backend
        __backend_class__ (Type[StorageBackend]): Backend implementation class
        __connection_config__ (ConnectionConfig): Connection configuration
        __logger__ (Logger): Logger instance
        _dirty_fields (Set[str]): Set of modified field names
        __no_track_fields__ (Set[str]): Fields excluded from change tracking
        _original_values (Dict): Original field values before modification
    """

    # Partition key column names, declared directly or extracted from
    # UsePartitionKey annotations at class creation. Empty for a
    # non-partitioned model.
    __partition_key__: ClassVar[Tuple[str, ...]] = ()
    # Primary key declaration: a column name (str), a composite tuple, or None
    # for a keyless model. The interface's primary_key() reads this; a model may
    # still override the method for a dynamic key. IntegerPKMixin declares this
    # as "id"; a bare model without it is keyless by default.
    __primary_key__: ClassVar[PrimaryKeyDef] = None
    __backend__: Optional[Union[StorageBackend, AsyncStorageBackend]] = None
    __backend_class__: ClassVar[Type[Union[StorageBackend, AsyncStorageBackend]]] = None
    __connection_config__: ClassVar[Optional[ConnectionConfig]] = None
    __logger__: ClassVar[Optional[logging.Logger]] = None

    def __init__(self, **data):
        """Initialize ActiveRecord instance."""
        super().__init__(**data)
        self._dirty_fields = set()
        self._original_values = {}
        self.reset_tracking()
        # Initialize instance event handlers
        self._is_from_db = False
        self._event_handlers = {event: [] for event in ModelEvent}

    def __init_subclass__(cls) -> None:
        """Initialize subclass by resetting per-class framework state."""
        super().__init_subclass__()
        # Initialize _dummy_backend to None for each subclass
        cls._dummy_backend = None

    @classmethod
    def no_track_fields(cls) -> Set[str]:
        """Fields excluded from change tracking, as the MRO union.

        The accessor form of ``__no_track_fields__``: the mixins that
        declare fields nobody should track each declare their own set,
        and a model's answer is the union over its MRO -- so a mixin
        added anywhere in the inheritance chain contributes, and a
        model never has to re-declare what its mixins already declared.
        """
        collected: Set[str] = set()
        for base in cls.__mro__:
            declared = base.__dict__.get("__no_track_fields__")
            if declared:
                collected.update(declared)
        # Companion path for semantics-only mixins that configure their field
        # names at runtime and therefore cannot name them in a static set.
        collected.update(cls.no_track_fields_from_mixins())
        return collected

    @classmethod
    def no_track_fields_from_mixins(cls) -> Set[str]:
        """Framework-managed field names that change tracking must ignore.

        Counterpart of :meth:`field_generators`: semantics-only mixins
        (``TimestampMixin``, ``SoftDeleteMixin``, ``OptimisticLockMixin``) that
        configure their field names at runtime override this with
        ``super().no_track_fields_from_mixins() | {cls.updated_at_field(), ...}``
        so several mixins can contribute. These are fields the framework writes
        itself (audit / lock values); a user never changes them, so they must
        not appear in ``dirty_fields`` handed to update events.
        """
        return set()

    @classmethod
    def table_name(cls) -> str:
        """The table this model maps -- **declared by overriding this method**.

        There is no default: a model with no ``table_name()`` override is a
        declaration mistake, since nothing in the framework can guess which
        table a model means, and the failure surfaces here, at the first
        read, rather than as ``None`` somewhere deep in a statement.

        Qualifier binding:
            Column expressions created through ``Model.c.field`` capture this
            value at construction time. If a dynamic override returns a
            different name later, create new conditions after the change;
            existing expressions keep the qualifiers they were created with.

        Returns:
            str: Database table name

        Raises:
            ValueError: If table name is not set or invalid

        Example:
            @classmethod
            def table_name(cls):
                # Monthly partitioned table
                return f"logs_{datetime.now():%Y%m}"
        """
        raise NotImplementedError(
            f"{cls.__name__} does not declare a table name. Override "
            "table_name() on the model class and return the table name."
        )

    @classmethod
    def schema_name(cls) -> Optional[str]:
        """The schema this model maps, or ``None`` to resolve through the connection.

        Declared by overriding this method; the default is no schema, so SQL
        object references are qualified using the backend's default schema
        (see :meth:`effective_schema_name`), or stay unqualified when the
        connection declares none either.

        Schema namespaces:
            On databases that support schemas (PostgreSQL, SQL Server, ...),
            every statement generated for the model uses qualified references:
            ``"tenant"."users"`` on PostgreSQL, ``[tenant].[users]`` on SQL
            Server. Joins across schemas work naturally because each model's
            columns carry their own full qualifiers. Schema selection is purely
            a naming concern in generated SQL; no session setting is changed.

        Qualifier binding:
            Like ``table_name()``, this is captured when column expressions
            are created; for tenant-style switching, rebuild conditions after
            changing the schema (or use one model class per schema).

        Returns:
            Optional[str]: Schema name, or None if not set
        """
        return None

    @classmethod
    def effective_schema_name(
        cls,
        backend: Optional[Union[StorageBackend, AsyncStorageBackend]] = None,
    ) -> Optional[str]:
        """The schema that governs SQL object references for this model.

        Resolution order:

        1. The model's own declaration, :meth:`schema_name`.
        2. The configured backend's default schema,
           :meth:`~rhosocial.activerecord.backend.base.StorageBackend.get_default_schema`.
        3. ``None``: object references stay unqualified and the database
           resolves them by its own rules.

        This is a resolution over declarations, not a session setting: the
        returned schema is used to qualify object names in generated SQL. No
        backend issues ``SET search_path`` on the model's behalf.

        Args:
            backend: Backend to consult when the model declares no schema.
                Defaults to the model's configured backend.

        Returns:
            Optional[str]: Resolved schema name, or ``None``.
        """
        declared = cls.schema_name()
        if declared is not None:
            return declared
        if backend is not None:
            target = backend
        else:
            try:
                target = cls.backend()
            except DatabaseError:
                return None
        default_schema = getattr(target, "get_default_schema", None)
        return default_schema() if callable(default_schema) else None

    @classmethod
    def primary_key(cls) -> PrimaryKeyDef:
        """Get the primary key definition.

        Single-column primary keys return a str, composite primary keys return
        a tuple of column names. ``None`` declares a keyless model: the relation
        has no single-row identity. See :meth:`addressable`.

        Reads the ``__primary_key__`` declaration: a str (single column), a
        tuple (composite), or ``None`` (keyless). A model may still override
        this method for a dynamic key, in which case the override wins.

        Example:
            class User(ActiveRecord):
                __primary_key__ = "user_id"      # declaration

            @classmethod
            def primary_key(cls):                # dynamic override
                return f"{cls.__name__.lower()}_id"
        """
        return cls.__primary_key__

    @classmethod
    def addressable(cls) -> bool:
        """Whether a single row can be addressed by primary key.

        The single decision point for "can this model be looked up or updated by
        identity". False for ``__primary_key__ = None``, which is how a
        keyless relation declares that it has no unique single-row key --
        an insert-only log table, or an aggregate projection.

        A False answer does not make the model unusable: ``all()``,
        ``where()``, ``order_by()``, ``group_by()``, aggregation, counting,
        ``pluck`` and every relation keep working, because none of them needs
        identity. What is unavailable is ``find_one(pk)``, ``find_all([pk])``,
        and updating or deleting by primary key. Use ``where(...).one()`` to
        select a row when that is well defined by some other criterion.

        Orthogonal to read-only-ness: a keyless table may be writable, and a
        read-only table may well have an auto-generated key.
        """
        return cls.primary_key() is not None

    @classmethod
    def refuse_read_only(cls, operation: str) -> None:
        """Refuse ``operation`` if this model declares itself read-only.

        The single write gate. Every framework write path calls this before
        issuing anything, so a refused write never reaches the database. The
        decision is delegated to ``read_only()`` -- the model answers, and a
        model that does not implement the read-only behaviour is unaffected,
        which keeps the feature opt-in.

        Reads the *value* returned by ``read_only()`` rather than testing
        ``isinstance(model, IReadOnlyBehavior)``: membership in the protocol
        only says a ``read_only`` method exists, not that the model is
        read-only, so a type test would refuse writable models that merely
        implement the interface.

        Args:
            operation: Name of the refused write, for the error message.

        Raises:
            ReadOnlyError: If the model is read-only.
        """
        read_only = getattr(cls, "read_only", None)
        if callable(read_only) and read_only():
            raise ReadOnlyError(cls.__name__, operation)

    @classmethod
    def is_composite_pk(cls) -> bool:
        """Check if the model uses a composite primary key."""
        return isinstance(cls.primary_key(), tuple)

    @classmethod
    def primary_key_columns(cls) -> Tuple[str, ...]:
        """Primary key column names, as a tuple.

        Empty for a keyless model (``__primary_key__ = None``). Never contains
        ``None``: callers can iterate the result unconditionally.
        """
        pk = cls.primary_key()
        if pk is None:
            return ()
        return pk if isinstance(pk, tuple) else (pk,)

    @classmethod
    def partition_key_columns(cls) -> Tuple[str, ...]:
        """Partition key column names, as a tuple.

        Empty for a non-partitioned model. Mirrors
        :meth:`primary_key_columns` in spelling -- column names, because a
        WHERE tree carries columns, and the query layer compares the two
        to decide whether a lookup is partition-scoped.

        The value comes from ``__partition_key__``, which is either
        extracted from ``UsePartitionKey`` field annotations at class
        creation or declared directly (an introspection-generated model
        takes the direct path).
        """
        return tuple(getattr(cls, "__partition_key__", ()) or ())

    @classmethod
    def natural_key(cls) -> Tuple[str, ...]:
        """Fields that identify a row when the primary key cannot, or ``()``.

        Declared by overriding this method. The natural key is the
        application-level identity -- the columns an upsert or a "find or
        create" searches on, like a business code or (`tenant`,
        `external_id`). Empty by default: a model that never declares one
        keeps the caller-supplied lookup it had before, so declaring this
        is a pure addition.

        Field names, not column names, because the value is consumed where
        model fields are addressed (``find_one_or_create``); the column
        spelling comes out of :meth:`column_name` at that point.
        """
        return ()

    @classmethod
    def get_generated_columns(cls) -> Tuple[str, ...]:
        """Column names backed by generated (computed) expressions.

        Generated columns are computed by the database and must be excluded
        from INSERT/UPDATE column lists. Populated by the DDL derivation
        (``GeneratedColumnSpec``) via ``__table_generated_columns__``.
        """
        return tuple(getattr(cls, "__table_generated_columns__", ()) or ())

    @classmethod
    def _is_database_generated_integer_key(cls, field: str) -> bool:
        """The single rule: a single-column ``Optional[int]`` key with no value
        generator annotation is filled by the database on INSERT. Nothing else
        declares this -- no dunder, no override. The type and annotation are
        the whole answer.
        """
        if cls.is_composite_pk() or len(cls.primary_key_fields()) != 1:
            return False
        if not cls.field_is_optional(field) or cls.field_python_type(field) is not int:
            return False
        from ..base.fields import UseFieldGenerator

        return not any(
            isinstance(annotation, UseFieldGenerator)
            for annotation in cls.column_annotations(field)
        )

    @classmethod
    def identity_pk_fields(cls) -> Tuple[str, ...]:
        """Primary key fields the *database* fills in on INSERT.

        Derived, not declared: a field is an identity primary key when it is
        part of ``__primary_key__`` and carries an ``IdentityAttribute`` in its
        column attributes -- the declaration that already exists for formatting
        ``GENERATED ... AS IDENTITY``. So a model answers "which key fields do I
        supply, and which does the server supply?" without a second place to
        keep the answer, and a model that declares no identity attribute gets an
        empty tuple, which is today's behaviour for a single-column key.

        Why the question exists at all: a composite primary key mixes the two
        kinds. ``__primary_key__ = ("id", "bucket")`` needs ``id`` excluded from
        the INSERT so the sequence fills it, while ``bucket`` must stay in the
        column list because no sequence will ever supply it. A single
        "auto-generated" flag cannot say half of that, which is why the answer
        is per field and read from the column's own declaration.
        """
        from ..base.ddl import IdentityAttribute

        resolved = []
        for field in cls.primary_key_fields():
            declared = any(
                isinstance(attr, IdentityAttribute) for attr in cls.column_attributes(field)
            )
            if declared or cls._is_database_generated_integer_key(field):
                resolved.append(field)
        return tuple(resolved)

    @classmethod
    def _missing_key_fields_on_insert(cls, record: "ActiveRecordBase") -> Tuple[str, ...]:
        """Key fields this record would insert without a value.

        Asked at INSERT time rather than at construction, because a record is
        created before it is whole: the write path is the first moment the model
        could know every caller-supplied value has arrived. A field that is
        None is missing; a field the database generates is not asked, nor is
        one the application fills in a ``prepare_save_data`` hook.
        """
        from ..backend.errors import ValidationError as DBValidationError

        missing = [
            field for field in cls.required_pk_fields() if getattr(record, field, None) is None
        ]
        if not missing:
            return ()
        raise DBValidationError(
            f"{cls.__name__} cannot be inserted without its primary key "
            f"{cls._name_key_fields(missing)}: no database will generate "
            f"{'it' if len(missing) == 1 else 'them'}, so the row would be "
            f"unaddressable afterwards. Supply "
            f"{cls._name_key_fields(missing)} before saving."
        )

    @staticmethod
    def _name_key_fields(fields: Tuple[str, ...]) -> str:
        """``('a',)`` -> ``a``, ``('a', 'b')`` -> ``a and b`` -- for an error."""
        return " and ".join(f"'{f}'" for f in fields)

    @classmethod
    def required_pk_columns(cls) -> Tuple[str, ...]:
        """Column names of :meth:`required_pk_fields` -- the caller's key columns.

        Spelled in column names because that is what a WHERE tree carries: a
        condition created from ``Model.c.field`` formats the model's column name,
        and so does the tree ``_build_pk_where_predicate` creates. Comparing a
        field name against it would under-report, and a query that does
        constrain the key would be warned about for no reason.
        """
        return tuple(cls.column_name(field) for field in cls.required_pk_fields())

    @classmethod
    def _unconstrained_key_columns(cls, referenced: Set[str]) -> Tuple[str, ...]:
        """Key columns this query's conditions do not mention.

        Only the caller-supplied key columns are asked for. A database-generated
        one is not part of a row's address from the reader's side -- a lookup by
        the generated surrogate alone is a complete lookup, whereas a lookup
        that leaves out a column nobody else can fill is not: it matches every
        value that column can hold. On a table partitioned by that column it
        means scanning every partition, which is the case worth hearing about.

        Args:
            referenced: Column names appearing anywhere in the query's WHERE
                tree, from :func:`referenced_columns`.
        """
        wanted = set(cls.required_pk_columns())
        if not wanted:
            return ()
        return tuple(sorted(wanted - set(referenced or ())))

    @classmethod
    def _insert_pk_exclusions(cls) -> Set[str]:
        """The primary-key fields to leave out of an INSERT's column list.

        The set that keeps a composite key honest: only the key fields the
        database generates go here, so the ones a caller has to give stay in
        the statement with every other column.

        The per-field answer comes first, and the class-wide flag is what is
        left when no key field answers for itself. That ordering is why a
        composite key holding a generated surrogate works even though
        ``__pk_auto_generated__`` is False for the model -- the flag says "the
        model supplies its key", which a key with a database-generated member
        makes untrue, and the per-field answer is the more precise of the two.
        With no identity member the flag decides exactly as before: off means
        every key field is the application's to give (an application-assigned
        key, see :class:`~...field.uuid.UUIDMixin`), on means the whole key is
        the server's to give, which is what a single-column surrogate key has
        always needed.
        """
        identity = set(cls.identity_pk_fields())
        if identity:
            return identity
        if not cls.pk_auto_generated():
            return set()
        return set(cls.primary_key_fields()) & set(cls.model_fields)

    @classmethod
    def required_pk_fields(cls) -> Tuple[str, ...]:
        """Primary key fields a caller must supply on INSERT.

        Decided the same three ways :meth:`_insert_pk_exclusions` decides, and
        for the same reason -- the two answers must be one answer, or a field
        can end up neither excluded nor required, which is a silently null key:

        * a field declared ``IdentityAttribute`` is the database's, so nothing
          is required of the caller for it;
        * otherwise ``__pk_auto_generated__`` decides for the whole key: off
          means the application writes every member, on means the database does,
          and a single-column surrogate key with no identity declaration is the
          ordinary case of the latter -- it requires nothing from the caller;
        * a key holding both kinds is what the per-field answer exists for, and
          then it names the caller's share -- a partition column above all,
          which no engine can infer from the values a row happens to be
          missing.
        """
        identity = set(cls.identity_pk_fields())
        if identity:
            return tuple(f for f in cls.primary_key_fields() if f not in identity)
        if not cls.pk_auto_generated():
            return cls.primary_key_fields()
        return ()

    @classmethod
    def pk_auto_generated(cls) -> bool:
        """Whether the primary key value is supplied by the database.

        Fully derived from the key's own declaration -- there is no switch to
        set and no override to consult. A single-column ``Optional[int]`` key
        with no value generator is a database identity key; a required key, a
        string key, a composite key, or one carrying a generator is the
        application's to supply.
        """
        return bool(cls.identity_pk_fields())

    @classmethod
    def backend_class(cls) -> Optional[Type[Union[StorageBackend, AsyncStorageBackend]]]:
        """The backend implementation class this model is configured with.

        The accessor form of ``__backend_class__``: ``configure()`` writes
        the landing spot, consumers read here. ``None`` before configuration.
        """
        return cls.__backend_class__

    @classmethod
    def connection_config(cls) -> Optional[ConnectionConfig]:
        """The connection configuration this model is configured with.

        The accessor form of ``__connection_config__``: ``configure()``
        resolves callable configurations before storing, so this reads the
        instance it will connect with. ``None`` before configuration.
        """
        return cls.__connection_config__

    @classmethod
    def logging_config(cls) -> Optional[Any]:
        """The logging configuration this model is configured with.

        The accessor form of ``__logging_config__``: ``configure()`` writes
        the landing spot, consumers read here. ``None`` before configuration.
        """
        return cls.__logging_config__

    @classmethod
    def backend(cls) -> Union[StorageBackend, AsyncStorageBackend]:
        """Get storage backend instance.

        Returns the class's __backend__ attribute by default. Subclasses can override
        for dynamic backends.

        Example:
            @classmethod
            def backend(cls):
                if cls.is_archive():
                    return archive_backend
                return cls.__backend__

        Raises:
            DatabaseError: if no backend is available
        """
        if not cls.__backend__:
            raise DatabaseError("No backend configured")
        return cls.__backend__

    @classmethod
    def validate_record(cls, value: Any) -> None:
        """Execute business rule validation.

        Unlike Pydantic's data type validation, this method focuses on business rules like:
        - Field relationship validation (e.g. end date must be after start date)
        - Business constraint validation (e.g. account balance cannot be negative)
        - Uniqueness validation (e.g. username must be unique)
        - State transition validation (e.g. order status change rules)

        Args:
            value: Record instance to validate

        Raises:
            ValidationError: When business rule validation fails

        Example:
            @classmethod
            def validate_record(cls, value):
                if value.end_date <= value.start_date:
                    raise ValidationError("End date must be after start date")
        """
        pass

    def validate_fields(self, *args, **kwargs):
        """Validate model fields and business rules.

        Executes both Pydantic field validation and custom business rule validation.
        Triggers BEFORE_VALIDATE and AFTER_VALIDATE events.

        Raises:
            ValidationError: If validation fails

        Example:
            def validate_fields(self):
                super().validate_fields()
                if self.end_date <= self.start_date:
                    raise ValidationError("End date must be after start date")
        """
        self._trigger_event(ModelEvent.BEFORE_VALIDATE)
        # First execute Pydantic base validation
        self.model_validate(self.model_dump())
        # Then execute record level validation
        self.validate_record(self)
        self._trigger_event(ModelEvent.AFTER_VALIDATE)

    def on(self, event: ModelEvent, handler: Callable) -> None:
        """Register event handler (instance level)"""
        if not hasattr(self, "_event_handlers"):
            self._event_handlers = {event: [] for event in ModelEvent}
        self._event_handlers[event].append(handler)

    def off(self, event: ModelEvent, handler: Callable) -> None:
        """Remove event handler (instance level)"""
        if hasattr(self, "_event_handlers") and handler in self._event_handlers[event]:
            self._event_handlers[event].remove(handler)

    def _trigger_event(self, event: ModelEvent, **kwargs) -> None:
        """Trigger event (instance level).

        A write event carries one ``now`` for the whole event: every handler and
        every timestamp field stamped by this event reads the same value, so
        fields written by one event can never drift by microseconds.
        """
        if ModelEvent.is_write_event(event) and "now" not in kwargs:
            kwargs["now"] = datetime.now(timezone.utc)
        if hasattr(self, "_event_handlers"):
            for handler in self._event_handlers[event]:
                handler(self, **kwargs)

    def _prepare_save_data(self) -> Dict[str, Any]:
        """Prepare data for saving.

        This method processes the model's fields and prepares them for saving
        to the database. It handles tracking changed fields and applying any
        necessary transformations.

        Returns:
            Dict containing the fields to be saved
        """
        data = {}
        if getattr(self, "is_dirty", False):
            # Only include changed fields for existing records
            for field in getattr(self, "_dirty_fields", []):
                value = getattr(self, field)
                data[field] = value
        else:
            # Include all fields for new records
            data = self.model_dump()
        # Generated columns are database-computed: never insert/update them.
        generated = set(self.__class__.get_generated_columns())
        if generated:
            data = {k: v for k, v in data.items() if k not in generated}
        return data

    def _after_save(self, is_new: bool) -> None:
        """Process after save operations.

        This method is called after a successful save operation to handle
        any necessary cleanup or post-save tasks.

        Args:
            is_new: Whether this was a new record
        """
        # Mark record as from database
        self._is_from_db = True
        # Reset change tracking
        self.reset_tracking()

    @classmethod
    def get_feature_handlers(cls) -> List[Callable]:
        """
        Discovers and collects unique feature handlers from the class's MRO.

        This method walks the inheritance hierarchy (MRO) and collects all handlers
        defined in `_feature_handlers` lists within parent classes and mixins.
        It ensures that each handler is unique and maintains a consistent order.

        Returns:
            A list of unique feature handler classes, ordered by their appearance
            in the MRO.
        """
        collected_handlers = {}
        # We iterate through the MRO in reverse. This ensures that handlers
        # from base classes are registered before handlers from child classes.
        for mro_class in reversed(cls.mro()):
            if hasattr(mro_class, "_feature_handlers"):
                for handler in mro_class._feature_handlers:
                    collected_handlers[handler] = True  # Use dict for ordered set
        return list(collected_handlers.keys())

    @classmethod
    def primary_key_field(cls) -> PrimaryKeyDef:
        """Get the Python field name(s) that map to the primary key column(s).

        Single-column PK returns a str, composite PK returns a tuple of column names.
        Override in ColumnNameMixin to reverse-map custom column names.
        """
        return cls.primary_key()

    @classmethod
    def field_generators(cls) -> Dict[str, Any]:
        """Field generators declared by the model's mixins, keyed by field name.

        Field-level ``UseFieldGenerator`` annotations are read directly by the
        generator runner. This hook is the companion path for semantics-only
        mixins (``TimestampMixin``, ``SoftDeleteMixin``) that configure their
        field names at runtime and therefore cannot annotate a field they do
        not declare. Overrides should merge with ``super()`` so several mixins
        can contribute.
        """
        return {}

    @classmethod
    def primary_key_fields(cls) -> Tuple[str, ...]:
        """Primary key field names, as a tuple.

        Empty for a keyless model (``__primary_key__ = None``), matching
        :meth:`primary_key_columns`.
        """
        result = cls.primary_key_field()
        if result is None:
            return ()
        return result if isinstance(result, tuple) else (result,)

    @property
    def is_new_record(self) -> bool:
        """
        Check if this is a new record that hasn't been saved to the database yet.

        For an addressable model this is decided by the primary key: a record
        whose key is unset has never been inserted.

        A keyless model (``__primary_key__ = None``) has no identity to inspect,
        so the provenance flag decides instead: a row loaded from the database
        is not new, anything constructed in Python is.

        Returns:
            bool: True if this is a new record that hasn't been saved to the database,
                  False if this record already exists in the database
        """
        if not self.__class__.addressable():
            return not self._is_from_db
        for field in self.__class__.primary_key_fields():
            if getattr(self, field, None) is None:
                return True
        return not self._is_from_db

    def __setattr__(self, name: str, value: Any):
        """Overridden to track field changes."""
        should_track = (
            name in self.__class__.model_fields
            and hasattr(self, "_original_values")
            and name not in self.__class__.no_track_fields()
        )
        if should_track and name not in self._original_values:
            self._original_values[name] = getattr(self, name, None)

        super().__setattr__(name, value)

        if should_track and getattr(self, name, None) != self._original_values[name]:
            self._dirty_fields.add(name)

    def reset_tracking(self):
        """Reset change tracking state by clearing dirty fields and storing current values."""
        self._dirty_fields.clear()
        self._original_values = self.model_dump()

    @property
    def is_dirty(self) -> bool:
        """Check if record has changes"""
        return len(self._dirty_fields) > 0

    @property
    def dirty_fields(self) -> Set[str]:
        """Get set of changed fields"""
        return self._dirty_fields.copy()

    def get_old_attribute(self, field_name: str) -> Optional[Any]:
        """Get old attribute value."""
        return deepcopy(self._original_values[field_name])

    @property
    def is_from_db(self) -> bool:
        """Indicates if record was loaded from database"""
        return self._is_from_db

    @staticmethod
    def affected_row_count(result: Any, *, inserting: bool) -> int:
        """The row count a driver reported, with "unknown" resolved honestly.

        A driver that cannot report a count returns -1. An INSERT that did not
        raise wrote exactly one row, so that -1 becomes 1; for an UPDATE the
        count is unknown rather than negative, so it is reported as 0.
        """
        if result is None:
            return 0
        affected = getattr(result, "affected_rows", 0) or 0
        if affected < 0:
            return 1 if inserting else 0
        return affected


class IActiveRecord(ActiveRecordBase):
    """Base interface for ActiveRecord models.

    Defines core functionality that all ActiveRecord models must implement, including:
    - Database connection and configuration
    - CRUD operations
    - Field tracking for changes
    - Event handling
    - Validation

    Attributes:
        __table_name__ (str): Database table name
        __primary_key__ (str): Primary key column name (single-column primary keys only)
        __backend__ (StorageBackend): Database storage backend
        __backend_class__ (Type[StorageBackend]): Backend implementation class
        __connection_config__ (ConnectionConfig): Connection configuration
        __logger__ (Logger): Logger instance
        _dirty_fields (Set[str]): Set of modified field names
        __no_track_fields__ (Set[str]): Fields excluded from change tracking
        _original_values (Dict): Original field values before modification
    """

    def _save_internal(self) -> int:
        """
        Internal method for saving the record (either insert or update).

        This method determines whether to perform an insert or update operation based on
        whether this is a new record or an existing one. It handles the complete save
        process including:
        1. Data preparation with mixin processing
        2. Conditional execution of insert or update based on record state
        3. Event triggering (BEFORE_INSERT/AFTER_INSERT or BEFORE_UPDATE/AFTER_UPDATE)
        4. Post-save processing and tracking reset

        For both insert and update operations, if the backend supports RETURNING clauses,
        the methods will utilize them to retrieve relevant data efficiently.

        Returns:
            int: Number of affected rows from the underlying insert or update operation
        """
        is_new = self.is_new_record

        # Prepare data for saving (including mixin processing)
        data = self._prepare_save_data()

        if is_new:
            # INSERT operation for new records
            self._trigger_event(
                ModelEvent.BEFORE_INSERT, data=data, operation=WriteOperation.INSERT
            )
            result = self._insert_internal(data)
            affected = self.affected_row_count(result, inserting=True)
            if affected > 0:
                self._after_save(is_new)
                self.reset_tracking()
            self._trigger_event(ModelEvent.AFTER_INSERT, data=data, result=result)
        else:
            # UPDATE operation for existing records
            dirty_fields = self.dirty_fields.copy()
            self._trigger_event(
                ModelEvent.BEFORE_UPDATE,
                data=data,
                dirty_fields=dirty_fields,
                operation=WriteOperation.UPDATE,
            )
            result = self._update_internal(data)
            affected = self.affected_row_count(result, inserting=False)
            if affected > 0:
                self._after_save(is_new)
                self.reset_tracking()
            # Always trigger AFTER_UPDATE to allow mixins to check result
            self._trigger_event(
                ModelEvent.AFTER_UPDATE, data=data, dirty_fields=dirty_fields, result=result
            )

        return affected

    @abstractmethod
    def save(self) -> int:
        """
        Save the record to database, performing insert or update as appropriate.

        This method implements the core persistence functionality. If the record is
        new (determined by is_new_record property), it performs an INSERT operation.
        If the record already exists, it performs an UPDATE operation with only
        the changed fields.

        The save operation triggers appropriate model events:
        - For new records: BEFORE_INSERT, AFTER_INSERT
        - For existing records: BEFORE_UPDATE, AFTER_UPDATE

        It also handles dirty field tracking to optimize updates.

        Returns:
            int: Number of affected rows in the database
                 - For INSERT operations: typically returns 1 if successful
                 - For UPDATE operations: returns the actual number of updated rows
                   (could be 0 if no fields were changed)

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
            ValidationError: If the model fails validation before saving
        """
        pass

    @abstractmethod
    def delete(self) -> int:
        """
        Delete the record from database.

        This method performs a DELETE operation for the current record. It identifies
        the record to delete using the primary key value and removes it from the database.
        The operation is performed using the model's configured backend.

        The delete operation triggers appropriate model events (BEFORE_DELETE, AFTER_DELETE)
        and updates the internal state of the record.

        Returns:
            int: Number of affected rows in the database
                 - Returns 1 if the record was successfully deleted
                 - Returns 0 if no record matched the primary key (record didn't exist)

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
            ValueError: If the record doesn't have a valid primary key value
        """
        pass

    @classmethod
    @abstractmethod
    def find_one(
        cls: Type["IActiveRecord"], condition: Union[Any, Dict[str, Any]]
    ) -> Optional["IActiveRecord"]:
        """
        Find a single record that matches the specified condition.

        This method queries the database for a record that matches the given condition
        and returns it as an instance of the model class. If no matching record is found,
        it returns None.

        The condition can be specified in multiple ways:
        - As a primary key value (e.g., find_one(123) for primary key = 123)
        - As a dictionary of field-value pairs (e.g., find_one({'username': 'john'}))
        - As a more complex condition using expression objects

        Args:
            condition: The condition to match. Can be a primary key value, a dictionary
                      of field-value pairs, or a more complex condition expression

        Returns:
            Optional[IActiveRecord]: A model instance if a matching record is found, None otherwise

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    @classmethod
    @abstractmethod
    def find_all(
        cls: Type["IActiveRecord"], condition: Optional[Union[List[Any], Dict[str, Any]]] = None
    ) -> List["IActiveRecord"]:
        """
        Find all records that match the specified condition.

        This method queries the database for all records that match the given condition
        and returns them as a list of model instances. If no condition is provided,
        it returns all records from the table.

        Args:
            condition: Optional condition to match. Can be:
                      - A dictionary of field-value pairs (e.g., {'status': 'active'})
                      - A list of conditions for complex queries
                      - None to return all records

        Returns:
            List[IActiveRecord]: A list of model instances that match the condition.
                         Returns an empty list if no records match.

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    @classmethod
    @abstractmethod
    def find_one_or_fail(
        cls: Type["IActiveRecord"], condition: Union[Any, Dict[str, Any]]
    ) -> "IActiveRecord":
        """
        Find a single record that matches the specified condition or raise an exception.

        This method behaves like find_one() but raises a RecordNotFound exception
        if no matching record is found, instead of returning None.

        Args:
            condition: The condition to match. Can be a primary key value, a dictionary
                      of field-value pairs, or a more complex condition expression

        Returns:
            IActiveRecord: A model instance if a matching record is found

        Raises:
            RecordNotFound: If no record matches the specified condition
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    def refresh(self) -> None:
        """Reload record from database by primary key.

        Raises:
            UnaddressableRecordError: If the model declares no primary key;
                reloading needs to know which row this instance is.
        """
        cls = self.__class__
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "refresh")
        if cls.is_composite_pk():
            pk_value = self._get_pk_value()
            if any(v is None for v in pk_value.values()):
                raise DatabaseError("Cannot refresh unsaved record")
        else:
            pk_field = cls.primary_key_field()
            pk_value = getattr(self, pk_field, None)
            if pk_value is None:
                raise DatabaseError("Cannot refresh unsaved record")

        self.log(logging.DEBUG, f"Refreshing {self.__class__.__name__}#{pk_value}")

        record: __class__ = self.find_one(pk_value)

        if record is None:
            raise RecordNotFound(f"Record not found: {self.__class__.__name__}#{pk_value}")

        # Update all field values
        self.__dict__.update(record.__dict__)

        self._is_from_db = True
        self.reset_tracking()


class IAsyncActiveRecord(ActiveRecordBase):
    """Base interface for Asynchronous ActiveRecord models.

    Defines core functionality that all asynchronous ActiveRecord models must implement, including:
    - Asynchronous database connection and configuration
    - Asynchronous CRUD operations
    - Field tracking for changes
    - Event handling
    - Validation

    Attributes:
        __table_name__ (str): Database table name
        __primary_key__ (str): Primary key column name (single-column primary keys only)
        __backend__ (AsyncStorageBackend): Asynchronous database storage backend
        __backend_class__ (Type[AsyncStorageBackend]): Backend implementation class
        __connection_config__ (ConnectionConfig): Connection configuration
        __logger__ (Logger): Logger instance
        _dirty_fields (Set[str]): Set of modified field names
        __no_track_fields__ (Set[str]): Fields excluded from change tracking
        _original_values (Dict): Original field values before modification
    """

    async def _save_internal(self) -> int:
        """
        Internal method for saving the record (either insert or update).

        This method determines whether to perform an insert or update operation based on
        whether this is a new record or an existing one. It handles the complete save
        process including:
        1. Data preparation with mixin processing
        2. Conditional execution of insert or update based on record state
        3. Event triggering (BEFORE_INSERT/AFTER_INSERT or BEFORE_UPDATE/AFTER_UPDATE)
        4. Post-save processing and tracking reset

        For both insert and update operations, if the backend supports RETURNING clauses,
        the methods will utilize them to retrieve relevant data efficiently.

        Returns:
            int: Number of affected rows from the underlying insert or update operation
        """
        is_new = self.is_new_record

        # Prepare data for saving (including mixin processing)
        data = self._prepare_save_data()

        if is_new:
            # INSERT operation for new records
            await self._trigger_event(
                ModelEvent.BEFORE_INSERT, data=data, operation=WriteOperation.INSERT
            )
            result = await self._insert_internal(data)
            affected = self.affected_row_count(result, inserting=True)
            if affected > 0:
                self._after_save(is_new)
                self.reset_tracking()
            await self._trigger_event(ModelEvent.AFTER_INSERT, data=data, result=result)
        else:
            # UPDATE operation for existing records
            dirty_fields = self.dirty_fields.copy()
            await self._trigger_event(
                ModelEvent.BEFORE_UPDATE,
                data=data,
                dirty_fields=dirty_fields,
                operation=WriteOperation.UPDATE,
            )
            result = await self._update_internal(data)
            affected = self.affected_row_count(result, inserting=False)
            if affected > 0:
                self._after_save(is_new)
                self.reset_tracking()
            # Always trigger AFTER_UPDATE to allow mixins to check result
            await self._trigger_event(
                ModelEvent.AFTER_UPDATE, data=data, dirty_fields=dirty_fields, result=result
            )

        return affected

    @abstractmethod
    async def save(self) -> int:
        """
        Save the record to database asynchronously, performing insert or update as appropriate.

        This method implements the core persistence functionality. If the record is
        new (determined by is_new_record property), it performs an INSERT operation.
        If the record already exists, it performs an UPDATE operation with only
        the changed fields.

        The save operation triggers appropriate model events:
        - For new records: BEFORE_INSERT, AFTER_INSERT
        - For existing records: BEFORE_UPDATE, AFTER_UPDATE

        It also handles dirty field tracking to optimize updates.

        Returns:
            int: Number of affected rows in the database
                 - For INSERT operations: typically returns 1 if successful
                 - For UPDATE operations: returns the actual number of updated rows
                   (could be 0 if no fields were changed)
        """
        pass

    @abstractmethod
    async def delete(self) -> int:
        """
        Delete the record from database asynchronously.

        This method performs a DELETE operation for the current record. It identifies
        the record to delete using the primary key value and removes it from the database.
        The operation is performed using the model's configured backend.

        The delete operation triggers appropriate model events (BEFORE_DELETE, AFTER_DELETE)
        and updates the internal state of the record.

        Returns:
            int: Number of affected rows in the database
                 - Returns 1 if the record was successfully deleted
                 - Returns 0 if no record matched the primary key (record didn't exist)

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
            ValueError: If the record doesn't have a valid primary key value
        """
        pass

    @classmethod
    @abstractmethod
    async def find_one(
        cls: Type["IAsyncActiveRecord"], condition: Union[Any, Dict[str, Any]]
    ) -> Optional["IAsyncActiveRecord"]:
        """
        Find a single record that matches the specified condition asynchronously.

        This method queries the database for a record that matches the given condition
        and returns it as an instance of the model class. If no matching record is found,
        it returns None.

        The condition can be specified in multiple ways:
        - As a primary key value (e.g., find_one(123) for primary key = 123)
        - As a dictionary of field-value pairs (e.g., find_one({'username': 'john'}))
        - As a more complex condition using expression objects

        Args:
            condition: The condition to match. Can be a primary key value, a dictionary
                      of field-value pairs, or a more complex condition expression

        Returns:
            Optional[IAsyncActiveRecord]: A model instance if a matching record is found, None otherwise

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    @classmethod
    @abstractmethod
    async def find_all(
        cls: Type["IAsyncActiveRecord"],
        condition: Optional[Union[List[Any], Dict[str, Any]]] = None,
    ) -> List["IAsyncActiveRecord"]:
        """
        Find all records that match the specified condition asynchronously.

        This method queries the database for all records that match the given condition
        and returns them as a list of model instances. If no condition is provided,
        it returns all records from the table.

        Args:
            condition: Optional condition to match. Can be:
                      - A dictionary of field-value pairs (e.g., {'status': 'active'})
                      - A list of conditions for complex queries
                      - None to return all records

        Returns:
            List[IAsyncActiveRecord]: A list of model instances that match the condition.
                         Returns an empty list if no records match.

        Raises:
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    @classmethod
    @abstractmethod
    async def find_one_or_fail(
        cls: Type["IAsyncActiveRecord"], condition: Union[Any, Dict[str, Any]]
    ) -> "IAsyncActiveRecord":
        """
        Find a single record that matches the specified condition or raise an exception asynchronously.

        This method behaves like find_one() but raises a RecordNotFound exception
        if no matching record is found, instead of returning None.

        Args:
            condition: The condition to match. Can be a primary key value, a dictionary
                      of field-value pairs, or a more complex condition expression

        Returns:
            IAsyncActiveRecord: A model instance if a matching record is found

        Raises:
            RecordNotFound: If no record matches the specified condition
            DatabaseError: If there are issues connecting to or executing against
                          the database
        """
        pass

    async def refresh(self) -> None:
        """Reload record from database asynchronously by primary key.

        Raises:
            UnaddressableRecordError: If the model declares no primary key;
                reloading needs to know which row this instance is.
        """
        cls = self.__class__
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "refresh")
        if cls.is_composite_pk():
            pk_value = self._get_pk_value()
            if any(v is None for v in pk_value.values()):
                raise DatabaseError("Cannot refresh unsaved record")
        else:
            pk_field = cls.primary_key_field()
            pk_value = getattr(self, pk_field, None)
            if pk_value is None:
                raise DatabaseError("Cannot refresh unsaved record")

        self.log(logging.DEBUG, f"Refreshing {self.__class__.__name__}#{pk_value}")

        record: __class__ = await self.find_one(pk_value)

        if record is None:
            raise RecordNotFound(f"Record not found: {self.__class__.__name__}#{pk_value}")

        # Update all field values
        self.__dict__.update(record.__dict__)

        self._is_from_db = True
        self.reset_tracking()
