# src/rhosocial/activerecord/base/bulk_operations.py
"""Bulk operations mixin for ActiveRecord models."""

from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from ..backend.errors import (
    BulkStateError,
    BulkValidationError,
    DatabaseError,
    UnaddressableRecordError,
)
from ..backend.dialect.exceptions import UnsupportedFeatureError
from ..backend.suggestion.definitions import (
    BatchKeyLayout,
    BatchLimitsRequest,
    BatchOperationKind,
    DMLOperation,
    DMLReturningSuggestion,
    FollowUpLock,
    FollowUpTiming,
    ReturningColumns,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
)
from ..backend.suggestion.protocols import BatchLimitsSuggestionSupport
from ..backend.expression import Column, Parameter
from ..backend.expression.predicates import InPredicate
from ..backend.options import BulkInsertOptions, BulkUpdateOptions, DeleteOptions, UpdateOptions
from ..interface import ModelEvent
from .dml_follow_up import follow_up_isolation_level

if TYPE_CHECKING:
    from .base import BaseActiveRecord, AsyncBaseActiveRecord
    from .conflict import ConflictPolicy


def caller_key_supplied(columns: List[str], rows: List[List[object]], pk_columns: tuple) -> bool:
    """Whether every row already carries a complete, non-null primary key."""
    if not pk_columns:
        return False
    try:
        indexes = tuple(columns.index(column) for column in pk_columns)
    except ValueError:
        return False
    return all(all(row[index] is not None for index in indexes) for row in rows)


class _BatchSizingMixin:
    """The batch-size policy shared by the sync and async bulk operations.

    The caller's size always wins. Otherwise the backend's suggestion sets the
    cap: its row limit, its parameter budget divided by the parameters one row
    contributes, and its preferred default, whichever is smallest. A backend
    that has not implemented the suggestion keeps the old single-statement
    behaviour.
    """

    @classmethod
    def _effective_batch_size(
        cls,
        batch_size: Optional[int],
        parameters_per_row: int,
        operation: BatchOperationKind = BatchOperationKind.INSERT,
    ) -> Optional[int]:
        """The row count to send per statement, or ``None`` for one statement."""
        if batch_size and batch_size > 0:
            return batch_size
        dialect = cls.backend().dialect
        if not isinstance(dialect, BatchLimitsSuggestionSupport):
            return None
        request = BatchLimitsRequest(operation=operation, parameters_per_row=parameters_per_row)
        rows = dialect.suggest_batch_limits(request).rows_per_batch(parameters_per_row)
        if rows is None:
            return None
        if rows < 1:
            raise UnsupportedFeatureError(
                cls.__name__,
                "bulk batch",
                "one row needs {} parameters, above the backend's statement limit".format(
                    parameters_per_row
                ),
            )
        return rows


def _first_generated_key(
    plan: DMLReturningSuggestion,
    reported: Optional[int],
    count: int,
    records: List[object],
    pk_field: str,
) -> Optional[int]:
    """The first key a reported batch value implies, or ``None``.

    A driver reports one value for a batch. Two layouts are meaningful:
    ``FROM_FIRST`` (the value is the first key and keys are consecutive) and
    ``FROM_LAST`` (SQLite's ``last_insert_rowid`` reports the last key). Any
    caller-supplied key breaks the consecutive assumption, and ``NONE`` means
    the caller must not invent keys at all.
    """
    if reported is None or plan.batch_keys is BatchKeyLayout.NONE:
        return None
    if any(getattr(record, pk_field, None) is not None for record in records):
        return None
    step = plan.batch_key_step
    if plan.batch_keys is BatchKeyLayout.FROM_FIRST:
        return reported
    return reported - (count - 1) * step


class BulkOperationsMixin(_BatchSizingMixin):
    """Mixin providing synchronous bulk operations for ActiveRecord models."""

    @classmethod
    def bulk_create(
        cls,
        records: List["BaseActiveRecord"],
        *,
        batch_size: Optional[int] = None,
        on_conflict: Optional["ConflictPolicy"] = None,
    ) -> List["BaseActiveRecord"]:
        """
        Bulk insert multiple new records in a single operation.

        All records must be new (is_new_record == True). Validation and events
        are triggered per-record, but the actual INSERT is batched.

        Args:
            records: List of new model instances to insert.
            batch_size: If set, split into batches of this size.
            on_conflict: The same conflict policy applied to every row of the
                batch. A dialect that refuses it raises before any statement
                runs. With a policy in place the framework does not derive keys
                from a single reported identity: a conflicted row's key is not
                the one the batch proposed. With a policy in place a conflicting
                row carries no key from the batch, so read it back by the
                conflict key before relying on its identity.

        Returns:
            The same records list with primary keys populated where the backend
            actually reported them.

        Raises:
            BulkStateError: If any record is not a new record.
            BulkValidationError: If any record fails validation.
            DatabaseError: On database errors.
            ReadOnlyError: If the model is read-only.
            ValueError: If the policy names a field the model does not have.
            UnsupportedFeatureError: If the dialect refuses the conflict policy.
        """
        cls.refuse_read_only("bulk_create")
        if not records:
            return records

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if not record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is not a new record. bulk_create requires all records to be new."
                )

        validation_errors = []
        for i, record in enumerate(records):
            try:
                record.validate_fields()
            except Exception as e:
                validation_errors.append((i, str(e)))
        if validation_errors:
            raise BulkValidationError(validation_errors)

        all_data = []
        for record in records:
            data = record._prepare_save_data()
            record._trigger_event(ModelEvent.BEFORE_INSERT, data=data)
            all_data.append(data)

        if not all_data:
            return records

        columns = list(cls._map_fields_to_columns(cls._adapt_fields_for_write(all_data[0])).keys())
        rows = []
        for data in all_data:
            mapped = cls._map_fields_to_columns(cls._adapt_fields_for_write(data))
            rows.append([mapped.get(col) for col in columns])

        is_composite = cls.is_composite_pk()
        addressable = cls.addressable()
        pk_columns = tuple(cls.primary_key_columns())
        caller_key = caller_key_supplied(columns, rows, pk_columns)
        plan = backend.dialect.suggest_dml_returning(
            cls._build_dml_returning_request(
                operation=DMLOperation.INSERT,
                bulk=True,
                caller_key=caller_key,
            )
        )
        if not plan.writable:
            raise UnsupportedFeatureError(
                cls.__name__,
                f"{cls.table_name()} is a view and is not writable",
            )
        on_conflict_clause = None
        if on_conflict is not None:
            on_conflict_clause = cls._build_on_conflict_clause(
                on_conflict, backend, bulk=True
            )
        returns_rows = (
            plan.result is ReturningResult.ROW
            and plan.mechanism.is_immediate
            and plan.scope is ReturningScope.PER_ROW
            and addressable
        )
        # A keyless model has no column to read back, so ask the backend for
        # no returning columns and skip the identity bookkeeping below.
        returning_columns = list(pk_columns) if returns_rows else None
        uses_last_insert_id = (
            on_conflict is None
            and plan.mechanism is ReturningMechanism.IMMEDIATE
            and plan.result is ReturningResult.SCALAR
            and plan.columns is ReturningColumns.KEY_ONLY
            and plan.scope is ReturningScope.BATCH_SCALAR
        )

        def _do_batch(batch_rows, batch_records):
            opts = BulkInsertOptions(
                table=cls.table_name(),
                schema_name=cls.effective_schema_name(),
                columns=columns,
                rows=batch_rows,
                returning_columns=returning_columns,
                auto_commit=False,
                primary_key=cls.primary_key() if not is_composite else None,
                on_conflict=on_conflict_clause,
            )
            result = backend.bulk_insert(opts)
            cls._adapt_result_rows(result)

            if returns_rows and result.data:
                if not is_composite:
                    pk_field = cls._get_field_name(cls.primary_key())
                    for j, row_data in enumerate(result.data):
                        if isinstance(row_data, dict) and pk_field in row_data:
                            setattr(batch_records[j], pk_field, row_data[pk_field])
                else:
                    pk_cols = cls.primary_key_columns()
                    for j, row_data in enumerate(result.data):
                        if isinstance(row_data, dict):
                            for col in pk_cols:
                                field = cls._get_field_name(col)
                                if field in row_data:
                                    setattr(batch_records[j], field, row_data[field])
            elif uses_last_insert_id and not is_composite and addressable:
                pk_field = cls._get_field_name(cls.primary_key())
                first_key = _first_generated_key(
                    plan,
                    result.last_insert_id,
                    len(batch_records),
                    batch_records,
                    pk_field,
                )
                if first_key is not None:
                    step = plan.batch_key_step
                    for j, rec in enumerate(batch_records):
                        setattr(rec, pk_field, first_key + j * step)

            if plan.follow_up is not None and plan.follow_up.timing is FollowUpTiming.AFTER_WRITE:
                pk_fields = tuple(cls._get_field_name(col) for col in pk_columns)
                for rec in batch_records:
                    if addressable and any(
                        getattr(rec, field, None) is None for field in pk_fields
                    ):
                        rec._read_follow_up(plan.follow_up)

        effective_batch = cls._effective_batch_size(
            batch_size, len(columns), BatchOperationKind.INSERT
        )
        with backend.transaction(
            isolation_level=follow_up_isolation_level(backend.dialect, plan.follow_up)
        ):
            if effective_batch:
                for start in range(0, len(rows), effective_batch):
                    end = start + effective_batch
                    _do_batch(rows[start:end], records[start:end])
            else:
                _do_batch(rows, records)

        for record in records:
            if on_conflict is not None and cls.addressable():
                pk_fields = tuple(
                    cls._get_field_name(col) for col in cls.primary_key_columns()
                )
                if any(getattr(record, field, None) is None for field in pk_fields):
                    # No key came back for this row: it may not have been inserted,
                    # so the instance stays a proposal.
                    continue
            record._is_from_db = True
            record.reset_tracking()
            record._trigger_event(ModelEvent.AFTER_INSERT)

        return records

    @classmethod
    def bulk_update(
        cls,
        records: List["BaseActiveRecord"],
        fields: List[str],
        *,
        batch_size: Optional[int] = None,
    ) -> int:
        """
        Bulk update multiple existing records in a single operation.

        Uses CASE WHEN pattern to update all records in one SQL statement.

        Args:
            records: List of existing model instances to update.
            fields: List of field names to update.
            batch_size: If set, split into batches of this size.

        Returns:
            Number of affected rows.

        Raises:
            BulkStateError: If any record is a new record.
            BulkValidationError: If any record fails validation.
            ValueError: If fields list is empty or contains invalid field names.
            ReadOnlyError: If the model is read-only.
        """
        cls.refuse_read_only("bulk_update")
        if not records:
            return 0
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "bulk_update")

        if not fields:
            raise ValueError("fields parameter must not be empty")

        model_field_names = set(cls.model_fields.keys())
        invalid_fields = [f for f in fields if f not in model_field_names]
        if invalid_fields:
            raise ValueError(f"Invalid field names: {invalid_fields}")

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is a new record. bulk_update requires all records to be persisted."
                )

        validation_errors = []
        for i, record in enumerate(records):
            try:
                record.validate_fields()
            except Exception as e:
                validation_errors.append((i, str(e)))
        if validation_errors:
            raise BulkValidationError(validation_errors)

        for record in records:
            record._trigger_event(ModelEvent.BEFORE_UPDATE)

        for record in records:
            record._prepare_save_data()

        if not cls.is_composite_pk():
            pk_column = cls.primary_key()
            pk_field = cls._get_field_name(pk_column)
            pk_values = [getattr(r, pk_field) for r in records]

            field_values = {}
            for field_name in fields:
                col_name = cls.get_column_name(field_name)
                field_values[col_name] = [getattr(r, field_name) for r in records]

            total_affected = 0

            def _do_batch(batch_pk_values, batch_field_values):
                opts = BulkUpdateOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    pk_column=pk_column,
                    pk_values=batch_pk_values,
                    field_values=batch_field_values,
                    auto_commit=False,
                )
                result = backend.bulk_update(opts)
                return result.affected_rows

            effective_batch = cls._effective_batch_size(
                batch_size, 2 * len(field_values) + 1, BatchOperationKind.UPDATE
            )
            with backend.transaction():
                if effective_batch:
                    for start in range(0, len(pk_values), effective_batch):
                        end = start + effective_batch
                        batch_pks = pk_values[start:end]
                        batch_fv = {col: vals[start:end] for col, vals in field_values.items()}
                        total_affected += _do_batch(batch_pks, batch_fv)
                else:
                    total_affected = _do_batch(pk_values, field_values)
        else:
            total_affected = 0
            with backend.transaction():
                for record in records:
                    record._trigger_event(ModelEvent.BEFORE_UPDATE)
                    affected = record.save()
                    total_affected += affected

        for record in records:
            record.reset_tracking()
            record._trigger_event(ModelEvent.AFTER_UPDATE)

        return total_affected

    @classmethod
    def bulk_delete(
        cls,
        records: List["BaseActiveRecord"],
        *,
        keep_snapshot: bool = False,
        batch_size: Optional[int] = None,
    ) -> int:
        """
        Bulk delete multiple existing records in a single operation.

        Args:
            records: List of existing model instances to delete.
            keep_snapshot: When true, read every record's full row before the write
                and keep a frozen ``deleted_snapshot`` on each record that is
                confirmed deleted. A partial batch leaves unconfirmed records
                without a snapshot.
            batch_size: If set, split into DELETE statements of this size. When
                omitted, the backend's suggestion caps the batch so the
                statement cannot exceed its parameter limit.

        Returns:
            Number of affected rows.

        Raises:
            BulkStateError: If any record is a new record.
            ReadOnlyError: If the model is read-only.
            UnsupportedFeatureError: If ``keep_snapshot`` is requested but the
                full rows cannot be read back.
        """
        cls.refuse_read_only("bulk_delete")
        if not records:
            return 0
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "bulk_delete")

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is a new record. bulk_delete requires all records to be persisted."
                )

        for record in records:
            record._clear_deleted_snapshot()
            record._trigger_event(ModelEvent.BEFORE_DELETE)

        is_soft_delete = hasattr(records[0], "prepare_delete")
        pk_fields = cls.primary_key_fields()
        dialect = backend.dialect

        # A snapshot wants every column. Ask the dialect whether the DELETE can
        # return those rows atomically instead of pre-reading and racing.
        snapshot_columns = None
        snapshot_lock = FollowUpLock.NONE
        bulk_isolation = None
        returning_snapshot = False
        if keep_snapshot and not is_soft_delete:
            plan = backend.dialect.suggest_dml_returning(
                cls._build_dml_returning_request(
                    operation=DMLOperation.DELETE,
                    bulk=True,
                    caller_key=True,
                )
            )
            if not plan.writable:
                raise UnsupportedFeatureError(
                    cls.__name__,
                    f"{cls.table_name()} is a view and is not writable",
                )
            returning_snapshot = (
                plan.result is ReturningResult.ROW
                and plan.mechanism.is_immediate
                and plan.columns is ReturningColumns.ANY
                and plan.scope is ReturningScope.PER_ROW
            )
            if returning_snapshot:
                snapshot_columns = [
                    cls.get_column_name(field) for field in cls._snapshot_field_names()
                ]
            else:
                if (
                    plan.follow_up is None
                    or plan.follow_up.timing is not FollowUpTiming.BEFORE_WRITE
                ):
                    raise UnsupportedFeatureError(
                        cls.__name__,
                        "full-row delete snapshot",
                        "the dialect reports no way to hand the deleted rows back",
                    )
                snapshot_lock = plan.follow_up.lock
                bulk_isolation = follow_up_isolation_level(dialect, plan.follow_up)

        effective_batch = cls._effective_batch_size(
            batch_size, len(pk_fields), BatchOperationKind.DELETE
        )

        def _where_for(chunk):
            if not cls.is_composite_pk():
                pk_column = cls.primary_key()
                pk_field = cls._get_field_name(pk_column)
                pk_values = [getattr(r, pk_field) for r in chunk]
                pk_col_expr = Column(dialect, pk_column)
                return InPredicate(dialect, pk_col_expr, Parameter(dialect, pk_values))
            predicates = [cls._build_pk_where_predicate(r._get_pk_value()) for r in chunk]
            combined = predicates[0]
            for predicate in predicates[1:]:
                combined = combined | predicate
            return combined

        def _delete_chunk(chunk):
            where_predicate = _where_for(chunk)
            snapshot_rows = None
            if keep_snapshot and not returning_snapshot:
                query = cls.query().where(where_predicate)
                if snapshot_lock is FollowUpLock.ROW:
                    query = query.for_update()
                rows = query.all()
                snapshot_rows = {
                    cls._snapshot_identity_key(cls._snapshot_identity_of(row)): row for row in rows
                }

            if is_soft_delete:
                data = chunk[0].prepare_delete()
                update_opts = UpdateOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    data=data,
                    where=where_predicate,
                )
                result = backend.update(update_opts)
            else:
                delete_opts = DeleteOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    where=where_predicate,
                    returning_columns=snapshot_columns,
                )
                result = backend.delete(delete_opts)

            if returning_snapshot:
                cls._adapt_result_rows(result)
                wanted = [record._snapshot_identity() for record in chunk]
                snapshot_rows = {}
                for row in result.data or []:
                    if not isinstance(row, dict):
                        continue
                    identity = cls._snapshot_identity_of(row)
                    if any(identity == candidate for candidate in wanted) and all(
                        value is not None for value in identity
                    ):
                        snapshot_rows[cls._snapshot_identity_key(identity)] = row
                # One returned row per deleted row; a phantom all-NULL row
                # carries no requested identity and is not counted.
                affected_rows = len(snapshot_rows)
            else:
                affected_rows = result.affected_rows
            return affected_rows, snapshot_rows

        if effective_batch is None:
            chunks = [records]
        else:
            chunks = [
                records[start : start + effective_batch]
                for start in range(0, len(records), effective_batch)
            ]

        total_affected = 0
        snapshot_rows = {}
        try:
            with backend.transaction(isolation_level=bulk_isolation):
                for chunk in chunks:
                    affected_rows, chunk_rows = _delete_chunk(chunk)
                    total_affected += affected_rows
                    if chunk_rows:
                        snapshot_rows.update(chunk_rows)
        except Exception:
            # A rolled-back chunk leaves no confirmed deletion, so no record
            # may keep a snapshot from an earlier chunk.
            for record in records:
                record._clear_deleted_snapshot()
            raise

        if keep_snapshot and total_affected == len(records):
            deleted_at = datetime.now(timezone.utc)
            for record in records:
                row = snapshot_rows.get(cls._snapshot_identity_key(record._snapshot_identity()))
                if row is None:
                    raise UnsupportedFeatureError(
                        cls.__name__,
                        "full-row delete snapshot",
                        (
                            "the returned row is missing for a confirmed deletion"
                            if returning_snapshot
                            else "the pre-read row is missing for a confirmed deletion"
                        ),
                    )
                record._deleted_snapshot = record._build_deleted_snapshot(
                    row,
                    deleted_at=deleted_at,
                )

        if total_affected > 0:
            for record in records:
                if not is_soft_delete:
                    for field in pk_fields:
                        setattr(record, field, None)
                record.reset_tracking()
                record._trigger_event(ModelEvent.AFTER_DELETE)

        return total_affected


class AsyncBulkOperationsMixin(_BatchSizingMixin):
    """Mixin providing asynchronous bulk operations for ActiveRecord models."""

    @classmethod
    async def bulk_create(
        cls,
        records: List["AsyncBaseActiveRecord"],
        *,
        batch_size: Optional[int] = None,
        on_conflict: Optional["ConflictPolicy"] = None,
    ) -> List["AsyncBaseActiveRecord"]:
        """
        Bulk insert multiple new records asynchronously in a single operation.

        Args:
            records: List of new model instances to insert.
            batch_size: If set, split into batches of this size.
            on_conflict: The same conflict policy applied to every row of the
                batch. The dialect answers before the statement is built.

        Returns:
            The same records list with primary keys populated where the backend
            actually reported them.

        Raises:
            BulkStateError: If any record is not a new record.
            BulkValidationError: If any record fails validation.
            DatabaseError: On database errors.
            ReadOnlyError: If the model is read-only.
            ValueError: If the policy names a field the model does not have.
            UnsupportedFeatureError: If the dialect refuses the conflict policy.
        """
        cls.refuse_read_only("bulk_create")
        if not records:
            return records

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if not record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is not a new record. bulk_create requires all records to be new."
                )

        validation_errors = []
        for i, record in enumerate(records):
            try:
                await record.validate_fields()
            except Exception as e:
                validation_errors.append((i, str(e)))
        if validation_errors:
            raise BulkValidationError(validation_errors)

        all_data = []
        for record in records:
            data = record._prepare_save_data()
            await record._trigger_event(ModelEvent.BEFORE_INSERT, data=data)
            all_data.append(data)

        if not all_data:
            return records

        columns = list(cls._map_fields_to_columns(cls._adapt_fields_for_write(all_data[0])).keys())
        rows = []
        for data in all_data:
            mapped = cls._map_fields_to_columns(cls._adapt_fields_for_write(data))
            rows.append([mapped.get(col) for col in columns])

        is_composite = cls.is_composite_pk()
        addressable = cls.addressable()
        pk_columns = tuple(cls.primary_key_columns())
        caller_key = caller_key_supplied(columns, rows, pk_columns)
        plan = backend.dialect.suggest_dml_returning(
            cls._build_dml_returning_request(
                operation=DMLOperation.INSERT,
                bulk=True,
                caller_key=caller_key,
            )
        )
        if not plan.writable:
            raise UnsupportedFeatureError(
                cls.__name__,
                f"{cls.table_name()} is a view and is not writable",
            )
        on_conflict_clause = None
        if on_conflict is not None:
            on_conflict_clause = cls._build_on_conflict_clause(
                on_conflict, backend, bulk=True
            )
        returns_rows = (
            plan.result is ReturningResult.ROW
            and plan.mechanism.is_immediate
            and plan.scope is ReturningScope.PER_ROW
            and addressable
        )
        # A keyless model has no column to read back, so ask the backend for
        # no returning columns and skip the identity bookkeeping below.
        returning_columns = list(pk_columns) if returns_rows else None
        uses_last_insert_id = (
            on_conflict is None
            and plan.mechanism is ReturningMechanism.IMMEDIATE
            and plan.result is ReturningResult.SCALAR
            and plan.columns is ReturningColumns.KEY_ONLY
            and plan.scope is ReturningScope.BATCH_SCALAR
        )

        async def _do_batch(batch_rows, batch_records):
            opts = BulkInsertOptions(
                table=cls.table_name(),
                schema_name=cls.effective_schema_name(),
                columns=columns,
                rows=batch_rows,
                returning_columns=returning_columns,
                auto_commit=False,
                primary_key=cls.primary_key() if not is_composite else None,
                on_conflict=on_conflict_clause,
            )
            result = await backend.bulk_insert(opts)
            cls._adapt_result_rows(result)

            if returns_rows and result.data:
                if not is_composite:
                    pk_field = cls._get_field_name(cls.primary_key())
                    for j, row_data in enumerate(result.data):
                        if isinstance(row_data, dict) and pk_field in row_data:
                            setattr(batch_records[j], pk_field, row_data[pk_field])
                else:
                    pk_cols = cls.primary_key_columns()
                    for j, row_data in enumerate(result.data):
                        if isinstance(row_data, dict):
                            for col in pk_cols:
                                field = cls._get_field_name(col)
                                if field in row_data:
                                    setattr(batch_records[j], field, row_data[field])
            elif uses_last_insert_id and not is_composite and addressable:
                pk_field = cls._get_field_name(cls.primary_key())
                first_key = _first_generated_key(
                    plan,
                    result.last_insert_id,
                    len(batch_records),
                    batch_records,
                    pk_field,
                )
                if first_key is not None:
                    step = plan.batch_key_step
                    for j, rec in enumerate(batch_records):
                        setattr(rec, pk_field, first_key + j * step)

            if plan.follow_up is not None and plan.follow_up.timing is FollowUpTiming.AFTER_WRITE:
                pk_fields = tuple(cls._get_field_name(col) for col in pk_columns)
                for rec in batch_records:
                    if addressable and any(
                        getattr(rec, field, None) is None for field in pk_fields
                    ):
                        await rec._read_follow_up(plan.follow_up)

        effective_batch = cls._effective_batch_size(
            batch_size, len(columns), BatchOperationKind.INSERT
        )
        async with backend.transaction(
            isolation_level=follow_up_isolation_level(backend.dialect, plan.follow_up)
        ):
            if effective_batch:
                for start in range(0, len(rows), effective_batch):
                    end = start + effective_batch
                    await _do_batch(rows[start:end], records[start:end])
            else:
                await _do_batch(rows, records)

        for record in records:
            if on_conflict is not None and cls.addressable():
                pk_fields = tuple(
                    cls._get_field_name(col) for col in cls.primary_key_columns()
                )
                if any(getattr(record, field, None) is None for field in pk_fields):
                    # No key came back for this row: it may not have been inserted,
                    # so the instance stays a proposal.
                    continue
            record._is_from_db = True
            record.reset_tracking()
            await record._trigger_event(ModelEvent.AFTER_INSERT)

        return records

    @classmethod
    async def bulk_update(
        cls,
        records: List["AsyncBaseActiveRecord"],
        fields: List[str],
        *,
        batch_size: Optional[int] = None,
    ) -> int:
        """
        Bulk update multiple existing records asynchronously in a single operation.

        Args:
            records: List of existing model instances to update.
            fields: List of field names to update.
            batch_size: If set, split into batches of this size.

        Returns:
            Number of affected rows.

        Raises:
            BulkStateError: If any record is a new record.
            BulkValidationError: If any record fails validation.
            ValueError: If fields list is empty or contains invalid field names.
            ReadOnlyError: If the model is read-only.
        """
        cls.refuse_read_only("bulk_update")
        if not records:
            return 0
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "bulk_update")

        if not fields:
            raise ValueError("fields parameter must not be empty")

        model_field_names = set(cls.model_fields.keys())
        invalid_fields = [f for f in fields if f not in model_field_names]
        if invalid_fields:
            raise ValueError(f"Invalid field names: {invalid_fields}")

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is a new record. bulk_update requires all records to be persisted."
                )

        validation_errors = []
        for i, record in enumerate(records):
            try:
                await record.validate_fields()
            except Exception as e:
                validation_errors.append((i, str(e)))
        if validation_errors:
            raise BulkValidationError(validation_errors)

        for record in records:
            await record._trigger_event(ModelEvent.BEFORE_UPDATE)

        for record in records:
            record._prepare_save_data()

        if not cls.is_composite_pk():
            pk_column = cls.primary_key()
            pk_field = cls._get_field_name(pk_column)
            pk_values = [getattr(r, pk_field) for r in records]

            field_values = {}
            for field_name in fields:
                col_name = cls.get_column_name(field_name)
                field_values[col_name] = [getattr(r, field_name) for r in records]

            total_affected = 0

            async def _do_batch(batch_pk_values, batch_field_values):
                opts = BulkUpdateOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    pk_column=pk_column,
                    pk_values=batch_pk_values,
                    field_values=batch_field_values,
                    auto_commit=False,
                )
                result = await backend.bulk_update(opts)
                return result.affected_rows

            effective_batch = cls._effective_batch_size(
                batch_size, 2 * len(field_values) + 1, BatchOperationKind.UPDATE
            )
            async with backend.transaction():
                if effective_batch:
                    for start in range(0, len(pk_values), effective_batch):
                        end = start + effective_batch
                        batch_pks = pk_values[start:end]
                        batch_fv = {col: vals[start:end] for col, vals in field_values.items()}
                        total_affected += await _do_batch(batch_pks, batch_fv)
                else:
                    total_affected = await _do_batch(pk_values, field_values)
        else:
            total_affected = 0
            async with backend.transaction():
                for record in records:
                    affected = await record.save()
                    total_affected += affected

        for record in records:
            record.reset_tracking()
            await record._trigger_event(ModelEvent.AFTER_UPDATE)

        return total_affected

    @classmethod
    async def bulk_delete(
        cls,
        records: List["AsyncBaseActiveRecord"],
        *,
        keep_snapshot: bool = False,
        batch_size: Optional[int] = None,
    ) -> int:
        """
        Bulk delete multiple existing records asynchronously in a single operation.

        Args:
            records: List of existing model instances to delete.
            keep_snapshot: When true, read every record's full row before the write
                and keep a frozen ``deleted_snapshot`` on each record that is
                confirmed deleted. A partial batch leaves unconfirmed records
                without a snapshot.
            batch_size: If set, split into DELETE statements of this size. When
                omitted, the backend's suggestion caps the batch so the
                statement cannot exceed its parameter limit.

        Returns:
            Number of affected rows.

        Raises:
            BulkStateError: If any record is a new record.
            ReadOnlyError: If the model is read-only.
            UnsupportedFeatureError: If ``keep_snapshot`` is requested but the
                full rows cannot be read back.
        """
        cls.refuse_read_only("bulk_delete")
        if not records:
            return 0
        if not cls.addressable():
            raise UnaddressableRecordError(cls.__name__, "bulk_delete")

        backend = cls.backend()
        if not backend:
            raise DatabaseError("No backend configured")

        for i, record in enumerate(records):
            if record.is_new_record:
                raise BulkStateError(
                    f"Record at index {i} is a new record. bulk_delete requires all records to be persisted."
                )

        for record in records:
            record._clear_deleted_snapshot()
            await record._trigger_event(ModelEvent.BEFORE_DELETE)

        is_soft_delete = hasattr(records[0], "prepare_delete")
        pk_fields = cls.primary_key_fields()
        dialect = backend.dialect

        # A snapshot wants every column. Ask the dialect whether the DELETE can
        # return those rows atomically instead of pre-reading and racing.
        snapshot_columns = None
        snapshot_lock = FollowUpLock.NONE
        bulk_isolation = None
        returning_snapshot = False
        if keep_snapshot and not is_soft_delete:
            plan = backend.dialect.suggest_dml_returning(
                cls._build_dml_returning_request(
                    operation=DMLOperation.DELETE,
                    bulk=True,
                    caller_key=True,
                )
            )
            if not plan.writable:
                raise UnsupportedFeatureError(
                    cls.__name__,
                    f"{cls.table_name()} is a view and is not writable",
                )
            returning_snapshot = (
                plan.result is ReturningResult.ROW
                and plan.mechanism.is_immediate
                and plan.columns is ReturningColumns.ANY
                and plan.scope is ReturningScope.PER_ROW
            )
            if returning_snapshot:
                snapshot_columns = [
                    cls.get_column_name(field) for field in cls._snapshot_field_names()
                ]
            else:
                if (
                    plan.follow_up is None
                    or plan.follow_up.timing is not FollowUpTiming.BEFORE_WRITE
                ):
                    raise UnsupportedFeatureError(
                        cls.__name__,
                        "full-row delete snapshot",
                        "the dialect reports no way to hand the deleted rows back",
                    )
                snapshot_lock = plan.follow_up.lock
                bulk_isolation = follow_up_isolation_level(dialect, plan.follow_up)

        effective_batch = cls._effective_batch_size(
            batch_size, len(pk_fields), BatchOperationKind.DELETE
        )

        def _where_for(chunk):
            if not cls.is_composite_pk():
                pk_column = cls.primary_key()
                pk_field = cls._get_field_name(pk_column)
                pk_values = [getattr(r, pk_field) for r in chunk]
                pk_col_expr = Column(dialect, pk_column)
                return InPredicate(dialect, pk_col_expr, Parameter(dialect, pk_values))
            predicates = [cls._build_pk_where_predicate(r._get_pk_value()) for r in chunk]
            combined = predicates[0]
            for predicate in predicates[1:]:
                combined = combined | predicate
            return combined

        async def _delete_chunk(chunk):
            where_predicate = _where_for(chunk)
            snapshot_rows = None
            if keep_snapshot and not returning_snapshot:
                query = cls.query().where(where_predicate)
                if snapshot_lock is FollowUpLock.ROW:
                    query = query.for_update()
                rows = await query.all()
                snapshot_rows = {
                    cls._snapshot_identity_key(cls._snapshot_identity_of(row)): row for row in rows
                }

            if is_soft_delete:
                data = chunk[0].prepare_delete()
                update_opts = UpdateOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    data=data,
                    where=where_predicate,
                )
                result = await backend.update(update_opts)
            else:
                delete_opts = DeleteOptions(
                    table=cls.table_name(),
                    schema_name=cls.effective_schema_name(),
                    where=where_predicate,
                    returning_columns=snapshot_columns,
                )
                result = await backend.delete(delete_opts)

            if returning_snapshot:
                cls._adapt_result_rows(result)
                wanted = [record._snapshot_identity() for record in chunk]
                snapshot_rows = {}
                for row in result.data or []:
                    if not isinstance(row, dict):
                        continue
                    identity = cls._snapshot_identity_of(row)
                    if any(identity == candidate for candidate in wanted) and all(
                        value is not None for value in identity
                    ):
                        snapshot_rows[cls._snapshot_identity_key(identity)] = row
                # One returned row per deleted row; a phantom all-NULL row
                # carries no requested identity and is not counted.
                affected_rows = len(snapshot_rows)
            else:
                affected_rows = result.affected_rows
            return affected_rows, snapshot_rows

        if effective_batch is None:
            chunks = [records]
        else:
            chunks = [
                records[start : start + effective_batch]
                for start in range(0, len(records), effective_batch)
            ]

        total_affected = 0
        snapshot_rows = {}
        try:
            async with backend.transaction(isolation_level=bulk_isolation):
                for chunk in chunks:
                    affected_rows, chunk_rows = await _delete_chunk(chunk)
                    total_affected += affected_rows
                    if chunk_rows:
                        snapshot_rows.update(chunk_rows)
        except Exception:
            # A rolled-back chunk leaves no confirmed deletion, so no record
            # may keep a snapshot from an earlier chunk.
            for record in records:
                record._clear_deleted_snapshot()
            raise

        if keep_snapshot and total_affected == len(records):
            deleted_at = datetime.now(timezone.utc)
            for record in records:
                row = snapshot_rows.get(cls._snapshot_identity_key(record._snapshot_identity()))
                if row is None:
                    raise UnsupportedFeatureError(
                        cls.__name__,
                        "full-row delete snapshot",
                        (
                            "the returned row is missing for a confirmed deletion"
                            if returning_snapshot
                            else "the pre-read row is missing for a confirmed deletion"
                        ),
                    )
                record._deleted_snapshot = record._build_deleted_snapshot(
                    row,
                    deleted_at=deleted_at,
                )

        if total_affected > 0:
            for record in records:
                if not is_soft_delete:
                    for field in pk_fields:
                        setattr(record, field, None)
                record.reset_tracking()
                await record._trigger_event(ModelEvent.AFTER_DELETE)

        return total_affected
        return affected_rows
