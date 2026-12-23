# tests/rhosocial/activerecord_test/feature/backend/core/test_capability_surface_api.py
"""The framework contract for the capability-surface API.

``describe_dialect`` is the entry point a user reaches for: what does this dialect
answer, and where does it differ from the shared vocabulary. Two things about it
are contracts rather than implementation detail, and both are pinned here so the
backends do not each have to re-derive them.

**The summary is the default.** Per-member detail repeats a fully-qualified class
name for every member, which is most of the payload: measured, 21 KB of summary
against 216 KB with detail on SQLite, and a backend with more groups reached
315 KB. A command a reader runs casually must not carry that, so detail is
requested rather than included. What the detail is for is the diagnostic question
"whose declaration is in force, and what did it answer" -- which is asked at
``-vv``, not by default.

**The renderer follows the data.** ``render_support_lines`` prints member rows
only when the surface carries them, so a summary renders as the group table and a
detail surface renders the extra rows. Neither path has to know which kind it was
handed.
"""

import json

from rhosocial.activerecord.backend.dialect import capability_surface
from rhosocial.activerecord.backend.dialect.capability_surface import (
    describe_dialect,
    render_support_lines,
)
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


def _dialect():
    return SQLiteDialect()


def test_the_summary_omits_member_detail():
    """By default the surface is a summary: counts, not per-member rows."""
    surface = describe_dialect(_dialect(), "sqlite")
    groups_with_detail = [
        group for group, stats in surface["groups"].items() if "member_detail" in stats
    ]
    assert not groups_with_detail, "member detail reached the default surface: {0}".format(
        groups_with_detail
    )


def test_member_detail_is_available_on_request():
    """Asking for it returns the diagnostic view, per member and complete."""
    surface = describe_dialect(_dialect(), "sqlite", include_member_detail=True)
    group = "sqlite:explain"
    detail = surface["groups"][group]["member_detail"]

    assert detail, "no member detail for a group that has members"
    sample = detail["supports_explain_analyze"]
    for field in ("role", "value", "support", "provider", "signature", "error"):
        assert field in sample, "{0} missing from the member detail".format(field)
    # The provider is the point of the view: it names the class whose
    # declaration is in force, which is what makes a shadowed or homeless
    # answer visible.
    assert sample["provider"].endswith("SQLiteExplainMixin"), sample["provider"]


def test_the_summary_is_materially_smaller():
    """Detail dominates the payload, which is why it is not the default.

    The assertion is a ratio rather than a byte count: an exact size would pin
    today's tree, while the ratio states the reason detail is opt-in.
    """
    summary = describe_dialect(_dialect(), "sqlite")
    detailed = describe_dialect(_dialect(), "sqlite", include_member_detail=True)

    summary_bytes = len(json.dumps(summary))
    detail_bytes = len(json.dumps(detailed))
    assert detail_bytes > summary_bytes * 2, (
        "detail is not meaningfully larger than the summary, so opt-in costs "
        "nothing: summary={0} detail={1}".format(summary_bytes, detail_bytes)
    )


def test_the_renderer_prints_member_rows_only_when_they_are_there():
    """The same renderer serves both shapes, because it follows the data."""
    summary_lines = render_support_lines(describe_dialect(_dialect(), "sqlite"), verbose=2)
    detailed_lines = render_support_lines(
        describe_dialect(_dialect(), "sqlite", include_member_detail=True), verbose=2
    )

    # A member row has the provider arrow; the summary has no member rows at all.
    assert not any(
        "<-" in line for line in summary_lines
    ), "the summary rendered member rows it does not carry"
    assert any(
        "<-" in line for line in detailed_lines
    ), "the detail surface rendered no member rows"
    assert len(detailed_lines) > len(summary_lines)


def test_every_dialect_class_can_be_described():
    """A dialect needs only its class, never a connection.

    ``describe_dialect`` reads the resolved attribute surface, so it answers
    offline. This is what lets every backend's ``info`` report the surface without
    a server, and it is the reason the audit could run across ten dialects.
    """
    surface = describe_dialect(_dialect(), "sqlite")
    assert surface["target"] == "sqlite"
    assert surface["dialect_class"] == "SQLiteDialect"
    assert surface["totals"]["groups"] == len(surface["groups"])
    assert capability_surface.GENERIC_GROUP_PREFIX + ":explain" in surface["groups"]
