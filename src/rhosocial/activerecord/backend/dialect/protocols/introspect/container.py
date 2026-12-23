# src/rhosocial/activerecord/backend/dialect/protocols/introspect/container.py
"""The introspection container: the umbrella switch over the four families.

A container holds members belonging to finer domains and answers no single
capability question, so it declares no master gate. ``supports_introspection``
remains because callers ask it directly; it is the OR of the four domain
umbrellas, which is what makes "this dialect introspects at all" answerable
without turning the container into a fifth domain.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class IntrospectionContainerSupport(Protocol):
    """Protocol for the umbrella introspection switch."""

    __capability_kind__ = "container"
    __capability_group__ = "introspection"

    def supports_introspection(self) -> bool:
        """Whether any introspection family is supported."""
        ...  # pragma: no cover
