# src/rhosocial/activerecord/backend/dialect/mixins/partition_selection.py
"""Dialect mixins for explicit partition selection in DQL/DML.

The clause shape lives in the ``partition_selection`` container; each
statement domain is its own capability group with a master gate, a gate
validator and a formatter, mirroring the RETURNING split:

* :class:`PartitionSelectionSelectMixin` -- ``partition_selection_select``;
* :class:`PartitionSelectionInsertMixin` -- ``partition_selection_insert``;
* :class:`PartitionSelectionUpdateMixin` -- ``partition_selection_update``;
* :class:`PartitionSelectionDeleteMixin` -- ``partition_selection_delete``;
* :class:`PartitionSelectionMergeMixin` -- ``partition_selection_merge``.

:class:`PartitionSelectionMixin` is the compatibility aggregate. A dialect
that cannot spell a form refuses with ``UnsupportedFeatureError`` instead of
dropping the clause.
"""

from typing import TYPE_CHECKING, Tuple

from ..exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.query_parts.partition_selection import PartitionSelection


class PartitionSelectionOptionsMixin:
    """Container for the partition-selection shapes shared by the domains.

    Declares no master gate: the shapes describe what the clause may contain,
    not whether a statement may carry it. The statement domains own that.
    """

    __capability_kind__ = "container"
    __capability_group__ = "partition_selection"
    __capability_gate__ = False

    def supports_partition_for_selection(self) -> bool:
        """Whether ``PARTITION FOR (keys)`` is available. Defaults to False."""
        return False

    def supports_subpartition_selection(self) -> bool:
        """Whether ``SUBPARTITION (...)`` is available. Defaults to False."""
        return False

    def validate_partition_selection_for_supported(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: the key value form is expressible here. Returns True or raises."""
        if expr.for_key and not self.supports_partition_for_selection():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION FOR selection",
                "This dialect does not support selecting a partition by key value.",
            )
        return True

    def validate_partition_selection_subpartition_supported(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: subpartition addressing is expressible here. Returns True or raises."""
        if expr.subpartition and not self.supports_subpartition_selection():
            raise UnsupportedFeatureError(
                self.name,
                "SUBPARTITION selection",
                "This dialect does not support addressing subpartitions.",
            )
        return True

    def validate_partition_selection_names(self, expr: "PartitionSelection") -> bool:
        """One check: the dialect accepts the number of names given.

        The core default accepts; a dialect with a stricter limit (ClickHouse
        takes exactly one partition id) overrides this and raises.
        """
        return True

    def validate_partition_selection_key_values(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: the key values are acceptable to this dialect.

        The core default accepts; a dialect that resolves the ``FOR`` clause
        before binding (Oracle) overrides this and raises for expressions that
        render bind parameters.
        """
        return True

    def format_partition_selection(self, expr: "PartitionSelection") -> Tuple[str, tuple]:
        """Format ``PARTITION (...)`` / ``PARTITION FOR (...)``.

        Args:
            expr: The selection to render.

        Returns:
            A ``(sql, params)`` tuple; ``params`` carries the key expressions'
            bind parameters for the ``FOR`` form.

        Raises:
            UnsupportedFeatureError: If the dialect cannot express this form.
        """
        self.validate_partition_selection_for_supported(expr)
        self.validate_partition_selection_subpartition_supported(expr)
        word = "SUBPARTITION" if expr.subpartition else "PARTITION"

        if expr.for_key:
            self.validate_partition_selection_key_values(expr)
            parts = []
            params = []
            for key in expr.for_key:
                key_sql, key_params = key.to_sql()
                parts.append(key_sql)
                params.extend(key_params)
            return f"{word} FOR ({', '.join(parts)})", tuple(params)

        self.validate_partition_selection_names(expr)
        names = ", ".join(self.format_identifier(name) for name in expr.names)
        return f"{word} ({names})", ()


class PartitionSelectionSelectMixin(PartitionSelectionOptionsMixin):
    """The ``partition_selection_select`` domain: SELECT may name a partition."""

    __capability_group__ = "partition_selection_select"
    __capability_gate__ = True

    def supports_partition_selection_select(self) -> bool:
        """Whether SELECT accepts a partition selection. Defaults to False."""
        return False

    def validate_partition_selection_select_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: SELECT may carry a partition selection. Returns True or raises."""
        if not self.supports_partition_selection_select():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION selection in SELECT",
                "This dialect does not support naming a partition in a SELECT statement.",
            )
        return True

    def format_select_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a SELECT table reference."""
        self.validate_partition_selection_select_gate(expr)
        return self.format_partition_selection(expr)


class PartitionSelectionInsertMixin(PartitionSelectionOptionsMixin):
    """The ``partition_selection_insert`` domain: INSERT may name a partition."""

    __capability_group__ = "partition_selection_insert"
    __capability_gate__ = True

    def supports_partition_selection_insert(self) -> bool:
        """Whether INSERT accepts a partition selection. Defaults to False."""
        return False

    def validate_partition_selection_insert_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: INSERT may carry a partition selection. Returns True or raises."""
        if not self.supports_partition_selection_insert():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION selection in INSERT",
                "This dialect does not support naming a partition in an INSERT statement.",
            )
        return True

    def format_insert_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to an INSERT target."""
        self.validate_partition_selection_insert_gate(expr)
        return self.format_partition_selection(expr)


class PartitionSelectionUpdateMixin(PartitionSelectionOptionsMixin):
    """The ``partition_selection_update`` domain: UPDATE may name a partition."""

    __capability_group__ = "partition_selection_update"
    __capability_gate__ = True

    def supports_partition_selection_update(self) -> bool:
        """Whether UPDATE accepts a partition selection. Defaults to False."""
        return False

    def validate_partition_selection_update_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: UPDATE may carry a partition selection. Returns True or raises."""
        if not self.supports_partition_selection_update():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION selection in UPDATE",
                "This dialect does not support naming a partition in an UPDATE statement.",
            )
        return True

    def format_update_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to an UPDATE target."""
        self.validate_partition_selection_update_gate(expr)
        return self.format_partition_selection(expr)


class PartitionSelectionDeleteMixin(PartitionSelectionOptionsMixin):
    """The ``partition_selection_delete`` domain: DELETE may name a partition."""

    __capability_group__ = "partition_selection_delete"
    __capability_gate__ = True

    def supports_partition_selection_delete(self) -> bool:
        """Whether DELETE accepts a partition selection. Defaults to False."""
        return False

    def validate_partition_selection_delete_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: DELETE may carry a partition selection. Returns True or raises."""
        if not self.supports_partition_selection_delete():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION selection in DELETE",
                "This dialect does not support naming a partition in a DELETE statement.",
            )
        return True

    def format_delete_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a DELETE target."""
        self.validate_partition_selection_delete_gate(expr)
        return self.format_partition_selection(expr)


class PartitionSelectionMergeMixin(PartitionSelectionOptionsMixin):
    """The ``partition_selection_merge`` domain: MERGE may name a partition."""

    __capability_group__ = "partition_selection_merge"
    __capability_gate__ = True

    def supports_partition_selection_merge(self) -> bool:
        """Whether MERGE accepts a partition selection. Defaults to False."""
        return False

    def validate_partition_selection_merge_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: MERGE may carry a partition selection. Returns True or raises."""
        if not self.supports_partition_selection_merge():
            raise UnsupportedFeatureError(
                self.name,
                "PARTITION selection in MERGE",
                "This dialect does not support naming a partition in a MERGE statement.",
            )
        return True

    def format_merge_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a MERGE target."""
        self.validate_partition_selection_merge_gate(expr)
        return self.format_partition_selection(expr)


class PartitionSelectionMixin(
    PartitionSelectionSelectMixin,
    PartitionSelectionInsertMixin,
    PartitionSelectionUpdateMixin,
    PartitionSelectionDeleteMixin,
    PartitionSelectionMergeMixin,
):
    """Compatibility aggregate: composes every statement domain and its options.

    Declares no members of its own, so a dialect that composes this mixin opts
    into the whole partition-selection vocabulary and answers each domain
    through its own gate.
    """
