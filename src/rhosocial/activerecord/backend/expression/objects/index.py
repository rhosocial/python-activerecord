# src/rhosocial/activerecord/backend/expression/objects/index.py
"""
Indexes -- access paths over a relation.

An index is a persistent, named object, so it is a :class:`SchemaObject`.
It is **not** a relation: ``FROM my_index`` is not legal, and a table
expression must never stand in for an index name. That distinction is the
whole reason the object kinds are separate types.
"""

from .base import SchemaObject

__all__ = ["Index"]


class Index(SchemaObject):
    """An index.

    The relation an index is created over is *not* part of the index's
    identity -- ``CREATE INDEX ix ON users`` names two objects in two
    namespaces, and each carries its own. That is why this class adds no
    slot for the target table.

    Nor does the index's identity include a schema level in the ``CREATE
    INDEX`` position: an index is created inside its table's schema, so most
    engines accept a schema qualifier only in ``DROP INDEX`` (and wherever
    the statement form allows one), not on the index name of ``CREATE
    INDEX``. Whether a dialect can express a supplied ``schema_name`` in a
    given statement position is answered by that dialect's capability probe,
    not by this object.
    """

    @property
    def format_method(self) -> str:
        """The dialect formatting method that formats this index."""
        return "format_index_object"