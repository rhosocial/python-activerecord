# src/rhosocial/activerecord/base/derivation.py
"""Turn a ModelDDLDeclaration declaration into statement objects.

``_TableDeriver`` is the public surface: it binds a declaration to the
dialect that answers it and produces column definitions, the facts-only
``CreateTableRequest``, single statements, ordered plans and dialect-only
decisions (partition suggestion consumption, generated-key parts).

This lives on the ActiveRecord side of the boundary: it reads the declaration
surface and builds the generic statement expressions.  It never imports a
concrete backend, and it never decides *policy*: whether indexes or comments
are inlined is the caller's explicit choice.
"""

from __future__ import annotations

import copy
from typing import Any, List, Optional, Sequence, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ..backend.suggestion.definitions import (
        PartitionRequest,
        PartitionSuggestionResolution,
    )
    from .ddl_execution import TableDDLPlan

from ..backend.dialect.exceptions import (
    UnsupportedDataTypeError,
    UnsupportedFeatureError,
)
from ..backend.suggestion.protocols import GeneratedKeySuggestionSupport
from ..backend.suggestion.definitions import (
    GeneratedKeyAction,
    GeneratedKeyOptions,
    GeneratedKeyRequest,
    add_constraint_statements,
    comment_statements,
    create_index_statements,
)
from ..backend.expression.bases import BaseExpression
from ..backend.expression.objects import Index, Table
from ..backend.expression.statements import (
    ColumnCommentClause,
    ColumnConstraint,
    ColumnDefinition,
    CommentOnStatement,
    CreateTableOptions,
    CreateTableStatement,
    DropTableStatement,
    IndexDefinition,
    TableCheckConstraint,
    TableForeignKeyConstraint,
    TablePrimaryKeyConstraint,
    TableUniqueConstraint,
)
from ..backend.expression.statements import (
    CreateIndexStatement,
    DropIndexStatement,
)
from ..backend.expression.types import DataType
from .annotation_lookup import describe_annotation, strip_annotation, table_entry_for
from .ddl import ModelDDLDeclaration, ColumnOptions, IdentityAttribute
from .fields import UseFieldGenerator, UseSqlType


class _TableDeriver:
    """Build one model declaration into statements, requests and plans.

    The planner binds the declaration source to the dialect that will answer
    it, so every method reads that same pair instead of taking two loose
    arguments.  It never executes anything and never renders SQL: it produces
    expression objects, the facts-only ``CreateTableRequest`` a backend
    suggestion consumes, and the ordered ``TableDDLPlan`` the executor applies.

    This class is the public derivation surface.  The module-level helpers it
    calls are private implementation: a caller never assembles a statement by
    naming a function.
    """

    def __init__(self, source: "ModelDDLDeclaration", dialect: Any) -> None:
        self.source = source
        self.dialect = dialect

    # -- column material ----------------------------------------------------

    def column_definitions(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        include_comments: bool = False,
    ) -> Tuple[Any, ...]:
        """The typed column definitions the declaration renders as."""
        return _column_definitions(
            self.source,
            self.dialect,
            column_order=column_order,
            include_comments=include_comments,
        )

    # -- facts-only request -------------------------------------------------

    def create_request(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        if_not_exists: bool = False,
    ) -> Any:
        """The facts-only CREATE request the backend suggestion answers."""
        return _create_table_request(
            self.source,
            self.dialect,
            column_order=column_order,
            if_not_exists=if_not_exists,
        )

    # -- create -------------------------------------------------------------

    def create_statement(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        include_indexes: bool = False,
        include_comments: bool = False,
        include_foreign_keys: bool = True,
        if_not_exists: bool = False,
    ) -> Any:
        """The single CREATE TABLE expression, without its chain."""
        return _create_table_statement(
            self.source,
            self.dialect,
            column_order=column_order,
            include_indexes=include_indexes,
            include_comments=include_comments,
            include_foreign_keys=include_foreign_keys,
            if_not_exists=if_not_exists,
        )

    def create_index_statements(self) -> Tuple[Any, ...]:
        return _create_index_statements(self.source, self.dialect)

    def comment_statements(self) -> Tuple[Any, ...]:
        return _comment_on_statements(self.source, self.dialect)

    def create_plan(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
    ) -> "TableDDLPlan":
        """The ordered CREATE chain, with the backend's failure policy."""
        return _create_table_plan(
            self.source,
            self.dialect,
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        )

    def create_statements(
        self,
        *,
        column_order: Optional[Sequence[str]] = None,
        prefer_inline: Optional[bool] = None,
        if_not_exists: bool = False,
    ) -> Tuple[Any, ...]:
        """The executable statements of the CREATE plan."""
        return self.create_plan(
            column_order=column_order,
            prefer_inline=prefer_inline,
            if_not_exists=if_not_exists,
        ).statements

    # -- drop --------------------------------------------------------------

    def drop_statement(
        self,
        *,
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> Any:
        """The single DROP TABLE expression, without dependent objects."""
        return _drop_table_statement(
            self.source,
            self.dialect,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )

    def drop_index_statements(self, *, if_exists: bool = False) -> Tuple[Any, ...]:
        return _drop_index_statements(self.source, self.dialect, if_exists=if_exists)

    def drop_plan(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> "TableDDLPlan":
        """The ordered DROP chain, with the backend's failure policy."""
        return _drop_table_plan(
            self.source,
            self.dialect,
            inbound_foreign_keys=tuple(inbound_foreign_keys or ()),
            owned_sequences=tuple(owned_sequences or ()),
            external_sequences=tuple(external_sequences or ()),
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        )

    def drop_statements(
        self,
        *,
        inbound_foreign_keys: Sequence[str] = (),
        owned_sequences: Sequence[str] = (),
        external_sequences: Sequence[str] = (),
        if_exists: bool = False,
        cascade: bool = False,
        restrict: bool = False,
        purge: bool = False,
    ) -> Tuple[Any, ...]:
        """The executable statements of the DROP plan."""
        return self.drop_plan(
            inbound_foreign_keys=inbound_foreign_keys,
            owned_sequences=owned_sequences,
            external_sequences=external_sequences,
            if_exists=if_exists,
            cascade=cascade,
            restrict=restrict,
            purge=purge,
        ).statements

    # -- dialect-only decisions --------------------------------------------

    @staticmethod
    def partition_suggestion_outcome(dialect: Any, request: Any) -> Any:
        """One partition operation's suggestion, structure kept distinct."""
        return _partition_suggestion_outcome(dialect, request)

    @staticmethod
    def partition_suggestion_operations(dialect: Any, request: Any) -> Any:
        return _partition_suggestion_operations(dialect, request)

    @staticmethod
    def integer_auto_increment_parts(dialect: Any, data_type: Any) -> tuple:
        """``(storage type, auto-increment attributes)`` for a bare int field."""
        return _integer_auto_increment_parts(dialect, data_type)


def _translated_column_attributes(source: ModelDDLDeclaration, field: str, dialect: Any) -> list:
    """Translate AR-layer column attributes into expression-layer clauses.

    Translation is the deriver's job. The dialect's ``translate_ar_attribute``
    is deprecated: doing this at render time left AR-layer objects leaking into
    ``ColumnDefinition.attributes`` and forced every dialect to accommodate
    them. Here the model declaration is resolved once, up front.

    ``IdentityAttribute`` is a marker — the generated-value suggestion decides
    the actual mechanism — so it is consumed here rather than rendered.
    """
    from .ddl import CharacterSetAttribute, CollationAttribute, IdentityAttribute
    from ..backend.expression.statements import (
        CharacterSetClause,
        CollationClause,
    )

    translated: list = []
    for attribute in source.column_attributes(field):
        if isinstance(attribute, IdentityAttribute):
            continue
        if isinstance(attribute, CollationAttribute):
            translated.append(CollationClause(dialect, attribute.name))
        elif isinstance(attribute, CharacterSetAttribute):
            translated.append(CharacterSetClause(dialect, attribute.name))
        else:
            # Already an expression-layer clause.
            translated.append(attribute)
    return translated


def _normalise_column_options(source: ModelDDLDeclaration, field: str) -> tuple:
    """One field's column options, normalised to a tuple.

    The declaration surface answers ``None``, one option, or a sequence of
    them; every consumer wants the same tuple shape, so the normalisation
    lives here rather than being repeated by the deriver and the differ.
    """
    options = source.column_options(field)
    if options is None:
        return ()
    if isinstance(options, ColumnOptions):
        return (options,)
    return tuple(options)


def _resolve_column_definition_class(
    source: ModelDDLDeclaration, field: str, options: tuple
) -> Tuple[Any, Tuple[Any, ...]]:
    """The column class every option on *field* agrees on, and those options.

    Each :class:`~rhosocial.activerecord.base.ddl.ColumnOptions` declares the
    column-definition class it needs through ``column_definition_class()``.
    Options that disagree describe two different column shapes for one field,
    so the declaration is refused by name rather than satisfied by picking one.
    """
    classes: List[Any] = []
    for option in options:
        column_class = option.column_definition_class()
        if column_class not in classes:
            classes.append(column_class)
    if len(classes) > 1:
        names = ", ".join(getattr(cls, "__name__", repr(cls)) for cls in classes)
        raise ValueError(
            f"{source.table_name()}.{field} declares column options that "
            f"require conflicting column definition classes: {names}"
        )
    return (classes[0] if classes else ColumnDefinition), options


def _apply_column_options(
    source: ModelDDLDeclaration,
    field: str,
    options: tuple,
    column: ColumnDefinition,
) -> None:
    """Transfer every option's backend-specific state onto *column*.

    ``apply_to`` is the only channel that carries state beyond the generic
    constructor arguments, so a failure there is surfaced with the field and
    the two classes named.  A custom option class that declares a custom
    column class yet inherits the base no-op ``apply_to`` would drop its
    state silently; that is refused here as well.
    """
    for option in options:
        inherits_noop_apply = type(option).apply_to is ColumnOptions.apply_to
        if inherits_noop_apply:
            state = getattr(option, "__dict__", None) or {}
            if state or type(column) is not ColumnDefinition:
                raise TypeError(
                    f"{source.table_name()}.{field}: {type(option).__name__} "
                    f"declares {type(column).__name__} but does not override "
                    f"apply_to(), so its options would be dropped silently"
                )
        try:
            option.apply_to(column)
        except TypeError as exc:
            raise TypeError(
                f"{source.table_name()}.{field}: {type(option).__name__}.apply_to "
                f"refused {type(column).__name__}: {exc}"
            ) from exc
        except ValueError as exc:
            raise ValueError(
                f"{source.table_name()}.{field}: {type(option).__name__}.apply_to "
                f"refused {type(column).__name__}: {exc}"
            ) from exc


def _column_definitions(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    column_order: Optional[Sequence[str]] = None,
    include_comments: bool = False,
) -> Tuple[ColumnDefinition, ...]:
    """Build the column-definition clauses for *source* (the "sub-clause" step).

    Each field resolves its storage type (declared first, dialect suggestion as
    a default), consumes the integer-auto-increment suggestion for a generated
    integer key, and carries its constraints/attributes/comment/generated
    expression.  Its declared :class:`ColumnOptions`, if any, choose the
    column-definition class and are applied through ``apply_to`` after the
    generic arguments are in place.  This is the reusable half of
    :func:`_create_table_statement`.
    """
    fields = _ordered_fields(source, column_order)
    columns: List[ColumnDefinition] = []
    for field in fields:
        data_type = _resolve_type(source, field, dialect)
        if data_type is None:
            raise ValueError(f"{source.table_name()}.{field} declares no SQL type")
        comment_text = source.column_comment(field)
        comment = (
            ColumnCommentClause(dialect, comment_text)
            if include_comments and comment_text is not None
            else None
        )
        generated = source.generated_column(field)
        generated_expression = generated(dialect) if generated is not None else None
        # Distinguish an explicit IdentityAttribute from a framework-inferred
        # identity (Optional[int] single-column PK). An inferred key degrades to
        # a plain column when the backend has no mechanism — that is the default
        # many models and shared fixtures rely on. Only an explicit declaration
        # that cannot be honoured is an error (decision-graph step 5).
        declared_identity = _has_declared_identity(source, field)
        identity = _has_identity(source, field, data_type)
        auto_increment = None
        if identity:
            if isinstance(dialect, GeneratedKeySuggestionSupport):
                request = GeneratedKeyRequest(
                    default_type=data_type,
                    options=_generated_key_options(source, field),
                    declared=declared_identity,
                    namespace=source.schema_name(),
                    owner=f"{source.table_name()}.{source.column_name(field)}",
                )
                answer = dialect.suggest_generated_key(request)
                refused = [option for option in answer.options if not option.honoured]
                if refused and declared_identity:
                    names = ", ".join(
                        f"{option.name}={option.value} ({option.reason})" for option in refused
                    )
                    raise ValueError(
                        f"{source.table_name()}.{field} requests generated-key "
                        f"options {type(dialect).__name__} cannot honour: {names}. "
                        f"Declare a supported option or cancel the marker."
                    )
                if answer.actionable:
                    if answer.storage_type is not None:
                        data_type = answer.storage_type
                    if answer.clause is not None:
                        auto_increment = answer.clause
                elif declared_identity:
                    raise ValueError(
                        f"{source.table_name()}.{field} is explicitly declared as a "
                        f"database-generated key, but {type(dialect).__name__} reports "
                        f"'{answer.action.value}'. Cancel the auto-increment marker "
                        f"or declare the mechanism explicitly."
                    )
            elif declared_identity:
                # No generated-key protocol at all: an inferred identity
                # degrades to a plain column, but an explicit declaration that
                # cannot be honoured is an error.
                raise ValueError(
                    f"{source.table_name()}.{field} is explicitly declared as a "
                    f"database-generated key, but {type(dialect).__name__} implements "
                    f"no generated-key suggestion. Cancel the auto-increment marker "
                    f"or declare the mechanism explicitly."
                )

        attributes = _translated_column_attributes(source, field, dialect)
        if auto_increment is not None:
            attributes.append(auto_increment)
        options = _normalise_column_options(source, field)
        column_class, options = _resolve_column_definition_class(source, field, options)
        column = column_class(
            dialect,
            source.column_name(field),
            data_type,
            constraints=_column_constraints(source, field, data_type, dialect),
            comment=comment,
            generated_expression=generated_expression,
            attributes=attributes,
        )
        _apply_column_options(source, field, options, column)
        columns.append(column)
    return tuple(columns)


def _create_table_statement(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    column_order: Optional[Sequence[str]] = None,
    include_indexes: bool = False,
    include_comments: bool = False,
    include_foreign_keys: bool = True,
    if_not_exists: bool = False,
) -> CreateTableStatement:
    """Build a CREATE TABLE statement from *source*.

    A field with no SQL declaration of its own takes the dialect's **suggested**
    storage declaration (``suggest_data_types``), which is a default and
    never overrides a declaration. A single-column integer primary key the
    model says the database generates gets an identity declaration, so the DDL
    agrees with the write path (``required_pk_fields`` asks the caller for
    nothing there).

    ``column_order`` names database columns; it must cover every column
    exactly once (an incomplete list would silently append the rest).
    ``include_indexes`` / ``include_comments`` are explicit policy choices:
    this function never consults dialect capabilities to decide them.
    ``include_foreign_keys=False`` leaves table-level foreign keys out so a
    caller can add them after the table exists (they are the last step of the
    planned chain); every other constraint stays in the declaration.
    """
    columns = _column_definitions(
        source, dialect, column_order=column_order, include_comments=include_comments
    )

    indexes: List[IndexDefinition] = []
    if include_indexes:
        indexes = [_inline_index(source, index, dialect) for index in _indexes(source)]

    table_constraints = list(source.table_constraints())
    if not include_foreign_keys:
        table_constraints = [
            constraint
            for constraint in table_constraints
            if not isinstance(constraint.branch, TableForeignKeyConstraint)
        ]

    options = _table_options(source)
    if options is not None:
        options.dialect = dialect
        if not include_comments and options.comment is not None:
            options = copy.copy(options)
            options.dialect = dialect
            options.comment = None

    partition = _table_partition(source)
    if partition is not None:
        partition.dialect = dialect

    return CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, source.table_name()),
        columns=columns,
        indexes=indexes,
        table_constraints=table_constraints,
        table_options=options,
        storage_options=source.table_storage_options(),
        partition=partition,
        tablespace=source.table_tablespace(),
        inherits=source.table_inherits(),
        if_not_exists=if_not_exists,
    )


def _create_table_request(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    column_order: Optional[Sequence[str]] = None,
    if_not_exists: bool = False,
) -> Any:
    """The facts-only CREATE TABLE request derived from *source*.

    It carries shapes, never SQL: column facts, the primary-key shape, index
    and constraint shapes, comment presence, the partition declaration and
    the generated-key preference. The dialect turns them into an answer.
    """
    from ..backend.suggestion.definitions import (
        ColumnShape,
        CreateTableRequest,
        PartitionProperty,
        PartitionRequest,
        TableKind,
    )

    fields = _ordered_fields(source, column_order)
    columns = tuple(
        ColumnShape(
            name=source.column_name(field),
            nullable=source.field_is_optional(field),
            generated=source.generated_column(field) is not None,
            has_comment=source.column_comment(field) is not None,
        )
        for field in fields
    )
    partition = _table_partition(source)
    partition_request = None
    if partition is not None:
        partition_request = PartitionRequest.for_build(
            strategy=getattr(partition, "method", "RANGE"),
            keys=tuple(getattr(partition, "keys", ())),
            requested=(PartitionProperty.TABLE,),
        )
    return CreateTableRequest(
        table=Table(dialect, source.table_name()),
        table_kind=TableKind.PARTITIONED if partition is not None else TableKind.REGULAR,
        columns=columns,
        primary_key=_primary_key_shape(source, fields),
        indexes=_index_shapes(source),
        constraints=_constraint_shapes(source),
        comments=_comment_shape(source),
        partition=partition_request,
        generated_key=_generated_key_request(source, dialect, fields),
        if_not_exists=if_not_exists,
        table_options=_table_options(source),
        storage=source.table_storage_options(),
        tablespace=source.table_tablespace(),
        inherits=tuple(source.table_inherits() or ()),
    )


def _create_table_plan(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    column_order: Optional[Sequence[str]] = None,
    prefer_inline: Optional[bool] = None,
    if_not_exists: bool = False,
) -> TableDDLPlan:
    """Build the ordered plan that creates a table on *dialect*.

    A table is an object graph, not one statement: a generated-key sequence
    comes first, the table follows, then partition children, standalone
    indexes and comments, and foreign keys last.  The backend's suggestion
    names that order; the layout answer decides inline vs separate when the
    suggestion does not order the chain.  ``prefer_inline`` overrides the
    backend decision explicitly: ``True`` inlines, ``False`` splits, and the
    ordered plan is not consulted.

    When the dialect implements no layout protocol, the safe SQL-standard
    default is split. A layout suggestion whose ``state`` is "unsupported"
    raises so the caller gets a clear signal rather than a silently skipped
    table.

    The plan keeps the backend's own transactional-DDL answer and derives the
    failure policy from the statements actually materialised: a chain that
    cannot roll back is ``STOP_AND_REPORT`` and carries the matching advisories.
    """
    from ..backend.suggestion import (
        TableStep,
        TableStepRole,
        chain_advisories,
        dialect_transactional_ddl,
        failure_policy,
    )
    from ..backend.suggestion.protocols import (
        CreateTableLayoutSuggestionSupport,
        CreateTableSuggestionSupport,
    )
    from .ddl_execution import TableDDLOperation, TableDDLPlan

    suggestion = None
    planned_steps = ()
    layout = None
    if prefer_inline is not None:
        inline = prefer_inline
    else:
        if isinstance(dialect, CreateTableSuggestionSupport):
            request = _create_table_request(
                source, dialect, column_order=column_order, if_not_exists=if_not_exists
            )
            suggestion = dialect.suggest_create_table(request)
        if suggestion is not None and suggestion.steps:
            planned_steps = suggestion.steps
            layout = suggestion.layout
            inline = False
        elif isinstance(dialect, CreateTableLayoutSuggestionSupport):
            layout = dialect.suggest_create_table_layout()
            if layout.state == "unsupported":
                raise ValueError(
                    f"{type(dialect).__name__} reports no CREATE TABLE layout for "
                    f"{source.table_name()}"
                )
            inline = layout.strategy == "single"
        else:
            inline = False  # SQL-standard safe default: split

    if planned_steps:
        inline_index = bool(layout.inline_index) if layout is not None else False
        inline_comment = bool(layout.inline_comment) if layout is not None else False
    else:
        inline_index = inline
        inline_comment = inline
    defers_foreign_keys = any(step.role is TableStepRole.CONSTRAINT for step in planned_steps)
    create = _create_table_statement(
        source,
        dialect,
        column_order=column_order,
        include_indexes=inline_index,
        include_comments=inline_comment,
        include_foreign_keys=not defers_foreign_keys,
        if_not_exists=if_not_exists,
    )

    if not planned_steps:
        ordered: List[Tuple[TableStepRole, Any]] = [(TableStepRole.TABLE, create)]
        if not inline_index:
            ordered.extend(
                (TableStepRole.INDEX, statement)
                for statement in _create_index_statements(source, dialect)
            )
        if not inline_comment:
            ordered.extend(
                (TableStepRole.COMMENT, statement)
                for statement in _comment_on_statements(source, dialect)
            )
    else:
        planned_roles = {step.role for step in planned_steps}
        pools = {
            TableStepRole.GENERATED_KEY_OBJECT: [
                step.statement
                for step in planned_steps
                if step.role is TableStepRole.GENERATED_KEY_OBJECT and step.statement is not None
            ],
            TableStepRole.TABLE: [create],
            TableStepRole.PARTITION_CHILD: [],
            # A role is materialised only where the backend planned it: a
            # backend that has no mechanism for standalone comments plans no
            # COMMENT step, and inventing one here would add DDL it cannot
            # render. The same guard keeps index/constraint pools from
            # reappearing after a plan that deliberately left them out.
            TableStepRole.INDEX: (
                []
                if inline_index or TableStepRole.INDEX not in planned_roles
                else list(_create_index_statements(source, dialect))
            ),
            TableStepRole.COMMENT: (
                []
                if inline_comment or TableStepRole.COMMENT not in planned_roles
                else list(_comment_on_statements(source, dialect))
            ),
            TableStepRole.CONSTRAINT: (
                list(_build_foreign_key_statements(source, dialect)) if defers_foreign_keys else []
            ),
        }
        ordered = []
        for step in planned_steps:
            pool = pools.get(step.role)
            # A step that already carries its statement is authoritative: use
            # it and retire the derivation-built fallback in the same position
            # so the DDL is never applied twice. A step without one falls back
            # to the pool, which keeps the plan order for partially materialised
            # roles.
            if step.statement is not None and step.role is not TableStepRole.TABLE:
                ordered.append((step.role, step.statement))
                if pool:
                    pool.pop(0)
                continue
            if pool:
                ordered.append((step.role, pool.pop(0)))
        # A plan that named fewer steps than there are statements must not lose
        # DDL: append the leftovers in their declared order after the plan.
        for role, pool in pools.items():
            ordered.extend((role, statement) for statement in pool)

    statements = tuple(statement for _, statement in ordered)
    steps = tuple(TableStep(role, statement) for role, statement in ordered)
    transactional = (
        suggestion.transactional_ddl
        if suggestion is not None
        else dialect_transactional_ddl(dialect)
    )
    return TableDDLPlan(
        operation=TableDDLOperation.CREATE,
        table_name=source.table_name(),
        statements=statements,
        steps=steps,
        transactional_ddl=transactional,
        failure_policy=failure_policy(transactional, len(statements)),
        advisories=chain_advisories(transactional, len(statements)),
        inline=len(steps) == 1 and steps[0].role is TableStepRole.TABLE,
        alternatives=tuple(suggestion.alternatives) if suggestion is not None else (),
        reason=suggestion.reason if suggestion is not None else "",
        property_reports=(tuple(suggestion.property_reports) if suggestion is not None else ()),
    )


def _create_table_statements(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    column_order: Optional[Sequence[str]] = None,
    prefer_inline: Optional[bool] = None,
    if_not_exists: bool = False,
) -> Tuple[Any, ...]:
    """The executable statements of :func:`_create_table_plan`."""
    return _create_table_plan(
        source,
        dialect,
        column_order=column_order,
        prefer_inline=prefer_inline,
        if_not_exists=if_not_exists,
    ).statements


def _drop_table_statement(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    if_exists: bool = False,
    cascade: bool = False,
    restrict: bool = False,
    purge: bool = False,
) -> DropTableStatement:
    """Build a DROP TABLE statement from *source*.

    ``cascade``/``restrict``/``purge`` mirror :class:`DropTableStatement`'s
    dependency-handling flags; capability gating (whether the dialect renders
    them) stays in the dialect's ``format_drop_table_statement``.
    """
    return DropTableStatement(
        dialect,
        Table(dialect, source.table_name()),
        if_exists=if_exists,
        cascade=cascade,
        restrict=restrict,
        purge=purge,
    )


def _drop_table_plan(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    inbound_foreign_keys: Tuple[str, ...] = (),
    owned_sequences: Tuple[str, ...] = (),
    external_sequences: Tuple[str, ...] = (),
    if_exists: bool = False,
    cascade: bool = False,
    restrict: bool = False,
    purge: bool = False,
) -> TableDDLPlan:
    """Build the ordered plan that drops a table on *dialect*.

    It is the reverse of the create order: dependent constraints go first,
    then the table, then sequences that outlive it. ``owned_sequences`` are
    reported to the dialect (the engine usually drops them with the table);
    ``external_sequences`` become explicit steps after it. With no dependent
    facts the chain is the single DROP TABLE statement.

    A step the backend planned but could not materialise (a dependent
    constraint it has no DROP syntax for) is not executable, so it is left out
    of the chain exactly as before; the answer's refusal reason and
    alternatives still travel on the plan.
    """
    from ..backend.suggestion import (
        TableStep,
        TableStepRole,
        chain_advisories,
        dialect_transactional_ddl,
        failure_policy,
    )
    from ..backend.suggestion.protocols import DropTableSuggestionSupport
    from .ddl_execution import TableDDLOperation, TableDDLPlan

    statement = _drop_table_statement(
        source,
        dialect,
        if_exists=if_exists,
        cascade=cascade,
        restrict=restrict,
        purge=purge,
    )
    answer = None
    ordered: Tuple[TableStep, ...] = ()
    if isinstance(dialect, DropTableSuggestionSupport):
        from ..backend.suggestion.definitions import DropTableRequest, TableKind

        partitioned = _table_partition(source) is not None
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=statement.table,
                table_kind=TableKind.PARTITIONED if partitioned else TableKind.REGULAR,
                partitioned=partitioned,
                inbound_foreign_keys=inbound_foreign_keys,
                owned_sequences=owned_sequences,
                external_sequences=external_sequences,
                if_exists=if_exists,
                cascade=cascade,
                restrict=restrict,
                purge=purge,
            )
        )
        executable = tuple(step for step in answer.steps if step.statement is not None)
        if executable:
            ordered = executable
        elif answer.statements:
            ordered = tuple(TableStep(TableStepRole.TABLE, item) for item in answer.statements)
    if not ordered:
        ordered = (TableStep(TableStepRole.TABLE, statement),)

    statements = tuple(step.statement for step in ordered)
    transactional = (
        answer.transactional_ddl if answer is not None else dialect_transactional_ddl(dialect)
    )
    return TableDDLPlan(
        operation=TableDDLOperation.DROP,
        table_name=source.table_name(),
        statements=statements,
        steps=ordered,
        transactional_ddl=transactional,
        failure_policy=failure_policy(transactional, len(statements)),
        advisories=chain_advisories(transactional, len(statements)),
        inline=len(ordered) == 1 and ordered[0].role is TableStepRole.TABLE,
        alternatives=tuple(answer.alternatives) if answer is not None else (),
        reason=answer.reason if answer is not None else "",
        property_reports=(tuple(answer.property_reports) if answer is not None else ()),
    )


def _drop_table_statements(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    inbound_foreign_keys: Tuple[str, ...] = (),
    owned_sequences: Tuple[str, ...] = (),
    external_sequences: Tuple[str, ...] = (),
    if_exists: bool = False,
    cascade: bool = False,
    restrict: bool = False,
    purge: bool = False,
) -> Tuple[Any, ...]:
    """The executable statements of :func:`_drop_table_plan`."""
    return _drop_table_plan(
        source,
        dialect,
        inbound_foreign_keys=inbound_foreign_keys,
        owned_sequences=owned_sequences,
        external_sequences=external_sequences,
        if_exists=if_exists,
        cascade=cascade,
        restrict=restrict,
        purge=purge,
    ).statements


def _create_index_statements(
    source: ModelDDLDeclaration,
    dialect: Any,
) -> Tuple[CreateIndexStatement, ...]:
    return create_index_statements(
        dialect, Table(dialect, source.table_name()), _index_shapes(source)
    )


def _drop_index_statements(
    source: ModelDDLDeclaration,
    dialect: Any,
    *,
    if_exists: bool = False,
) -> Tuple[DropIndexStatement, ...]:
    return tuple(
        DropIndexStatement(
            dialect,
            index=Index(dialect, index.name),
            table=Table(dialect, source.table_name()),
            if_exists=if_exists,
        )
        for index in _indexes(source)
    )


def _comment_on_statements(
    source: ModelDDLDeclaration,
    dialect: Any,
) -> Tuple[CommentOnStatement, ...]:
    return comment_statements(dialect, Table(dialect, source.table_name()), _comment_shape(source))


def _comment_shape(source: ModelDDLDeclaration) -> Any:
    """The comment facts -- presence and text -- for one table declaration."""
    from ..backend.suggestion.definitions import CommentShape

    options = _table_options(source)
    table_comment = options.comment if options is not None else None
    fields = [
        field for field in source.ddl_field_names() if source.column_comment(field) is not None
    ]
    return CommentShape(
        table=table_comment is not None,
        columns=tuple(source.column_name(field) for field in fields),
        table_text=table_comment.comment if table_comment is not None else None,
        column_texts=tuple(source.column_comment(field) for field in fields),
    )


# -- columns ---------------------------------------------------------------


def _ordered_fields(
    source: ModelDDLDeclaration, column_order: Optional[Sequence[str]]
) -> List[str]:
    fields = list(source.ddl_field_names())
    if column_order is None:
        return fields
    by_column = {source.column_name(field): field for field in fields}
    requested = list(column_order)
    unknown = [column for column in requested if column not in by_column]
    if unknown:
        raise ValueError(f"{source.table_name()}: column_order names unknown column(s) {unknown!r}")
    missing = [column for column in by_column if column not in requested]
    if missing:
        raise ValueError(f"{source.table_name()}: column_order is missing column(s) {missing!r}")
    if len(requested) != len(by_column):
        raise ValueError(f"{source.table_name()}: column_order repeats a column")
    return [by_column[column] for column in requested]


def _column_constraints(
    source: ModelDDLDeclaration,
    field: str,
    data_type: DataType,
    dialect: Any,
) -> List[ColumnConstraint]:
    # The auto-increment mechanism is carried by the backend suggestion as a
    # column *attribute*, never by a flag on the primary-key constraint. The
    # primary key here is the plain constraint the model declared.
    return list(source.column_constraints(field))


def _has_identity(source: ModelDDLDeclaration, field: str, data_type: DataType) -> bool:
    """Whether this column's value is generated by the database on INSERT.

    Two routes, both deliberate:

    * ``IdentityAttribute`` is an explicit declaration, kept for models that
      spell the mechanism out.
    * Otherwise the *only* inference is: a single-column primary key whose
      Python type is ``Optional[int]`` and which carries no value-generation
      annotation. That type is the declaration -- no ``pk_auto_generated``
      switch. A required ``int`` key is the application's to supply; so is an
      ``Optional[str]`` key or a composite key. Pure mapping/storage annotations
      (``UseColumn``, ``UseSqlType``, ...) do not cancel the inference; only a
      value-generation annotation would, and none exists in stage A.
    """
    if _has_declared_identity(source, field):
        return True
    if source.is_composite_pk():
        return False
    pk_columns = tuple(source.primary_key_columns())
    if len(pk_columns) != 1 or pk_columns[0] != source.column_name(field):
        return False
    if not source.field_is_optional(field):
        return False
    if source.field_python_type(field) is not int:
        return False
    if _has_value_generation_annotation(source, field):
        return False
    return True


def _has_value_generation_annotation(source: ModelDDLDeclaration, field: str) -> bool:
    """Whether *field* carries an annotation that supplies its value.

    A ``UseFieldGenerator`` declaration is the value-source annotation: the
    generator fills the field in Python before the write, so an ``Optional[int]``
    primary key carrying one is *not* a database identity key. Pure mapping
    annotations (``UseColumn``, ``UseSqlType``, ...) are not value generators.
    """
    return any(
        isinstance(annotation, UseFieldGenerator) for annotation in source.column_annotations(field)
    )


def _has_declared_identity(source: ModelDDLDeclaration, field: str) -> bool:
    return any(
        isinstance(attribute, IdentityAttribute) for attribute in source.column_attributes(field)
    )


def _generated_key_options(source: ModelDDLDeclaration, field: str) -> "GeneratedKeyOptions":
    """The identity options a declared ``IdentityAttribute`` asks for.

    An inferred key declares no attribute, so its request carries the defaults;
    an explicit key carries exactly what the author wrote, and a dialect that
    cannot honour an option reports it rather than dropping it.
    """
    for attribute in source.column_attributes(field):
        if isinstance(attribute, IdentityAttribute):
            return GeneratedKeyOptions(
                generation=attribute.generation,
                start=attribute.start,
                increment=attribute.increment,
                minvalue=attribute.minvalue,
                maxvalue=attribute.maxvalue,
                cycle=attribute.cycle,
            )
    return GeneratedKeyOptions()


def _column_label(column: Any) -> str:
    """A readable column name for a shape built from an index declaration."""
    if isinstance(column, str):
        return column
    for attribute in ("column_name", "name"):
        value = getattr(column, attribute, None)
        if isinstance(value, str) and value:
            return value
    return str(column)


def _primary_key_shape(source: ModelDDLDeclaration, fields: Sequence[str]) -> Any:
    """The primary-key facts a table suggestion may condition on."""
    from ..backend.suggestion.definitions import PrimaryKeyShape

    columns = tuple(source.primary_key_columns())
    if not columns:
        return None
    members = [field for field in fields if source.column_name(field) in columns]
    integer = bool(members) and all(source.field_python_type(field) is int for field in members)
    database_generated = False
    for field in members:
        if _has_declared_identity(source, field):
            database_generated = True
            break
        if (
            len(members) == 1
            and not source.is_composite_pk()
            and source.field_is_optional(field)
            and source.field_python_type(field) is int
            and not _has_value_generation_annotation(source, field)
        ):
            database_generated = True
            break
    return PrimaryKeyShape(
        columns=columns,
        integer=integer,
        database_generated=database_generated,
    )


def _constraint_shapes(source: ModelDDLDeclaration) -> Tuple[Any, ...]:
    """One shape per table-level constraint, with foreign keys named by kind."""
    from ..backend.suggestion.definitions import ConstraintKind, ConstraintShape

    kinds = (
        (TablePrimaryKeyConstraint, ConstraintKind.PRIMARY_KEY),
        (TableUniqueConstraint, ConstraintKind.UNIQUE),
        (TableCheckConstraint, ConstraintKind.CHECK),
        (TableForeignKeyConstraint, ConstraintKind.FOREIGN_KEY),
    )
    shapes = []
    for constraint in source.table_constraints():
        branch = constraint.branch
        kind = next(
            (value for branch_class, value in kinds if isinstance(branch, branch_class)),
            None,
        )
        if kind is None:
            continue
        references = None
        if kind is ConstraintKind.FOREIGN_KEY:
            target, target_columns = branch.references
            references = getattr(target, "name", str(target))
            if target_columns:
                references = f"{references}({', '.join(target_columns)})"
        shapes.append(
            ConstraintShape(
                kind=kind,
                name=constraint.name,
                columns=tuple(branch.columns or ()),
                references=references,
                declaration=constraint,
            )
        )
    return tuple(shapes)


def _generated_key_request(source: ModelDDLDeclaration, dialect: Any, fields: Sequence[str]) -> Any:
    """The generated-key preference for the table's identity column, if any."""
    from ..backend.suggestion.protocols import GeneratedKeySuggestionSupport

    if not isinstance(dialect, GeneratedKeySuggestionSupport):
        return None
    for field in fields:
        data_type = _resolve_type(source, field, dialect)
        if data_type is None or not _has_identity(source, field, data_type):
            continue
        return GeneratedKeyRequest(
            default_type=data_type,
            options=_generated_key_options(source, field),
            declared=_has_declared_identity(source, field),
            namespace=source.schema_name(),
            owner=f"{source.table_name()}.{source.column_name(field)}",
        )
    return None


def _build_foreign_key_statements(source: ModelDDLDeclaration, dialect: Any) -> Tuple[Any, ...]:
    """``ALTER TABLE ... ADD CONSTRAINT`` for each table-level foreign key."""
    return add_constraint_statements(
        dialect,
        Table(dialect, source.table_name()),
        tuple(
            constraint
            for constraint in source.table_constraints()
            if isinstance(constraint.branch, TableForeignKeyConstraint)
        ),
    )


# -- indexes ---------------------------------------------------------------


def _indexes(source: ModelDDLDeclaration) -> List[IndexDefinition]:
    getter = getattr(source, "ddl_indexes", None)
    if callable(getter):
        return list(getter())
    indexes: List[IndexDefinition] = []
    for field in source.ddl_field_names():
        indexes.extend(source.column_indexes(field))
    indexes.extend(source.table_indexes())
    return indexes


def _inline_index(
    source: ModelDDLDeclaration, index: IndexDefinition, dialect: Any
) -> IndexDefinition:
    return IndexDefinition(
        dialect,
        name=index.name,
        columns=[
            column if isinstance(column, str) else _bind(column, dialect)
            for column in index.columns
        ],
        unique=index.unique,
        type=index.type,
        partial_condition=_where(index, dialect),
        include_columns=index.include_columns,
        if_not_exists=index.if_not_exists,
        tablespace=index.tablespace,
        if_exists=index.if_exists,
        concurrent=index.concurrent,
    )


def _index_shapes(source: ModelDDLDeclaration) -> Tuple[Any, ...]:
    """One shape per declared index, carrying the declaration itself.

    The summary fields stay readable without touching an expression tree;
    ``declaration`` lets a suggestion materialise the exact CREATE INDEX
    instead of an approximation from the summary.
    """
    from ..backend.suggestion.definitions import IndexShape

    return tuple(
        IndexShape(
            name=index.name or "",
            columns=tuple(_column_label(column) for column in index.columns or ()),
            unique=bool(index.unique),
            declaration=index,
        )
        for index in _indexes(source)
    )


def _where(index: IndexDefinition, dialect: Any) -> Any:
    where = index.partial_condition
    if callable(where) and not isinstance(where, BaseExpression):
        where = where(dialect)
    if isinstance(where, BaseExpression):
        _bind(where, dialect)
    return where


# -- types / options -------------------------------------------------------


def _declared_types(source: ModelDDLDeclaration, field: str) -> tuple:
    declared = source.column_data_type(field)
    if declared is None:
        return ()
    if isinstance(declared, UseSqlType):
        return tuple(declared.data_types)
    if isinstance(declared, DataType):
        return (declared,)
    return tuple(declared)


def _resolve_type(source: ModelDDLDeclaration, field: str, dialect: Any) -> Optional[DataType]:
    """Pick the first declared candidate this dialect can actually render.

    Each candidate is bound on a **copy**: a ``DataType`` is a value object whose
    dialect is a mutable rendering attribute, and the declaration belongs to the
    model, not to this derivation.  Binding the declared instance would leave the
    model's own type pointing at whichever backend derived it last, which goes
    wrong the moment one model is derived for two backends -- sequentially it is
    merely surprising, concurrently it is a race.

    A field that declares nothing falls back to the dialect's **suggested**
    storage declaration, per Python type.  The suggestion is a default, never a
    replacement: an explicit ``UseSqlType`` is always tried first and a declared
    candidate that no dialect can render is still reported as such.

    Only an *answer* moves on to the next candidate: the dialect has no
    rendering for the concept, or it renders the concept but refuses this
    particular declaration (a precision its server cannot honour, say).  Any
    other exception is a defect in the formatter and is deliberately allowed to
    surface -- swallowing it here would report a bug as "no declared type is
    supported", which reads like a capability and sends the reader after the
    wrong thing.

    The refusals are kept. A backend that cannot render a concept already puts
    its substitute and any loss caveat into the error it raises; discarding
    that text here would turn advice into a bare "unsupported". The caller is
    told why each candidate failed, and can then declare a type the backend
    really renders instead of guessing.
    """
    candidates = _declared_types(source, field)
    if not candidates:
        return _suggested_storage_type(source, field, dialect)

    refusals: List[str] = []
    for candidate in candidates:
        bound = copy.copy(candidate)
        _bind(bound, dialect)
        try:
            bound.to_sql()
        except (UnsupportedDataTypeError, UnsupportedFeatureError) as error:
            refusals.append(f"{candidate!r}: {error}")
            continue
        return bound
    detail = "\n".join(f"  - {refusal}" for refusal in refusals)
    raise ValueError(
        f"{source.table_name()}.{field}: no declared type is supported by "
        f"{type(dialect).__name__}. Each candidate was refused:\n{detail}\n"
        f"Declare a type this backend renders (UseSqlType(...))."
    )


def _suggested_storage_type(source: ModelDDLDeclaration, field: str, dialect: Any) -> DataType:
    """The dialect's suggested declaration for a field that declares none.

    Lookup order matches the column-class tables: the suggested table first,
    resolved through the framework-modelled key list (so a ``Point`` reaches
    the ``Geometry`` entry through the subclass walk), then the backend's own
    vocabulary by exact key.  An answer of ``None`` -- or no answer at all --
    is an error naming the model, the column and the Python type, never a
    silent fallback to text.
    """
    python_type = source.field_python_type(field)
    table = dialect.suggest_data_types().table
    entry = table_entry_for(python_type, table)
    suggested = table.get(entry) if entry is not None else None
    if suggested is None:
        extras = dialect.suggest_specific_data_types().table
        suggested = extras.get(strip_annotation(python_type))
    if suggested is None:
        raise ValueError(
            f"{source.table_name()}.{field} declares no SQL type, and "
            f"{type(dialect).__name__} suggests none for "
            f"{describe_annotation(python_type)}. Declare the field with "
            f"UseSqlType(...), or add this Python type to the dialect's "
            f"suggest_data_types()."
        )
    bound = copy.copy(suggested)
    _bind(bound, dialect)
    try:
        bound.to_sql()
    except (UnsupportedDataTypeError, UnsupportedFeatureError) as error:
        raise ValueError(
            f"{source.table_name()}.{field}: {type(dialect).__name__} suggests "
            f"{suggested!r} for {describe_annotation(python_type)}, but cannot "
            f"render it ({error}). Declare the field with UseSqlType(...)."
        ) from error
    return bound


def _table_options(source: ModelDDLDeclaration) -> Optional[CreateTableOptions]:
    options = source.table_options()
    if isinstance(options, (list, tuple)):
        options = options[0] if options else None
    return options if isinstance(options, CreateTableOptions) else None


def _table_partition(source: ModelDDLDeclaration) -> Any:
    partition = source.table_partition()
    if isinstance(partition, (list, tuple)):
        partition = partition[0] if partition else None
    return partition


def _bind(node: Any, dialect: Any) -> Any:
    if isinstance(node, BaseExpression):
        node.dialect = dialect
    return node


# ---------------------------------------------------------------------------
# Suggestion consumers. A suggestion is a complete decision returned as a
# frozen value; these helpers only gate on protocol support and turn the
# value's expression payload into the list the caller applies. No rendering
# layer lives in backend.suggestion.
# ---------------------------------------------------------------------------

#: operation -> (protocol name, method name). Each operation has its own
#: protocol and its own method; a backend implements only the ones it supports.
_OPERATION_PROTOCOLS = {
    "build": ("PartitionBuildSuggestionSupport", "suggest_partition_build"),
    "add": ("PartitionAddSuggestionSupport", "suggest_partition_add"),
    "drop": ("PartitionDropSuggestionSupport", "suggest_partition_drop"),
    "truncate": ("PartitionTruncateSuggestionSupport", "suggest_partition_truncate"),
    "detach": ("PartitionDetachSuggestionSupport", "suggest_partition_detach"),
    "attach": ("PartitionAttachSuggestionSupport", "suggest_partition_attach"),
    "exchange": ("PartitionExchangeSuggestionSupport", "suggest_partition_exchange"),
    "split": ("PartitionSplitSuggestionSupport", "suggest_partition_split"),
    "merge": ("PartitionMergeSuggestionSupport", "suggest_partition_merge"),
    "coalesce": ("PartitionCoalesceSuggestionSupport", "suggest_partition_coalesce"),
    "remove_partitioning": (
        "PartitionRemovePartitioningSuggestionSupport",
        "suggest_partition_remove_partitioning",
    ),
    "move": ("PartitionMoveSuggestionSupport", "suggest_partition_move"),
    "analyze": ("PartitionAnalyzeSuggestionSupport", "suggest_partition_analyze"),
    "check": ("PartitionCheckSuggestionSupport", "suggest_partition_check"),
    "optimize": ("PartitionOptimizeSuggestionSupport", "suggest_partition_optimize"),
    "rebuild": ("PartitionRebuildSuggestionSupport", "suggest_partition_rebuild"),
    "repair": ("PartitionRepairSuggestionSupport", "suggest_partition_repair"),
    "retention": ("PartitionRetentionSuggestionSupport", "suggest_partition_retention"),
    "table_drop": ("PartitionTableDropSuggestionSupport", "suggest_partition_table_drop"),
    "sub_add": ("PartitionSubAddSuggestionSupport", "suggest_partition_sub_add"),
    "sub_drop": ("PartitionSubDropSuggestionSupport", "suggest_partition_sub_drop"),
    "sub_split": ("PartitionSubSplitSuggestionSupport", "suggest_partition_sub_split"),
    "sub_merge": ("PartitionSubMergeSuggestionSupport", "suggest_partition_sub_merge"),
    "sub_move": ("PartitionSubMoveSuggestionSupport", "suggest_partition_sub_move"),
    "sub_exchange": (
        "PartitionSubExchangeSuggestionSupport",
        "suggest_partition_sub_exchange",
    ),
    "sub_coalesce": (
        "PartitionSubCoalesceSuggestionSupport",
        "suggest_partition_sub_coalesce",
    ),
}


def _partition_suggestion_outcome(
    dialect: Any, request: "PartitionRequest"
) -> "PartitionSuggestionResolution":
    """Consume one partition operation's suggestion, keeping structure distinct.

    Each operation has its own protocol and its own method. A dialect that does
    not implement the operation's protocol gets ``implemented=False`` -- that is
    a structural skip, not an ``absent`` value: the decision point does not
    exist for this backend. When the protocol is present, the backend's answer
    is carried through unchanged; its ``status``/``state`` vocabulary already
    distinguishes a valued chain, an absorbed answer, no action and a refusal
    with alternatives.
    """
    from ..backend.suggestion import protocols as suggestion_protocols
    from ..backend.suggestion.definitions import PartitionSuggestionResolution

    operation = request.operation.value
    protocol_name, method_name = _OPERATION_PROTOCOLS[operation]
    protocol = getattr(suggestion_protocols, protocol_name)
    if not isinstance(dialect, protocol):
        return PartitionSuggestionResolution(implemented=False)
    answer = getattr(dialect, method_name)(request)
    return PartitionSuggestionResolution(implemented=True, answer=answer)


def _partition_suggestion_operations(
    dialect: Any, request: "PartitionRequest"
) -> Optional[List[Any]]:
    """The ordered expression chain a backend suggests for a partition request.

    Returns ``None`` when the dialect has no matching suggestion protocol, or
    when the answer is not ``valued`` (absorbed, no action, refused). For
    callers that must tell those apart, use
    :func:`_partition_suggestion_outcome` instead.
    """
    resolution = _partition_suggestion_outcome(dialect, request)
    if not resolution.implemented or resolution.answer is None:
        return None
    if not resolution.answer.is_actionable:
        return None
    return list(resolution.answer.operations)


def _integer_auto_increment_parts(dialect: Any, data_type: "DataType") -> tuple:
    """Return ``(storage type, auto-increment attributes)`` for a bare int field."""
    if isinstance(dialect, GeneratedKeySuggestionSupport):
        answer = dialect.suggest_generated_key(GeneratedKeyRequest(default_type=data_type))
        if answer.action is GeneratedKeyAction.UNSUPPORTED:
            raise UnsupportedFeatureError(
                dialect.name,
                "generated key column",
                answer.reason or "the dialect reports no generated-key mechanism for this column",
            )
        if answer.actionable:
            attributes = [answer.clause] if answer.clause is not None else []
            return answer.storage_type or data_type, attributes
        return data_type, []
    return data_type, []
