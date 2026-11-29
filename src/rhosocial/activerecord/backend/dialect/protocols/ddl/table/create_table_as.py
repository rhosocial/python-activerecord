# src/rhosocial/activerecord/backend/dialect/protocols/ddl/table/create_table_as.py
"""
CreateTableAsSupport.

``CREATE TABLE ... AS <query>`` -- derive the shape from a query's result.

Naming an object is not here -- that is
:mod:`~rhosocial.activerecord.backend.dialect.protocols.object`.
"""

from typing import Tuple, Protocol, runtime_checkable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .....expression.statements import (
        CreateTableAsStatement,
    )


@runtime_checkable
class CreateTableAsSupport(Protocol):
    """``CREATE TABLE ... AS <query>`` -- derive the shape from a query's result.

    One protocol per statement expression: the ``format_*`` methods below are
    the counterparts of the ``format_method`` those expressions declare.

    The optional ``WITH [NO] DATA`` population clause is gated by
    :meth:`MaterializedViewSupport.supports_with_data_clause`, which is
    declared once for the clause's three consumers (CTAS, CREATE MATERIALIZED
    VIEW, REFRESH MATERIALIZED VIEW).
    """

    def supports_create_table_as(self) -> bool:
        """Whether the engine accepts the form ``create_table_as``.

        Defaults to ``False``; a dialect that accepts it returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_table_as_bind_parameters(self) -> bool:
        """Whether a CTAS body may carry bind parameters.

        Defaults to ``False``: a DDL statement carries no bind parameters
        unless the dialect says it can, so a dialect that does not answer
        refuses rather than emitting a statement the engine may reject. A
        dialect whose engine accepts them returns ``True``.
        """
        ...  # pragma: no cover

    def validate_create_table_as_supported(self, expr: "CreateTableAsStatement") -> bool:
        """One check: CREATE TABLE ... AS is supported. Returns True or raises."""
        ...  # pragma: no cover

    def validate_create_table_as_with_data_supported(self, expr: "CreateTableAsStatement") -> bool:
        """One check: the requested WITH [NO] DATA clause is supported. Returns True or raises."""
        ...  # pragma: no cover

    def format_create_table_as_statement(self, expr: "CreateTableAsStatement") -> Tuple[str, tuple]:
        """Render a :class:`~....expression.statements.CreateTableAsStatement`.

        Raises rather than emitting an unsupported form: a statement the
        engine cannot parse is not a statement worth producing.
        """
        ...  # pragma: no cover
