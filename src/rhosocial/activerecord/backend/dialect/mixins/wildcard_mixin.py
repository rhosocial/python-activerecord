# .../mixins/wildcard_mixin.py
"""Per-feature mixin for WildcardSupport. Members/order/signature mirror the protocol."""

from typing import TYPE_CHECKING, Tuple

from ...expression.value_types.wildcards import AllColumnsWildcard

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.value_types.wildcards import RowCountWildcard


class WildcardMixin:
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    def format_all_columns_wildcard(self, expr: "AllColumnsWildcard") -> "Tuple[str, tuple]":
        """Format a :class:`~...expression.value_types.wildcards.AllColumnsWildcard`.

        A bare ``*`` when no relation is set -- the surrounding clause's
        formatter decides what the expansion spans. With a relation, the
        qualifier is the spelling the query itself uses: the alias when the
        reference carries one, the relation's own qualified name otherwise.

        Args:
            expr: The all-columns wildcard being formatted.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is empty.

        Raises:
            TypeError: ``relation`` is set but is not a ``NamedRelationRef``.
        """
        relation = expr.relation
        if relation is None:
            return "*", ()
        from ...expression.sources import NamedRelationRef

        if not isinstance(relation, NamedRelationRef):
            raise TypeError(
                f"AllColumnsWildcard.relation must be a NamedRelationRef, "
                f"got {type(relation).__name__}"
            )
        if relation.alias:
            qualifier = self.format_identifier(relation.alias, relation.alias_need_quote)
        else:
            qualifier, _ = relation.relation.to_sql()
        return f"{qualifier}.*", ()

    def format_row_count_wildcard(self, expr: "RowCountWildcard") -> "Tuple[str, tuple]":
        """Format a :class:`~...expression.value_types.wildcards.RowCountWildcard`.

        The bare asterisk, and nothing else: the row-count wildcard carries
        no relation by contract.

        Args:
            expr: The row-count wildcard being formatted.

        Returns:
            A ``(sql, params)`` tuple; ``params`` is empty.
        """
        return "*", ()
