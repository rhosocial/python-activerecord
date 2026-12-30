# tests/rhosocial/activerecord_test/feature/basic/upsert/test_upsert_sqlite.py
"""Model-level upsert on SQLite: the caller's policy, the dialect's answer.

Covers the three behaviours the plan fixes:

* ``DO NOTHING`` on a duplicate leaves the existing row alone, returns 0 and
  leaves the instance a proposal (no fabricated key, no AFTER_INSERT);
* ``DO UPDATE`` writes only the named columns, leaving the others untouched;
* a guard on the update branch decides whether the overwrite happens at all.

It also pins the call-site failures: an existing record cannot take a policy,
an unknown field is rejected, and a dialect without the decision point refuses
before any statement exists.
"""

from typing import ClassVar, Optional

try:
    from typing import Annotated
except ImportError:  # Python 3.8, where Annotated is still in typing_extensions
    from typing_extensions import Annotated

import pytest

from rhosocial.activerecord.base import ConflictPolicy, UpsertStatus, UseColumn
from rhosocial.activerecord.base.field_proxy import FieldProxy
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ComparisonPredicate,
    IsNullPredicate,
    ProposedValue,
)
from rhosocial.activerecord.backend.suggestion import (
    SuggestionAnswerStatus,
    UpsertRequest,
    UpsertSuggestion,
)
from rhosocial.activerecord.backend.impl.sqlite.backend import SQLiteBackend
from rhosocial.activerecord.model import ActiveRecord


class UpsertItem(ActiveRecord):
    """One row per (owner, item_key), with an auto-increment surrogate key."""

    __primary_key__ = "id"

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls):
        return "upsert_items"

    id: Optional[int] = None
    owner: str = ""
    item_key: str = ""
    expires_at: int = 0
    note: str = ""


DDL = (
    "DROP TABLE IF EXISTS upsert_items; "
    "CREATE TABLE upsert_items ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "owner TEXT NOT NULL, "
    "item_key TEXT NOT NULL, "
    "expires_at INTEGER NOT NULL DEFAULT 0, "
    "note TEXT NOT NULL DEFAULT ''); "
    "CREATE UNIQUE INDEX ux_upsert_items_owner_key ON upsert_items(owner, item_key)"
)


class UpsertAlias(ActiveRecord):
    """A model whose ``owner_key`` field is stored in a column named ``owner``."""

    __primary_key__ = "id"

    c: ClassVar[FieldProxy] = FieldProxy()

    @classmethod
    def table_name(cls):
        return "upsert_alias"

    id: Optional[int] = None
    owner_key: Annotated[str, UseColumn("owner")] = ""
    item_key: str = ""
    note: str = ""


DDL_ALIAS = (
    "DROP TABLE IF EXISTS upsert_alias; "
    "CREATE TABLE upsert_alias ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "owner TEXT NOT NULL, "
    "item_key TEXT, "
    "note TEXT NOT NULL DEFAULT ''); "
    "CREATE UNIQUE INDEX ux_upsert_alias_owner_key "
    "ON upsert_alias(owner, item_key) WHERE item_key IS NOT NULL"
)


@pytest.fixture
def upsert_tables():
    backend = SQLiteBackend(database=":memory:")
    UpsertItem.__backend__ = backend
    backend.executescript(DDL)
    yield backend
    backend.disconnect()


def _stored(owner="o", item_key="k"):
    return (
        UpsertItem.query()
        .where(UpsertItem.c.owner == owner)
        .where(UpsertItem.c.item_key == item_key)
        .one()
    )


def test_do_nothing_leaves_the_existing_row_and_the_proposal(upsert_tables):
    first = UpsertItem(owner="o", item_key="k", expires_at=10, note="first")
    assert first.save() == 1

    second = UpsertItem(owner="o", item_key="k", expires_at=20, note="second")
    affected = second.save(on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key")))

    assert affected == 0
    outcome = second.upsert_outcome
    assert outcome is not None
    assert outcome.status is UpsertStatus.IGNORED
    assert outcome.affected_rows == 0
    assert outcome.record_is_new is True
    assert second.is_new_record is True
    assert second.id is None
    stored = _stored()
    assert stored is not None
    assert stored.expires_at == 10
    assert stored.note == "first"
    assert UpsertItem.query().count() == 1


def test_do_nothing_on_a_new_row_reports_inserted(upsert_tables):
    record = UpsertItem(owner="o", item_key="k", expires_at=10)
    affected = record.save(
        on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key"))
    )

    assert affected >= 1
    outcome = record.upsert_outcome
    assert outcome is not None
    assert outcome.status is UpsertStatus.INSERTED
    assert outcome.affected_rows >= 1
    assert outcome.record_is_new is False
    assert record.is_new_record is False


def test_do_update_writes_only_the_named_columns(upsert_tables):
    first = UpsertItem(owner="o", item_key="k", expires_at=10, note="first")
    first.save()

    second = UpsertItem(owner="o", item_key="k", expires_at=20, note="second")
    affected = second.save(
        on_conflict=ConflictPolicy.do_update(
            target=("owner", "item_key"), update_columns=("expires_at",)
        )
    )

    assert affected >= 1
    outcome = second.upsert_outcome
    assert outcome is not None
    assert outcome.status is UpsertStatus.WRITTEN
    assert outcome.affected_rows >= 1
    assert outcome.record_is_new is False
    stored = _stored()
    assert stored is not None
    assert stored.expires_at == 20
    assert stored.note == "first"
    assert stored.id == first.id
    assert second.id == first.id


def test_a_guard_decides_whether_the_overwrite_happens(upsert_tables):
    first = UpsertItem(owner="o", item_key="k", expires_at=30)
    first.save()

    dialect = upsert_tables.dialect
    guard = ComparisonPredicate(
        dialect,
        ">",
        ProposedValue(dialect, "expires_at"),
        Column(dialect, "expires_at"),
    )

    stale = UpsertItem(owner="o", item_key="k", expires_at=20)
    assert (
        stale.save(
            on_conflict=ConflictPolicy.do_update(
                target=("owner", "item_key"),
                update_columns=("expires_at",),
                update_where=guard,
            )
        )
        == 0
    )
    stale_outcome = stale.upsert_outcome
    assert stale_outcome is not None
    assert stale_outcome.status is UpsertStatus.UNCHANGED
    assert _stored().expires_at == 30

    fresher = UpsertItem(owner="o", item_key="k", expires_at=40)
    affected = fresher.save(
        on_conflict=ConflictPolicy.do_update(
            target=("owner", "item_key"),
            update_columns=("expires_at",),
            update_where=guard,
        )
    )
    assert affected >= 1
    fresher_outcome = fresher.upsert_outcome
    assert fresher_outcome is not None
    assert fresher_outcome.status is UpsertStatus.WRITTEN
    assert _stored().expires_at == 40


def test_bulk_do_nothing_keeps_only_the_new_rows(upsert_tables):
    existing = UpsertItem(owner="o", item_key="k", expires_at=10)
    existing.save()

    records = [
        UpsertItem(owner="o", item_key="k", expires_at=20),
        UpsertItem(owner="o", item_key="k2", expires_at=30),
    ]
    UpsertItem.bulk_create(
        records,
        on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key")),
    )

    keys = {row.item_key for row in UpsertItem.query().where(UpsertItem.c.owner == "o").all()}
    assert keys == {"k", "k2"}
    assert _stored().expires_at == 10


def test_an_existing_record_cannot_take_a_policy(upsert_tables):
    record = UpsertItem(owner="o", item_key="k", expires_at=10)
    record.save()

    with pytest.raises(ValueError, match="already exists"):
        record.save(on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key")))


def test_an_unknown_field_is_rejected(upsert_tables):
    with pytest.raises(ValueError, match="not a field"):
        UpsertItem(owner="o", item_key="k").save(
            on_conflict=ConflictPolicy.do_nothing(target=("owner", "missing"))
        )


def test_a_partial_index_is_inferred_through_its_predicate(upsert_tables):
    """A field mapped to another column and a partial unique index, together.

    If either the field→column mapping or the target predicate were wrong,
    SQLite would refuse to infer the index and the insert would raise instead
    of being ignored.
    """
    backend = upsert_tables
    UpsertAlias.__backend__ = backend
    backend.executescript(DDL_ALIAS)

    dialect = backend.dialect
    predicate = IsNullPredicate(dialect, Column(dialect, "item_key"), is_not=True)

    first = UpsertAlias(owner_key="o", item_key="k", note="first")
    assert first.save() == 1

    duplicate = UpsertAlias(owner_key="o", item_key="k", note="second")
    affected = duplicate.save(
        on_conflict=ConflictPolicy.do_nothing(
            target=("owner_key", "item_key"), target_where=predicate
        )
    )

    assert affected == 0
    stored = UpsertAlias.query().where(UpsertAlias.c.owner_key == "o").one()
    assert stored is not None
    assert stored.note == "first"


def test_a_named_constraint_is_refused_on_sqlite(upsert_tables):
    with pytest.raises(UnsupportedFeatureError, match="named constraint"):
        UpsertItem(owner="o", item_key="k").save(
            on_conflict=ConflictPolicy.do_nothing(constraint="ux_upsert_items_owner_key")
        )


def test_the_outcome_property_is_read_only(upsert_tables):
    record = UpsertItem(owner="o", item_key="k", expires_at=10)
    record.save(on_conflict=ConflictPolicy.do_nothing(target=("owner", "item_key")))

    with pytest.raises(AttributeError):
        record.upsert_outcome = None
    assert record.upsert_outcome is not None


class _DialectWithoutSuggestion:
    name = "no-upsert-suggestion"


class _BackendWithoutSuggestion:
    dialect = _DialectWithoutSuggestion()


class _RefusingDialect:
    name = "refusing"


class _RefusingBackend:
    dialect = _RefusingDialect()


def test_a_dialect_without_the_decision_point_refuses_before_any_statement():
    policy = ConflictPolicy.do_nothing(target=("owner", "item_key"))

    with pytest.raises(UnsupportedFeatureError, match="no upsert suggestion"):
        UpsertItem._build_on_conflict_clause(policy, _BackendWithoutSuggestion(), bulk=False)


def test_a_refusing_dialect_names_its_reason():
    from rhosocial.activerecord.backend.suggestion.protocols import (
        UpsertSuggestionSupport,
    )

    class _Dialect(_RefusingDialect):
        def suggest_upsert(self, request: UpsertRequest) -> UpsertSuggestion:
            return UpsertSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                reason="this engine has no INSERT conflict clause",
            )

    assert isinstance(_Dialect(), UpsertSuggestionSupport)

    policy = ConflictPolicy.do_update(target=("owner", "item_key"), update_columns=("expires_at",))

    class _Backend:
        dialect = _Dialect()

    with pytest.raises(UnsupportedFeatureError, match="no INSERT conflict clause"):
        UpsertItem._build_on_conflict_clause(policy, _Backend(), bulk=False)
