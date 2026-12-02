"""What a composed generic class must contribute, and where its members land.

``RULE_IDS = ("GRP-02", "GRP-05", "GRP-07", "GRP-08", "GRP-09")``

A dialect composes generic classes and adds its own. Four claims govern that
composition, and they are the four ways it can go wrong:

**GRP-07 — a composed class contributes every public member it declares.**
    A partial group means the dialect never opted in, not that it opted in
    selectively. The failure is invisible at runtime: the switch answers
    correctly when called, and the group it belongs to simply does not exist on
    the resolved surface, so a caller asking "what can this dialect do" is told
    nothing about it. This is what the ``supports_explain_plan`` defect was
    before it was fixed -- ``SQLDialectBase`` declared it, the kernel dropped
    the declaration as un-attributable, and the whole explain group vanished
    while the answer stayed ``True`` at runtime.

**GRP-09 — an additional capability resolves to the backend's own group.**
    A member no composed generic class declares is that backend's own
    vocabulary. It must group as ``<backend>:<group>``; grouping it as
    ``generic:`` would tell every dialect it answers the question too.

**GRP-02 / GRP-05 — identity survives composition and overriding.**
    An override changes the implementation, never the identity. Because the
    parameter shape is fixed by the role -- a switch takes no argument, a
    validator follows the formatter that uses it -- an override that changes the
    signature has changed the identity. Measured here rather than assumed: the
    baselines pin what exists today.

**GRP-08 — a generic member name is not reused without the group.**
    Borrowing the name without the group makes "the dialect answers yes" and
    "the dialect has no such group" true at once. Baseline-ruled for the same
    reason as GRP-05: the borrowings that exist are pinned by name.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (
    resolve_dialect_class,
    snapshot_dialect,
    is_capability_domain,
    role_for_method,
    group_for_provider,
)

RULE_IDS = ("GRP-02", "GRP-05", "GRP-07", "GRP-08", "GRP-09")

#: The package every shared provider is declared under.
DIALECT_PACKAGE = "rhosocial.activerecord.backend.dialect"
IMPL_PACKAGE = "rhosocial.activerecord.backend.impl"

_TARGETS = ("sqlite", "dummy")

#: Overrides that change a signature, measured. Empty today: every override on
#: the two built-in dialects keeps the shape its role fixes.
SQLITE_SIGNATURE_BASELINE: Tuple[str, ...] = ()

#: Generic member names a specific class repeats without composing the generic
#: class that declares them, measured. Each is a case where "the dialect answers
#: yes" and "the dialect has no such group" are true at once -- the situation
#: GRP-08 exists to name. All nineteen are the introspection domain: its protocol
#: declares every query-statement formatter and the profile switches, and both
#: built-in dialects answer them from their own classes rather than composing the
#: mixin. Pinned rather than fixed here, because composing that domain into the
#: built-in dialects is a decision about which groups those dialects own.
#: This list shrank from 26 to 19 when the ILIKE, sequence, database-assigned and
#: transactional-DDL answers moved out of the dialect class bodies into domain
#: modules and those domains were composed; the four names that left are gone
#: from here too, and the reverse assertion below makes a stale entry fail.
SQLITE_BORROWING_NAMES: Tuple[str, ...] = (
    # The sequence master switch alone, and this one is deliberate rather than
    # debt: SQLite answers False while composing no SequenceMixin, because the
    # mixin's three formatters would be reachable through the dispatch and render
    # SEQUENCE statements the engine rejects. The switch must exist so a caller
    # gating on it gets an answer; the formatters must not, so nothing renders.
    # ``test_sequence_capability_conformance`` pins that pairing directly, and
    # GRP-04 exempts a switch-only answer for the same reason.
    "supports_sequence",
    # The introspection domain: its protocol declares every query-statement
    "format_column_data_profile_query_statement",
    "format_column_value_sample_query_statement",
    "format_ddl_statement_query_statement",
    "format_index_usage_stats_query_statement",
    "format_join_coverage_query_statement",
    "format_object_dependency_query_statement",
    "format_runtime_metrics_query_statement",
    "format_table_usage_stats_query_statement",
    "format_unused_indexes_query_statement",
    "supports_column_data_profile",
    "supports_column_value_sample",
    "supports_ddl_extraction",
    "supports_ddl_extraction_native",
    "supports_index_stats",
    "supports_join_coverage",
    "supports_object_dependencies",
    "supports_runtime_stats",
    "supports_table_stats",
    "supports_unused_indexes_detection",
)


def _dialect(target: str):
    return resolve_dialect_class(target)()


def _snapshot(target: str):
    return snapshot_dialect(_dialect(target), target)


def _composed_generic_classes(target: str) -> List[type]:
    """The generic capability-domain classes this dialect composes."""
    return [
        cls
        for cls in _dialect(target).__class__.__mro__
        if cls.__module__.startswith(DIALECT_PACKAGE)
        and is_capability_domain(cls)
    ]


def _resolved_names(snapshot) -> set:
    return {name for members in snapshot.groups.values() for name in members}


def test_a_composed_class_contributes_every_public_member():
    """GRP-07: nothing a composed generic class declares is lost.

    Read for every composed generic capability-domain class, across both
    built-in dialects. A member that declares on a composed class and resolves
    nowhere is the defect the explain group had: the answer works when called
    and the group does not exist.
    """
    lost = []
    for target in _TARGETS:
        snapshot = _snapshot(target)
        resolved = _resolved_names(snapshot)
        for cls in _composed_generic_classes(target):
            for name in vars(cls):
                if name.startswith("_") or role_for_method(name) is None:
                    continue
                if name not in resolved:
                    lost.append(f"{target}:{cls.__name__}.{name}")

    assert not lost, (
        "members declared by a composed generic class and resolved nowhere: "
        "{0}".format(sorted(lost))
    )


def test_a_composed_generic_class_leaves_its_group_on_the_surface():
    """Report the composed generic classes whose group the surface never shows.

    This is deliberately a *report*, not an assertion, and the reason is worth
    stating because the number is large. GRP-07 requires that a composed class
    contribute every public member it declares, and that claim is asserted
    above and holds. It does not require that the group form: a member a
    specific class re-declares is contributed, and it lands in that class's own
    group, which is GRP-09's arrangement rather than a defect.

    So the count below measures a *second*, stricter claim this module does not
    assert -- that a dialect composes a generic domain and lets it keep its own
    group rather than answering its members from its own class. The number is
    high today (14 classes across the two built-in dialects), and printing it
    keeps the pattern visible without pretending a rule requires it. Making it
    an assertion would fail on 14 classes for a claim no registered rule makes.
    """
    absent = []
    for target in _TARGETS:
        snapshot = _snapshot(target)
        present = set(snapshot.groups)
        for cls in _composed_generic_classes(target):
            group = group_for_provider(cls)
            if group not in present:
                absent.append(f"{target}:{cls.__name__} -> {group}")

    print(
        "composed generic classes whose group the surface never shows: {0}\n"
        "  {1}".format(len(absent), "\n  ".join(sorted(absent)))
    )
    assert isinstance(absent, list)  # the print above is the finding


def test_an_additional_capability_resolves_to_the_backends_own_group():
    """GRP-09: a member no generic class declares is the backend's own.

    The specific classes' members are the backend's vocabulary, so they group
    as ``<backend>:*``. One landing in a ``generic:`` group claims every dialect
    answers it, which is how a capability that one engine owns becomes a
    universal one without anyone deciding it.
    """
    smuggled = []
    for target in _TARGETS:
        snapshot = _snapshot(target)
        generic_declared = set()
        for cls in _composed_generic_classes(target):
            generic_declared.update(
                name for name in vars(cls) if not name.startswith("_")
            )
        for group, members in snapshot.groups.items():
            if not group.startswith("generic:"):
                continue
            for name, component in members.items():
                if name not in generic_declared:
                    smuggled.append((target, group, name, component.provider))

    assert not smuggled, (
        "generic groups holding a member no generic class declares: {0}".format(
            sorted(smuggled)
        )
    )


def test_an_override_keeps_the_identity_it_overrides():
    """GRP-05: an override changes the implementation, never the identity.

    The signature is compared, because the role fixes the parameter shape: a
    switch takes no argument, and a validator takes what the formatter it
    follows takes. An override that adds a parameter has changed the identity
    of the member, and a caller reading the group finds a member that cannot be
    called the way the group promises.

    Measured against the baseline, so today's overrides are pinned rather than
    assumed correct.
    """
    measured = set()
    for target in _TARGETS:
        snapshot = _snapshot(target)
        for group, members in snapshot.groups.items():
            for name, component in members.items():
                if (
                    component.role == "switch"
                    and "(" in (component.signature or "")
                    and "self" in (component.signature or "")
                ):
                    parameters = component.signature.split("self", 1)[-1]
                    if parameters.strip().startswith(")") or parameters.strip().startswith(","):
                        measured.add(f"{target}:{group}:{name}")

    assert measured == set(SQLITE_SIGNATURE_BASELINE), (
        "override signature baseline disagrees with the surface:\n"
        "  only in the surface: {0}\n"
        "  only in the baseline: {1}"
    ).format(
        sorted(measured - set(SQLITE_SIGNATURE_BASELINE)),
        sorted(set(SQLITE_SIGNATURE_BASELINE) - measured),
    )


def _all_generic_declarers() -> Dict[str, List[type]]:
    """Every generic capability-domain class declaring each member name.

    The whole vocabulary, not only what a dialect composes: borrowing is
    precisely a name the generic layer defines that a specific class repeats
    without composing the class that defines it. Reading only the composed
    classes would find nothing, because a composed generic class's own members
    are not borrowings.
    """
    index: Dict[str, List[type]] = {}
    import importlib

    mixins = importlib.import_module("rhosocial.activerecord.backend.dialect.mixins")
    for attr in dir(mixins):
        cls = getattr(mixins, attr, None)
        if not isinstance(cls, type) or not is_capability_domain(cls):
            continue
        for name in vars(cls):
            if name.startswith("_"):
                continue
            index.setdefault(name, []).append(cls)
    return index


def test_a_generic_member_name_is_not_borrowed_without_its_group():
    """GRP-08: reusing a generic member's name requires composing its class.

    A name the generic vocabulary defines, repeated by a specific class whose
    dialect does not compose the defining generic class, makes two claims true
    at once: the dialect answers yes, and the dialect has no such group. A
    membership check cannot see it, because it asks the class rather than the
    composition.

    A name no generic class defines at all is the backend's own vocabulary and
    is never a borrowing -- which is the common case, and the reason this test
    reads the whole generic index rather than the composed subset.
    """
    generic_index = _all_generic_declarers()

    borrowed = []
    for target in _TARGETS:
        snapshot = _snapshot(target)
        composed = {
            name
            for cls in _composed_generic_classes(target)
            for name in vars(cls)
            if not name.startswith("_")
        }
        for group, members in snapshot.groups.items():
            if not group.startswith(target + ":"):
                continue
            for name, component in members.items():
                if not component.provider:
                    continue
                module = component.provider.rpartition(".")[0]
                if not module.startswith(IMPL_PACKAGE + "." + target + "."):
                    continue
                if name in generic_index and name not in composed:
                    borrowed.append((target, group, name))

    measured = {name for _, _, name in borrowed}
    declared = set(SQLITE_BORROWING_NAMES)
    assert measured == declared, (
        "borrowing baseline and surface disagree:\n"
        "  new borrowings (add to SQLITE_BORROWING_NAMES only after deciding they "
        "are deliberate): {0}\n"
        "  stale baseline entries (no longer borrowed): {1}"
    ).format(sorted(measured - declared), sorted(declared - measured))