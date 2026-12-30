# src/rhosocial/activerecord/backend/expression/query_parts/partition_selection.py
"""Explicit partition selection for DQL/DML table references.

Engines that expose their partitions by name (or by key) accept a clause on a
table reference: ``SELECT ... FROM t PARTITION (p0)``,
``INSERT INTO t PARTITION (p0) ...``, ``DELETE FROM t PARTITION (p0) ...``.
This node is the request; how -- and whether -- a dialect can spell it is the
dialect's answer, checked when the node is formatted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, Tuple

from ..bases.bases import BaseExpression

if TYPE_CHECKING:  # pragma: no cover
    from ...dialect.base import SQLDialectBase


class PartitionSelection(BaseExpression):
    """A partition (or subpartition) clause attached to a table reference.

    Exactly one target form is given:

    * ``names`` -- partitions (or subpartitions) named as the engine spells
      them, formatted as ``PARTITION (p0, p1)``;
    * ``for_key`` -- key values meaning "the partition that would hold them",
      formatted as ``PARTITION FOR (...)`` where a dialect has that form.

    ``subpartition`` switches the keyword from ``PARTITION`` to
    ``SUBPARTITION``.

    The node guarantees the request is well formed; it does not judge whether
    the bound dialect can express it. A dialect without the form raises
    ``UnsupportedFeatureError`` at format time rather than dropping the clause.
    """

    __slots__ = ("names", "for_key", "subpartition")

    def __init__(
        self,
        dialect: "SQLDialectBase",
        names: Iterable[str] = (),
        for_key: Iterable[BaseExpression] = (),
        *,
        subpartition: bool = False,
    ) -> None:
        """Record one selection target.

        Args:
            dialect: The dialect that will format this clause.
            names: Partition (or subpartition) names. Mutually exclusive with
                ``for_key``.
            for_key: Key values selecting the partition that holds them.
                Mutually exclusive with ``names``.
            subpartition: Whether the names/keys address subpartitions.

        Raises:
            ValueError: Neither or both target forms were given, or a name is
                empty.
            TypeError: A name is not a string, a key is not a
                :class:`BaseExpression`, or ``subpartition`` is not a bool.
        """
        super().__init__(dialect)

        name_tuple: Tuple[str, ...] = tuple(names)
        key_tuple: Tuple[BaseExpression, ...] = tuple(for_key)
        if bool(name_tuple) == bool(key_tuple):
            raise ValueError(
                "PartitionSelection takes exactly one of names or for_key, "
                f"got {len(name_tuple)} name(s) and {len(key_tuple)} key value(s)"
            )
        for position, name in enumerate(name_tuple):
            if not isinstance(name, str):
                raise TypeError(
                    f"names[{position}] must be a str, got {type(name).__name__}"
                )
            if not name:
                raise ValueError(f"names[{position}] is empty; a partition name is required")
        for position, key in enumerate(key_tuple):
            if not isinstance(key, BaseExpression):
                raise TypeError(
                    f"for_key[{position}] must be a BaseExpression, "
                    f"got {type(key).__name__}"
                )
        if not isinstance(subpartition, bool):
            raise TypeError(
                f"subpartition must be a bool, got {type(subpartition).__name__}"
            )

        self.names = name_tuple
        self.for_key = key_tuple
        self.subpartition = subpartition

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this expression."""
        return "format_partition_selection"
