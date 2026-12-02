"""Which vocabulary a capability group belongs to, read from where it is declared.

``RULE_IDS = ("GRP-06",)``

A group's name separates two vocabularies that answer the same question. The
generic dialect package holds the vocabulary every dialect shares, so a provider
declared there groups as ``generic:<group>``. An implementation package holds one
backend's own vocabulary, so a provider declared there groups as
``<backend>:<group>``. Nothing groups as ``core:<group>``: core owns the shared
vocabulary, and spelling its own groups with its own name would read as one more
backend among the others, which is the confusion the two prefixes exist to
prevent.

This is a ``baseline`` rule. The list below is measured, not assumed empty: a
provider whose module says one vocabulary and whose group says another is a
finding, and the list is where today's findings live. Adding to it fails, so the
only way this rule gets weaker is someone editing the list by hand.
"""
from __future__ import annotations

from typing import List, Tuple

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (
    resolve_dialect_class,
    snapshot_dialect,
)

RULE_IDS = ("GRP-06",)

#: The package every shared provider is declared under.
DIALECT_PACKAGE = "rhosocial.activerecord.backend.dialect"

#: The package every implementation provider is declared under.
IMPL_PACKAGE = "rhosocial.activerecord.backend.impl"

#: Measured violations, as ``(backend, declaring module, class, group, member)``.
#: Empty because none was found on either built-in dialect. It stays as a
#: constant rather than being deleted so that adding one is a new entry rather
#: than a new passing test.
SQLITE_NAMING_BASELINE: Tuple[str, ...] = ()

_TARGETS = ("sqlite", "dummy")


def _expected_prefix(module: str, target: str) -> str:
    """The prefix a provider declared in *module* must group under."""
    if module.startswith(DIALECT_PACKAGE):
        return "generic:"
    if module.startswith(IMPL_PACKAGE + "." + target + "."):
        return target + ":"
    # Anything else -- the base classes core composes, or a package this
    # repository does not own -- is not a dialect vocabulary at all.
    return "core:"


def _mismatches(target: str) -> List[Tuple[str, str, str, str, str]]:
    """Every (module, class, group, member) whose group contradicts its module.

    Read from the resolved surface rather than from the classes in the MRO: the
    surface is what a caller sees, so a class that never reaches a member cannot
    produce a mislabelled group. That also keeps this check honest about the
    difference between "declared somewhere" and "answers here".
    """
    dialect = resolve_dialect_class(target)()
    snapshot = snapshot_dialect(dialect, target)

    found = []
    seen = set()
    for group, members in snapshot.groups.items():
        for name, component in members.items():
            provider = component.provider
            if not provider or provider in seen:
                continue
            seen.add(provider)
            module, _, cls = provider.rpartition(".")
            expected = _expected_prefix(module, target)
            if not group.startswith(expected):
                found.append((target, module, cls, group, name))
    return found


def test_a_provider_groups_under_the_vocabulary_its_module_declares():
    """A generic provider groups as ``generic:``, a specific one as ``<b>:``.

    The direction that matters is the one that hides capability: a specific
    provider grouped as ``generic:`` would tell a caller that every dialect
    answers the question, and a generic provider grouped as ``<backend>:`` would
    tell them one backend owns what all of them share.
    """
    violations = []
    for target in _TARGETS:
        violations.extend(_mismatches(target))

    assert not violations, "group name contradicts the module declaring it: {0}".format(
        sorted(violations)
    )


def test_shared_vocabulary_is_never_grouped_under_core():
    """No group is spelled ``core:<group>``.

    Core's own name is not a vocabulary prefix: the shared vocabulary groups as
    ``generic:`` and every backend's own groups as ``<backend>:``. A ``core:``
    group reads as one more implementation, which is exactly what the generic
    prefix was introduced to stop.
    """
    spelled = []
    for target in _TARGETS:
        snapshot = snapshot_dialect(resolve_dialect_class(target)(), target)
        spelled.extend(sorted(g for g in snapshot.groups if g.startswith("core:")))

    assert not spelled, "dialects group vocabulary under core:: {0}".format(spelled)


def test_the_baseline_matches_what_the_surface_shows():
    """The baseline is the measured surface, so a stale entry fails.

    A baseline nobody re-measures is a list nobody trusts: it grows to include
    everything and asserts nothing. Comparing it against the live surface in both
    directions is what makes deleting it a deliberate act.
    """
    measured = set()
    for target in _TARGETS:
        measured.update(_mismatches(target))
    measured_pairs = {(m, c) for _, m, c, _, _ in measured}
    declared = set(SQLITE_NAMING_BASELINE)

    assert measured_pairs == declared, (
        "naming baseline and surface disagree:\n"
        "  only in the surface: {0}\n"
        "  only in the baseline: {1}"
    ).format(sorted(measured_pairs - declared), sorted(declared - measured_pairs))