# src/rhosocial/activerecord/backend/impl/dummy/mixins/ddl_sequence.py
"""Dummy advertises the sequence domain so its generic formatters are exercised.

The generic ``SequenceMixin`` answers False for the master switch because most
engines that have no sequence object would otherwise format SQL they reject. The
remaining sequence switches Dummy states on its own class, where they read as one
region of a dialect that claims the whole domain -- this module adds the master
switch beside them, so ``dummy:ddl_sequence`` holds the domain's answer.
"""


class DummySequenceMixin:

    def supports_sequence(self) -> bool:
        """True so CREATE/DROP/ALTER SEQUENCE format through the shared code."""
        return True
