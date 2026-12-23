# tests/rhosocial/activerecord_test/feature/backend/core/test_introspection_protocol_split.py
"""Guard the four-family split of the introspection protocol surface.

The single ``IntrospectionSupport`` protocol was split into four families so a
dialect can answer one question -- declarations, behaviour, data, retained text
-- without claiming the others. This test pins the split itself:

* each family declares exactly its members, in order;
* the sync mixin of each family declares the same members;
* the composition-only aggregate declares none and inherits the four;
* no async twin exists -- introspection asks what a dialect can report, which is
  a dialect fact, not a call shape, so a sync/async split has nothing to divide;
* the old single-name and ``supports_partition_info`` are gone from ``src``
  and from ``docs``, and so are the deleted ``list_partitions`` and
  ``TriggerState`` -- the docs are the half of the surface a source-only scan
  misses, so each tree gets its own case-sensitive check.

An earlier revision of this file asserted that each family had an async twin
declaring the same members. That was the connection layer's split leaking into
the dialect layer: every one of the 46 ``Async*`` methods was a plain ``def``
with not one ``async def`` among them, so the twin divided nothing and existed
only so the sync stem and its twin would pair. The assertion was wrong and the
classes it protected were deleted; the rule now asserts their absence so a
reintroduction fails here.
"""

import re
from pathlib import Path

import pytest

from rhosocial.activerecord.backend.dialect import mixins, protocols

pytestmark = [pytest.mark.feature, pytest.mark.backend]


STRUCTURE_MEMBERS = [
    # Capability detection
    "supports_structure",
    "supports_database_info",
    "supports_table_introspection",
    "supports_column_introspection",
    "supports_index_introspection",
    "supports_foreign_key_introspection",
    "supports_view_introspection",
    "supports_trigger_introspection",
    "supports_extensions",
    "supports_table_storage_introspection",
    # Validation
    "validate_structure_gate",
    "validate_database_info_support",
    "validate_table_introspection_support",
    "validate_column_introspection_support",
    "validate_index_introspection_support",
    "validate_foreign_key_introspection_support",
    "validate_view_introspection_support",
    "validate_trigger_introspection_support",
    # Query formatting
    "format_database_info_query_statement",
    "format_table_list_query_statement",
    "format_table_info_query_statement",
    "format_column_info_query_statement",
    "format_index_info_query_statement",
    "format_foreign_key_query_statement",
    "format_view_list_query_statement",
    "format_view_info_query_statement",
    "format_trigger_list_query_statement",
    "format_trigger_info_query_statement",
]

OPERATIONAL_STATS_MEMBERS = [
    # Capability detection
    "supports_operational_stats",
    "supports_runtime_stats",
    "supports_index_stats",
    "supports_table_stats",
    "supports_unused_indexes_detection",
    "supports_object_dependencies",
    # Validation
    "validate_operational_stats_gate",
    # Query formatting
    "format_unused_indexes_query_statement",
    "format_table_usage_stats_query_statement",
    "format_runtime_metrics_query_statement",
    "format_index_usage_stats_query_statement",
    "format_object_dependency_query_statement",
]

DATA_PROFILE_MEMBERS = [
    # Capability detection
    "supports_data_profile",
    "supports_column_data_profile",
    "supports_column_value_sample",
    "supports_join_coverage",
    # Validation
    "validate_data_profile_gate",
    # Query formatting
    "format_column_data_profile_query_statement",
    "format_column_value_sample_query_statement",
    "format_join_coverage_query_statement",
]

DDL_EXTRACTION_MEMBERS = [
    # Capability detection
    "supports_ddl_extraction",
    "supports_ddl_extraction_native",
    # Validation
    "validate_ddl_extraction_gate",
    # Query formatting
    "format_ddl_statement_query_statement",
]

# family -> (sync protocol, async protocol, sync mixin, async mixin, members)
FAMILIES = [
    (
        "StructureIntrospectionSupport",
        "StructureIntrospectionMixin",
        STRUCTURE_MEMBERS,
    ),
    (
        "OperationalStatsIntrospectionSupport",
        "OperationalStatsIntrospectionMixin",
        OPERATIONAL_STATS_MEMBERS,
    ),
    (
        "DataProfileIntrospectionSupport",
        "DataProfileIntrospectionMixin",
        DATA_PROFILE_MEMBERS,
    ),
    (
        "DdlExtractionIntrospectionSupport",
        "DdlExtractionIntrospectionMixin",
        DDL_EXTRACTION_MEMBERS,
    ),
]


def _own_members(cls: type) -> list:
    """Public members declared on *cls* itself, in declaration order."""
    out = []
    for name, value in cls.__dict__.items():
        if name.startswith("_"):
            continue
        if callable(value) or isinstance(value, (property, classmethod, staticmethod)):
            out.append(name)
    return out


@pytest.mark.parametrize("proto,mixin,members", FAMILIES)
def test_family_protocols_declare_exactly_their_members(proto, mixin, members):
    """Each family protocol declares its members, in order, and nothing else."""
    assert _own_members(getattr(protocols, proto)) == members


@pytest.mark.parametrize("proto,mixin,members", FAMILIES)
def test_each_mixin_matches_its_protocol(proto, mixin, members):
    """The mixin of a family declares exactly the protocol's member list."""
    assert _own_members(getattr(mixins, mixin)) == members


ASYNC_STEMS = (
    "AsyncStructureIntrospectionSupport",
    "AsyncOperationalStatsIntrospectionSupport",
    "AsyncDataProfileIntrospectionSupport",
    "AsyncDdlExtractionIntrospectionSupport",
    "AsyncStructureIntrospectionMixin",
    "AsyncOperationalStatsIntrospectionMixin",
    "AsyncDataProfileIntrospectionMixin",
    "AsyncDdlExtractionIntrospectionMixin",
    "AsyncIntrospectionMixin",
    "AsyncIntrospectionSupport",
)


def test_no_async_twin_survives():
    """Introspection has no sync/async split to divide a dialect by call shape.

    Each family's 46 introspection questions ask what a dialect can report, which
    is a fact about the dialect rather than about how it is called. An earlier
    revision kept an ``Async*`` twin of every family so the stems would pair, and
    every one of the twin's methods was a plain ``def``; the twin divided nothing.
    Reintroducing one fails here rather than re-splitting the layer.
    """
    for name in ASYNC_STEMS:
        assert not hasattr(protocols, name), f"{name} was reintroduced"
        assert not hasattr(mixins, name), f"{name} was reintroduced"


def test_container_protocol_matches_its_mixin():
    """The umbrella switch lives in a same-stem container pair, not a family."""
    members = ["supports_introspection"]
    assert _own_members(protocols.IntrospectionContainerSupport) == members
    assert _own_members(mixins.IntrospectionContainerMixin) == members


def test_aggregators_declare_no_members_and_compose_the_container_and_four():
    """``IntrospectionMixin`` is composition-only."""
    assert _own_members(mixins.IntrospectionMixin) == []

    assert mixins.IntrospectionMixin.__bases__ == (
        mixins.IntrospectionContainerMixin,
        mixins.StructureIntrospectionMixin,
        mixins.OperationalStatsIntrospectionMixin,
        mixins.DataProfileIntrospectionMixin,
        mixins.DdlExtractionIntrospectionMixin,
    )


def test_the_old_single_name_is_not_exported():
    """The split replaced the single name; it must not survive as an alias."""
    assert not hasattr(protocols, "IntrospectionSupport")
    assert not hasattr(protocols, "AsyncIntrospectionSupport")

    from rhosocial.activerecord.backend import dialect

    assert not hasattr(dialect, "IntrospectionSupport")


def test_the_unproduced_trigger_state_is_gone():
    """``TriggerState`` had no producer or consumer anywhere; it is removed."""
    import rhosocial.activerecord.backend.introspection as introspection
    from rhosocial.activerecord.backend.introspection import types as introspection_types

    assert not hasattr(introspection_types, "TriggerState")
    assert not hasattr(introspection, "TriggerState")


# A pattern may carry line-level allowance markers. The migration note that
# records a removal names the removed API in the same sentence as "removed"
# (English) or "移除" (Chinese); a stale usage would not. Every other hit fails.
LEGACY_PATTERNS = {
    "IntrospectionSupport": (re.compile(r"\bIntrospectionSupport\b"), ()),
    "supports_partition_info": (re.compile(r"\bsupports_partition_info\b"), ()),
    "list_partitions": (re.compile(r"\blist_partitions\b"), ("removed", "移除")),
    "TriggerState": (re.compile(r"\bTriggerState\b"), ()),
}


def _legacy_offenders(root: Path, suffixes: set) -> list:
    """Scan *root* case-sensitively and report every hit as ``file:line: name``."""
    offenders = []
    for path in root.rglob("*"):
        if path.suffix not in suffixes or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for label, (pattern, allowed_markers) in LEGACY_PATTERNS.items():
                if not pattern.search(line):
                    continue
                if any(marker in line for marker in allowed_markers):
                    continue
                offenders.append(f"{path.relative_to(root)}:{line_number}: {label}")
    return offenders


def test_legacy_names_are_absent_from_src():
    """Neither the old protocol name nor the removed switches survive.

    The surviving partition switch is
    ``supports_partition_metadata_introspection`` in ``ddl/partition.py``.
    """
    root = Path(__file__).resolve().parents[6] / "src"
    offenders = _legacy_offenders(root, {".py", ".md"})

    assert not offenders, "legacy introspection names remain in src:\n" + "\n".join(
        f"  - {o}" for o in offenders
    )


def test_legacy_names_are_absent_from_docs():
    """The docs must not import or call the names the split deleted.

    A source-only scan cannot see a stale sample, and a sample is what readers
    copy. The scan is case-sensitive and names the offending line. A line that
    records a removal (the migration note says the name "was removed" or
    "已被移除") is the one allowed historical mention.
    """
    root = Path(__file__).resolve().parents[6] / "docs"
    offenders = _legacy_offenders(root, {".md"})

    assert not offenders, "legacy introspection names remain in docs:\n" + "\n".join(
        f"  - {o}" for o in offenders
    )
