# src/rhosocial/activerecord/backend/dialect/protocols/query/returning.py
"""RETURNING support protocols, split by statement domain.

The clause's shared options live in :class:`ReturningOptionsSupport` (the
``returning`` container group). Each statement domain has its own protocol,
gate switch, gate validator and formatter:

* :class:`ReturningInsertSupport` -- ``returning_insert``;
* :class:`ReturningUpdateSupport` -- ``returning_update``;
* :class:`ReturningDeleteSupport` -- ``returning_delete``.

:class:`ReturningSupport` is the compatibility aggregate of all four.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import ReturningClause


@runtime_checkable
class ReturningOptionsSupport(Protocol):
    """The ``returning`` container: clause options shared by all statements."""

    __capability_kind__ = "container"
    __capability_group__ = "returning"

    def supports_returning_expressions(self) -> bool:
        """Whether non-column expressions are allowed in a RETURNING clause."""
        ...  # pragma: no cover

    def supports_returning_alias(self) -> bool:
        """Whether a clause-level alias is allowed on a RETURNING clause."""
        ...  # pragma: no cover

    def supports_returning_wildcard(self) -> bool:
        """Whether ``RETURNING *`` is allowed."""
        ...  # pragma: no cover

    def supports_returning_single_row(self) -> bool:
        """Whether RETURNING is inherently single-row."""
        ...  # pragma: no cover

    def supports_returning_old_new(self) -> bool:
        """Whether ``OLD.<col>`` / ``NEW.<col>`` references are allowed."""
        ...  # pragma: no cover

    def supports_returning_into(self) -> bool:
        """Whether ``RETURNING ... INTO`` / ``OUTPUT ... INTO`` is supported."""
        ...  # pragma: no cover

    def format_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause without naming the statement domain.

        Compatibility facade for the pre-split surface; the domain formatters
        below are the gated entry points.
        """
        ...  # pragma: no cover


@runtime_checkable
class ReturningInsertSupport(Protocol):
    """The ``returning_insert`` domain."""

    __capability_group__ = "returning_insert"
    __capability_gate__ = True

    def supports_returning_insert(self) -> bool:
        """Whether RETURNING clause is supported for INSERT statements."""
        ...  # pragma: no cover

    def validate_returning_insert_gate(self, expr: "ReturningClause") -> bool:
        """One check: INSERT may carry a RETURNING clause. Returns True or raises."""
        ...  # pragma: no cover

    def format_insert_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to an INSERT."""
        ...  # pragma: no cover


@runtime_checkable
class ReturningUpdateSupport(Protocol):
    """The ``returning_update`` domain."""

    __capability_group__ = "returning_update"
    __capability_gate__ = True

    def supports_returning_update(self) -> bool:
        """Whether RETURNING clause is supported for UPDATE statements."""
        ...  # pragma: no cover

    def validate_returning_update_gate(self, expr: "ReturningClause") -> bool:
        """One check: UPDATE may carry a RETURNING clause. Returns True or raises."""
        ...  # pragma: no cover

    def format_update_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to an UPDATE."""
        ...  # pragma: no cover


@runtime_checkable
class ReturningDeleteSupport(Protocol):
    """The ``returning_delete`` domain."""

    __capability_group__ = "returning_delete"
    __capability_gate__ = True

    def supports_returning_delete(self) -> bool:
        """Whether RETURNING clause is supported for DELETE statements."""
        ...  # pragma: no cover

    def validate_returning_delete_gate(self, expr: "ReturningClause") -> bool:
        """One check: DELETE may carry a RETURNING clause. Returns True or raises."""
        ...  # pragma: no cover

    def format_delete_returning_clause(self, expr: "ReturningClause") -> Tuple[str, Tuple]:
        """Format a RETURNING clause attached to a DELETE."""
        ...  # pragma: no cover


@runtime_checkable
class ReturningSupport(
    ReturningOptionsSupport,
    ReturningInsertSupport,
    ReturningUpdateSupport,
    ReturningDeleteSupport,
    Protocol,
):
    """Compatibility aggregate of the three statement domains and their options.

    Declares no members of its own: composing it is how a dialect opts into the
    whole RETURNING vocabulary.
    """
