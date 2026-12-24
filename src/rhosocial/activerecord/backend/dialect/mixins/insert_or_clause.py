# src/rhosocial/activerecord/backend/dialect/mixins/insert_or_clause.py
"""InsertOrClauseMixin: the default answer for the INSERT OR spellings.

A dialect that mixes this in declares what it can spell for the core node's
``or_replace`` / ``or_ignore`` modifiers. The defaults are ``False``: a plain
``INSERT`` is a different statement, so a dialect that cannot spell the
modifier must not pretend it can. SQLite overrides both to ``True``.

The members mirror ``InsertOrClauseSupport`` exactly (the protocol and the
mixin are one capability group); a dialect that does not mix this in does not
satisfy the protocol at all, which is how a backend says "this spelling does
not exist here" rather than "it exists but is off".
"""

from __future__ import annotations


class InsertOrClauseMixin:
    """Default (refusing) answers for the INSERT OR modifier capability."""

    __capability_group__ = "insert_or_clause"
    #: No gate: nothing to validate before formatting. The node itself refuses
    #: when the dialect answers False, so the answer and the refusal are the
    #: same decision instead of a switch plus a separate check.
    __capability_gate__ = False

    def supports_insert_or_ignore(self) -> bool:
        """Whether ``INSERT OR IGNORE`` can be spelled by this dialect."""
        return False

    def supports_insert_or_replace(self) -> bool:
        """Whether ``INSERT OR REPLACE`` can be spelled by this dialect."""
        return False


__all__ = ["InsertOrClauseMixin"]
