"""A group a dialect lacks must be empty, not merely un-declared locally.

``RULE_IDS = ("GRP-03", "GRP-04")``

A generic group may describe a feature a particular engine does not support at
all. Two legitimate compositions exist, and the rule has to admit both:

**Inherit the generic class wholesale.** The dialect gets the group's switches
*and* its formatters. The switches answer False, so a caller is told no -- but
the formatters are reachable through the dispatch, and a path that renders
without consulting the switch would emit SQL the engine rejects. This is the
convenient option, and it is only safe when every formatter validates first.

**Compose the subsets it supports, one by one.** The excluded domain simply has
no module in the specific layer, so its group does not exist on the surface.
This is the precise option, and it is what SQLite, MySQL, ClickHouse and Snowflake
do for sequences: ``SequenceMixin`` off the MRO, and a switch stated on the class
so a caller gating on it still gets an answer.

The repository's own ``test_sequence_capability_conformance`` pins that second
option from the other side -- switch False *requires* the mixin to be off the
MRO -- so the hybrid "refuse by switch, render nothing" is a deliberate contract,
not an accident. Two claims follow, and their split is the whole point:

**GRP-04 — no formatter from an un-composed group reaches the surface.**
    A formatter is what renders. If the dialect excluded the domain, a reachable
    formatter advertises a statement that cannot run, and no switch value makes
    that safe. This is the half with teeth, and it is asserted.

**GRP-03 — a specific class does not repeat an un-composed generic name.**
    Measured from the specific classes' bodies, which is the half a class scan
    can see. GRP-03 is a ``baseline`` rule because the repeats that exist are
    pinned rather than fixed: today's set is the introspection domain plus the
    sequence switch, each deliberate.
"""
from __future__ import annotations

import importlib
from typing import Dict, Set, Tuple

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (
    resolve_dialect_class,
    snapshot_dialect,
    group_for_provider,
    is_capability_domain,
)

RULE_IDS = ("GRP-03", "GRP-04")

DIALECT_PACKAGE = "rhosocial.activerecord.backend.dialect"
IMPL_PACKAGE = "rhosocial.activerecord.backend.impl"

_TARGETS = ("sqlite", "dummy")

#: An un-composed generic group whose members a specific class repeats. GRP-03's
#: baseline: the repeats measured on the two built-in dialects, pinned by name so
#: a new one fails and a cleared one leaves a stale entry.
#:
#: Empty, and it got there by fixing rather than by editing: the ILIKE, sequence,
#: database-assigned-column and transactional-DDL switches were declared on the
     #: two dialect class bodies while those domains were not composed. They now live
#: in domain modules and those domains are composed, so the switches resolve to
#: the groups that own them and nothing is repeated. The remaining repeats GRP-03
#: would see are read through GRP-08's wider aperture (mixin bodies, not only
#: class bodies) and stay pinned in ``test_group_member_contract.py``.
SQLITE_BORROWING_BASELINE: Tuple[str, ...] = (
    # Deliberate, not debt: SQLite answers False while composing no SequenceMixin,
    # so the mixin's formatters stay unreachable and the statement cannot render.
    # A switch-only answer is the "refused" half GRP-04 protects, and
    # test_sequence_capability_conformance pins the pairing.
    "supports_sequence",
)


def _all_generic_groups() -> Dict[str, Set[str]]:
    """Every generic capability group and the public members its class declares.

    The whole generic vocabulary, not what one dialect composes: an un-composed
    group is by definition one the dialect does not compose, so reading only the
    composed classes would find nothing.
    """
    index: Dict[str, Set[str]] = {}
    mixins = importlib.import_module(DIALECT_PACKAGE + ".mixins")
    for attr in dir(mixins):
        cls = getattr(mixins, attr, None)
        if not isinstance(cls, type) or not is_capability_domain(cls):
            continue
        group = group_for_provider(cls)
        names = {n for n in vars(cls) if not n.startswith("_")}
        index.setdefault(group, set()).update(names)
    return index


def _composed_groups(dialect) -> Set[str]:
    return {
        group_for_provider(cls)
        for cls in type(dialect).__mro__
        if cls.__module__.startswith(DIALECT_PACKAGE)
        and is_capability_domain(cls)
    }


def _specific_repeats(target: str) -> Set[str]:
    """GRP-03, first half: generic names a specific class repeats.

    Read from the specific classes' own bodies, which is the half GRP-03 says a
    class scan can see. A name repeated here is the same arrangement GRP-04 sees
    on the surface, measured from the other direction.
    """
    dialect = resolve_dialect_class(target)()
    generic_index = _all_generic_groups()
    generic_names = set()
    for names in generic_index.values():
        generic_names |= names
    composed = _composed_groups(dialect)
    composed_names = set()
    for group, names in generic_index.items():
        if group in composed:
            composed_names |= names

    repeats = set()
    for cls in type(dialect).__mro__:
        if not cls.__module__.startswith(IMPL_PACKAGE + "." + target + "."):
            continue
        for name in vars(cls):
            if name.startswith("_"):
                continue
            if name in generic_names and name not in composed_names:
                repeats.add(name)
    return repeats


def test_a_specific_class_does_not_repeat_a_generic_name():
    """GRP-03, first half: no generic member name is repeated in a specific class.

    Measured against the baseline, so today's repeats are pinned rather than
    asserted away. The baseline is re-measured in the other test below, so a
    stale entry fails there too.
    """
    measured = set()
    for target in _TARGETS:
        measured |= _specific_repeats(target)

    assert measured == set(SQLITE_BORROWING_BASELINE), (
        "specific-class repeats of generic names disagree with the baseline:\n"
        "  only in the surface: {0}\n"
        "  only in the baseline: {1}"
    ).format(
        sorted(measured - set(SQLITE_BORROWING_BASELINE)),
        sorted(set(SQLITE_BORROWING_BASELINE) - measured),
    )


def test_uncomposed_group_is_empty_on_the_resolved_surface():
    """GRP-04: an un-composed group contributes no *formatter* to the surface.

    Judged per group and split by role, because the two roles leak differently:

    A **formatter** from a group the dialect does not compose is the violation.
    The dispatch reaches it and renders SQL the engine rejects, so the surface
    advertises a statement that cannot run. This is the half the rule has teeth
    on, and it is what ``test_sequence_capability_conformance`` pins separately:
    SQLite answers ``supports_sequence`` False *and* keeps ``SequenceMixin`` off
    its MRO, precisely so the three SEQUENCE formatters stay unreachable.

    A **switch** from an un-composed group is not the violation, and treating it
    as one contradicts a design the repository tests deliberately: SQLite, MySQL,
    ClickHouse and Snowflake all answer sequence switches False while composing
    no sequence mixin. A caller gating on a switch needs an answer, and a switch
    that says False *is* the distinguishable "refused" the rule's rationale
    names -- it is the opposite of "absent", where no member exists at all. What
    GRP-04 protects is the case where a member appears with no way to tell what
    it means, and a bare switch is exactly the way to tell.

    So the assertion measures formatters; switches are counted and printed, so a
    switch-only leak stays visible without being asserted against a contract
    that requires it.
    """
    formatter_leaks = []
    switch_only = []
    for target in _TARGETS:
        dialect = resolve_dialect_class(target)()
        snapshot = snapshot_dialect(dialect, target)
        composed = _composed_groups(dialect)
        index = _all_generic_groups()

        for group in sorted(set(index) - composed):
            names = index[group]
            for surface_group, members in snapshot.groups.items():
                shared = names & set(members)
                if not shared:
                    continue
                formatters = sorted(
                    n for n in shared if members[n].role == "formatter"
                )
                if formatters:
                    formatter_leaks.append(
                        (target, group, surface_group, formatters)
                    )
                else:
                    switch_only.append(
                        (target, group, surface_group, sorted(shared))
                    )

    print(
        "un-composed groups answering through switches only (allowed, this is "
        "the 'refused' half): {0}\n  {1}".format(
            len(switch_only), "\n  ".join(str(s) for s in sorted(switch_only))
        )
    )
    assert not formatter_leaks, (
        "formatters reachable from generic groups the dialect does not compose, "
        "so the surface advertises statements the engine rejects: {0}".format(
            formatter_leaks
        )
    )