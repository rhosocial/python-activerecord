# src/rhosocial/activerecord/backend/impl/dummy/mixins/ilike.py
"""Dummy advertises ILIKE so the generic predicate formatter is exercised.

The generic ``ILIKEMixin`` answers False because not every engine has it. Dummy
answers True precisely so the shared formatter runs end to end in the suites
that drive this dialect.
"""


class DummyILIKEMixin:

    def supports_ilike(self) -> bool:
        """True so the generic ILIKE formatting is under test, not skipped."""
        return True
