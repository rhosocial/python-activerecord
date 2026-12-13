# src/rhosocial/activerecord/backend/dialect/protocols/query/partition_selection.py
"""Partition selection support protocols, split by statement domain.

The clause's shared shapes live in :class:`PartitionSelectionOptionsSupport`
(the ``partition_selection`` container group). Each statement domain has its
own protocol, gate switch, gate validator and formatter:

* :class:`PartitionSelectionSelectSupport` -- ``partition_selection_select``;
* :class:`PartitionSelectionInsertSupport` -- ``partition_selection_insert``;
* :class:`PartitionSelectionUpdateSupport` -- ``partition_selection_update``;
* :class:`PartitionSelectionDeleteSupport` -- ``partition_selection_delete``;
* :class:`PartitionSelectionMergeSupport` -- ``partition_selection_merge``.

:class:`PartitionSelectionSupport` is the compatibility aggregate.
"""

from typing import TYPE_CHECKING, Protocol, Tuple, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.query_parts.partition_selection import PartitionSelection


@runtime_checkable
class PartitionSelectionOptionsSupport(Protocol):
    """The ``partition_selection`` container: clause shapes shared by all statements."""

    __capability_kind__ = "container"
    __capability_group__ = "partition_selection"

    def supports_partition_for_selection(self) -> bool:
        """Whether ``PARTITION FOR (keys)`` is available."""
        ...  # pragma: no cover

    def supports_subpartition_selection(self) -> bool:
        """Whether ``SUBPARTITION (...)`` is available."""
        ...  # pragma: no cover

    def validate_partition_selection_for_supported(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: the key value form is expressible here. Returns True or raises."""
        ...  # pragma: no cover

    def validate_partition_selection_subpartition_supported(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: subpartition addressing is expressible here. Returns True or raises."""
        ...  # pragma: no cover

    def validate_partition_selection_names(self, expr: "PartitionSelection") -> bool:
        """One check: the dialect accepts the number of names given."""
        ...  # pragma: no cover

    def validate_partition_selection_key_values(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: the key values are acceptable to this dialect."""
        ...  # pragma: no cover

    def format_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format ``PARTITION (...)`` / ``PARTITION FOR (...)``."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionSelectSupport(Protocol):
    """The ``partition_selection_select`` domain."""

    __capability_group__ = "partition_selection_select"
    __capability_gate__ = True

    def supports_partition_selection_select(self) -> bool:
        """Whether SELECT accepts a partition selection."""
        ...  # pragma: no cover

    def validate_partition_selection_select_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: SELECT may carry a partition selection. Returns True or raises."""
        ...  # pragma: no cover

    def format_select_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a SELECT table reference."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionInsertSupport(Protocol):
    """The ``partition_selection_insert`` domain."""

    __capability_group__ = "partition_selection_insert"
    __capability_gate__ = True

    def supports_partition_selection_insert(self) -> bool:
        """Whether INSERT accepts a partition selection."""
        ...  # pragma: no cover

    def validate_partition_selection_insert_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: INSERT may carry a partition selection. Returns True or raises."""
        ...  # pragma: no cover

    def format_insert_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to an INSERT target."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionUpdateSupport(Protocol):
    """The ``partition_selection_update`` domain."""

    __capability_group__ = "partition_selection_update"
    __capability_gate__ = True

    def supports_partition_selection_update(self) -> bool:
        """Whether UPDATE accepts a partition selection."""
        ...  # pragma: no cover

    def validate_partition_selection_update_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: UPDATE may carry a partition selection. Returns True or raises."""
        ...  # pragma: no cover

    def format_update_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to an UPDATE target."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionDeleteSupport(Protocol):
    """The ``partition_selection_delete`` domain."""

    __capability_group__ = "partition_selection_delete"
    __capability_gate__ = True

    def supports_partition_selection_delete(self) -> bool:
        """Whether DELETE accepts a partition selection."""
        ...  # pragma: no cover

    def validate_partition_selection_delete_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: DELETE may carry a partition selection. Returns True or raises."""
        ...  # pragma: no cover

    def format_delete_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a DELETE target."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionMergeSupport(Protocol):
    """The ``partition_selection_merge`` domain."""

    __capability_group__ = "partition_selection_merge"
    __capability_gate__ = True

    def supports_partition_selection_merge(self) -> bool:
        """Whether MERGE accepts a partition selection."""
        ...  # pragma: no cover

    def validate_partition_selection_merge_gate(
        self, expr: "PartitionSelection"
    ) -> bool:
        """One check: MERGE may carry a partition selection. Returns True or raises."""
        ...  # pragma: no cover

    def format_merge_partition_selection(
        self, expr: "PartitionSelection"
    ) -> Tuple[str, tuple]:
        """Format a partition selection attached to a MERGE target."""
        ...  # pragma: no cover


@runtime_checkable
class PartitionSelectionSupport(
    PartitionSelectionOptionsSupport,
    PartitionSelectionSelectSupport,
    PartitionSelectionInsertSupport,
    PartitionSelectionUpdateSupport,
    PartitionSelectionDeleteSupport,
    PartitionSelectionMergeSupport,
    Protocol,
):
    """Compatibility aggregate of the statement domains and their options.

    Declares no members of its own: composing it is how a dialect opts into the
    whole partition-selection vocabulary.
    """

    __capability_kind__ = "container"
