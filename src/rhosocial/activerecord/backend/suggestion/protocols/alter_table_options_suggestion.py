# src/rhosocial/activerecord/backend/suggestion/protocols/alter_table_options_suggestion.py
"""AlterTableOptionsSuggestionSupport protocol.

One operation, one protocol, one method: the dialect answers how to change table options.
A backend either implements it or it does not -- "this backend cannot do it" is
a refusal value, "this backend has no such decision point" is the protocol's
absence.
"""

from typing import Protocol, runtime_checkable

from ..definitions import AlterTableOptionsRequest, AlterTableOptionsSuggestion


@runtime_checkable
class AlterTableOptionsSuggestionSupport(Protocol):
    """Answers how to change table options."""

    def suggest_alter_table_options(
        self, request: AlterTableOptionsRequest
    ) -> AlterTableOptionsSuggestion:
        """Answer with an expression chain, or a refusal (``refused``/``absent``)."""
        ...  # pragma: no cover
