# tests/rhosocial/activerecord_test/feature/backend/core/test_introspection_scopes.py
"""The introspection scope catalogue is derived, never declared twice."""

from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect
from rhosocial.activerecord.backend.introspection import SCOPE_PROBE, introspection_scopes
from rhosocial.activerecord.backend.introspection.types import IntrospectionScope


class TestScopeCatalogue:
    def test_every_scope_has_a_probe(self):
        assert set(SCOPE_PROBE) == set(IntrospectionScope)

    def test_a_dialect_without_probes_reports_no_scope(self):
        assert introspection_scopes(object()) == ()

    def test_the_catalogue_follows_the_switches(self):
        dialect = SQLiteDialect(version=(3, 53, 0))
        scopes = introspection_scopes(dialect)
        for scope in scopes:
            assert getattr(dialect, SCOPE_PROBE[scope])()

    def test_a_switch_that_says_no_removes_the_scope(self, monkeypatch):
        dialect = SQLiteDialect(version=(3, 53, 0))
        monkeypatch.setattr(dialect, "supports_index_introspection", lambda: False)
        assert IntrospectionScope.INDEX not in introspection_scopes(dialect)

    def test_the_dummy_declares_no_scope(self):
        assert introspection_scopes(DummyDialect()) == ()
