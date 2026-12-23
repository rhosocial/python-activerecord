# src/rhosocial/activerecord/backend/suggestion/protocols/generated_key_suggestion.py
"""GeneratedKeySuggestionSupport -- how a dialect declares a generated key.

A backend suggestion, not a capability: the capability probes answer whether a
particular mechanism's *syntax* can be written, while this answers which
mechanism the caller should use for a generated key, which of the requested
options survive, and what to do when the caller's preference cannot be
honoured.

The method takes one frozen request so every dialect answers the same question
with the same signature. ``default_type`` is required, so unlike the families
whose requests are all-default, there is no default request instance. Version
and connection state stay on the dialect.
"""

from typing import Protocol, runtime_checkable

from ..definitions.generated_key import GeneratedKeyRequest, GeneratedKeySuggestion


@runtime_checkable
class GeneratedKeySuggestionSupport(Protocol):
    """A dialect's answer for a requested generated-key declaration."""

    def suggest_generated_key(
        self, request: GeneratedKeyRequest
    ) -> GeneratedKeySuggestion:
        """Answer how the key should be declared and supplied.

        ``request.preference`` names the mechanism the caller wants. A dialect
        that can express it answers with that mechanism and reports each
        requested option as honoured or refused. A dialect that cannot express
        it answers ``refused`` with ``alternatives`` -- it never substitutes a
        mechanism the caller did not ask for.
        """
        ...  # pragma: no cover


__all__ = ["GeneratedKeySuggestionSupport"]
