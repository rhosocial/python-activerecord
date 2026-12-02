"""Group-level reporting must partition the shared groups, not re-derive them.

``RULE_IDS = ("RPT-01",)``

A diff between two dialects computes three sets: groups only the left has, groups
only the right has, and the groups both have. The third is the one readers act on,
and it is reported as two halves -- equal and different -- so a report never says
"here are the groups" without saying which of them disagree.

The claim is that those two halves are a *partition* of the shared set: every
shared group appears in exactly one half, and no half names a group the diff did
not compute. Both halves are properties computed from the difference list, so the
failure they guard against is a difference whose group key is not a shared group
-- an uncomputed key leaking into the report. That leak would make a report name a
group nobody compared, which reads as a comparison that never happened.

This is a ``baseline`` rule. The baseline is empty because the partition holds on
the pairs available here; keeping it lets a future leak be pinned deliberately
rather than discovered as a passing test.
"""
from __future__ import annotations

from typing import Tuple

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (
    diff_snapshots,
    resolve_dialect_class,
    snapshot_dialect,
)

RULE_IDS = ("RPT-01",)

#: Pairs of dialects the partition was measured on.
_PAIRS = (("sqlite", "dummy"), ("dummy", "sqlite"))

#: Differences whose group is not a shared group, measured. Empty.
SQLITE_REPORTING_BASELINE: Tuple[str, ...] = ()


def _diff(left: str, right: str):
    return diff_snapshots(
        snapshot_dialect(resolve_dialect_class(left)(), left),
        snapshot_dialect(resolve_dialect_class(right)(), right),
    )


def test_equal_and_different_partition_the_shared_groups():
    """Every shared group appears in exactly one half.

    Two properties, checked separately so a failure says which one broke: the
    halves are disjoint, and together they cover the shared set. A group in both
    halves would be reported as agreeing and disagreeing at once, and a group in
    neither would be computed and then dropped from the report.
    """
    for left, right in _PAIRS:
        result = _diff(left, right)

        overlap = set(result.equal_groups) & set(result.different_groups)
        assert not overlap, (
            "{0} vs {1}: groups reported as both equal and different: {2}".format(
                left, right, sorted(overlap)
            )
        )

        missing = set(result.shared_groups) - (
            set(result.equal_groups) | set(result.different_groups)
        )
        assert not missing, (
            "{0} vs {1}: shared groups in neither half: {2}".format(
                left, right, sorted(missing)
            )
        )


def test_a_half_never_names_a_group_the_diff_did_not_compute():
    """Neither half lists a key outside the shared set.

    ``equal_groups`` is derived by subtracting the different groups from the
    shared ones, so it cannot leak by construction. ``different_groups`` is read
    off the difference entries, so it can: a difference whose ``group`` is not a
    shared group makes the report name a group nobody compared. That is the half
    worth measuring, and the reason the rule exists.
    """
    leaked = []
    for left, right in _PAIRS:
        result = _diff(left, right)
        uncomputed = set(result.different_groups) - set(result.shared_groups)
        for group in sorted(uncomputed):
            leaked.append(f"{left} vs {right}: {group}")

    assert leaked == list(SQLITE_REPORTING_BASELINE), (
        "group-level reporting names groups the diff did not compute:\n"
        "  new leaks: {0}\n"
        "  stale baseline: {1}"
    ).format(
        sorted(set(leaked) - set(SQLITE_REPORTING_BASELINE)),
        sorted(set(SQLITE_REPORTING_BASELINE) - set(leaked)),
    )


def test_only_in_side_groups_are_not_reported_as_shared():
    """A group one dialect alone has is not also reported as shared.

    The two side sets and the shared set are computed from the same group
    listings, so a group appearing on both sides is a group that was listed under
    a different key than it was compared under. Reporting it as shared would tell
    a reader both dialects have it, which is the opposite of what was measured.
    """
    for left, right in _PAIRS:
        result = _diff(left, right)
        both = (set(result.only_in_left_groups) | set(result.only_in_right_groups)) & set(
            result.shared_groups
        )
        assert not both, "{0} vs {1}: groups both side-only and shared: {2}".format(
            left, right, sorted(both)
        )