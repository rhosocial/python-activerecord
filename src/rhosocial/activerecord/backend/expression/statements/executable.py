# src/rhosocial/activerecord/backend/expression/statements/executable.py
"""
Executable protocol for expression validation.

This module defines the Executable protocol which expressions must implement
to be considered valid for named-query execution, and the DDL statement family
that satisfies it by declaring its type once.
"""

from typing import Protocol, runtime_checkable

from rhosocial.activerecord.backend.schema import StatementType

from ..bases.bases import BaseExpression, CategoryBase


@runtime_checkable
class Executable(Protocol):
    """Executable protocol - defines the interface for expressions that can be executed.

    Expressions implementing this protocol must provide a statement_type property
    that indicates what kind of SQL statement they represent.

    Usage:
        from rhosocial.activerecord.backend.expression.statements.executable import Executable
        from rhosocial.activerecord.backend.expression.statements.dql import QueryStatement

        if isinstance(my_expression, Executable):
            stmt_type = my_expression.statement_type
    """

    @property
    def statement_type(self) -> StatementType:  # pragma: no cover
        """Return the statement type for this expression.

        Returns:
            StatementType: The type of SQL statement (DQL, DML, DDL, EXPLAIN, etc.)
        """
        ...


class DDLStatement(CategoryBase, BaseExpression):
    """Family base for standalone DDL statements: the answer is ``DDL``.

    A DDL statement is a statement, not a fragment: ``CREATE``/``ALTER``/
    ``DROP``/``COMMENT``/``REFRESH``/``TRUNCATE`` can be handed to a backend on
    its own, so it satisfies :class:`Executable` and the named-expression CLI
    may run it. The statement type is a property of the **family** -- no member
    has a different answer -- so it is declared once, here, instead of on every
    class. A new DDL node inherits it, and a node that declares no
    ``statement_type`` at all stays a fragment (the CLI reports those as
    clauses, because nothing there is executable on its own).

    The protocol's member is an attribute; declaring it as class data satisfies
    the same contract as the ``statement_type`` property on DQL/DML nodes, and
    lets the identity be read off the class without constructing an instance.

    ``CategoryBase`` keeps the family base out of the artifact registry: no
    artifact names it, and admitting it would publish a kind that formats no
    SQL. Concrete members inherit the marker only indirectly, so they stay
    registered and serializable.
    """

    statement_type = StatementType.DDL
