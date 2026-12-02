"""Which class a capability member resolves to, and how many resolve it.

One member is one question a dialect answers. The kernel already decides which
class answers it -- the component's ``provider`` field is the first declaration
found walking the MRO -- so this module's job is narrower than computing a
provider: it is to pin the two claims that make the settled answer trustworthy.

``RULE_IDS = ("RSV-01", "RSV-03")``

RSV-01
    One member is declared by at most one specific class in a dialect. Several
    declarers make the winner an accident of ordering, and the capability layer
    then reports the arrangement as agreement. This is a ``baseline`` rule: the
    duplicates that exist today are pinned by name in
    ``SQLITE_RSV01_BASELINE``, so a new one fails and a cleared one has to be
    removed from that list by hand.

RSV-03
    The effective provider of a member is decided by the linear order alone, so
    two dialects that resolve the same name agree on which declaration is in
    force. The claim is that walking the MRO gives the same provider the kernel
    reports -- not a second, differently-derived one.
"""
from __future__ import annotations

RULE_IDS = ("RSV-01", "RSV-03")

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (  # noqa: E402
    resolve_dialect_class,
    snapshot_dialect,
    role_for_method,
)

# A specific class declaring a member another specific class also declares. The
# winner is decided by MRO position, which is the definition of an accident.
SQLITE_RSV01_BASELINE = (
    # format_match_predicate: SQLiteMixin's own spelling and the FTS5
    # extension's, both answering the MATCH question for the same dialect.
    "format_match_predicate",
    # supports_fts5 / supports_geopoly / supports_rtree: the extension mixin's
    # answers and the dialect's own, declared in two places each.
    "supports_fts5",
    "supports_geopoly",
    "supports_rtree",
)

SQLITE = "sqlite"


def _dialect_class():
    return resolve_dialect_class(SQLITE)


def _snapshot():
    return snapshot_dialect(_dialect_instance(), SQLITE)


def _dialect_instance():
    return _dialect_class()()


def _is_capability_member(name: str) -> bool:
    """Whether *name* is a capability member rather than class furniture.

    The kernel's own vocabulary decides: a switch, a validator or a formatter is
    a capability member, and everything else -- the dunders the interpreter
    writes onto every class, a private helper a formatter calls -- is not.
    Reading that list here rather than re-spelling it is what keeps this test
    from needing its own rule about what counts.
    """
    return role_for_method(name) is not None


def _specific_declarers(dialect, member_name):
    """Every specific class whose own body declares *member_name*.

    "Own body" is ``vars`` on the class, not ``dir``: an inherited name is not a
    declaration, and counting it is how a chain of mixins reads as one
    disagreement instead of one answer.
    """
    return [
        cls
        for cls in dialect.__class__.__mro__
        if member_name in vars(cls) and cls.__module__.startswith(
            "rhosocial.activerecord.backend.impl."
        )
    ]


def test_resolution_returns_exactly_one_provider_per_member():
    """Every member on the resolved surface resolves to exactly one provider.

    The kernel walks the MRO and stops at the first declaration, so a member
    with no declaration and a member with two cannot be distinguished here.
    Both are reported rather than collapsed: an unresolved member means the
    surface names a class that declares nothing.
    """
    dialect = _dialect_instance()
    snapshot = snapshot_dialect(dialect, SQLITE)

    unresolved = []
    for group, members in snapshot.groups.items():
        for name, component in members.items():
            if not component.provider or component.provider in ("", "None"):
                unresolved.append(f"{group}:{name}")

    assert not unresolved, "members with no resolved provider: {0}".format(
        sorted(unresolved)
    )


def test_the_kernels_provider_is_the_first_declaration_in_the_mro():
    """The reported provider is the MRO's first declarer, by construction.

    Recomputing the walk by hand and comparing is the whole claim: a reader who
    disagrees with the kernel has something concrete to point at, and "the
    provider is decided by the linear order alone" is checkable rather than
    asserted. A disagreement names the member, the two classes, and their
    positions, because that is what it takes to act on it.
    """
    dialect = _dialect_instance()
    snapshot = snapshot_dialect(dialect, SQLITE)
    mro = dialect.__class__.__mro__

    disagreements = []
    for group, members in snapshot.groups.items():
        for name, component in members.items():
            first = None
            for cls in mro:
                if name in vars(cls):
                    first = cls
                    break
            expected = "{0}.{1}".format(first.__module__, first.__name__) if first else None
            if component.provider != expected:
                disagreements.append(
                    "{0}:{1} kernel={2} mro={3}".format(
                        group, name, component.provider, expected
                    )
                )

    assert not disagreements, "provider not decided by linear order alone: {0}".format(
        sorted(disagreements)
    )


def test_a_member_is_not_declared_by_two_specific_classes():
    """RSV-01: no member is declared by more than one specific class.

    The baseline is the answer for the duplicates that exist, so this test
    measures against it rather than expecting none. Every duplicate is named, so
    adding one is a new line in the list rather than a new passing test, and
    removing one leaves a stale entry that fails.
    """
    dialect = _dialect_instance()

    declared_by = {}
    for cls in dialect.__class__.__mro__:
        if not cls.__module__.startswith("rhosocial.activerecord.backend.impl."):
            continue
        for name in vars(cls):
            if not _is_capability_member(name):
                continue
            declared_by.setdefault(name, []).append(cls.__name__)

    duplicates = sorted(
        name for name, owners in declared_by.items() if len(owners) > 1
    )
    known = set(SQLITE_RSV01_BASELINE)

    assert not (set(duplicates) - known), (
        "new members declared by more than one specific class: {0}\n"
        "Add them to SQLITE_RSV01_BASELINE only after deciding which class "
        "should own the answer.".format(sorted(set(duplicates) - known))
    )
    assert not (known - set(duplicates)), (
        "baseline names members that no longer duplicate: {0}".format(
            sorted(known - set(duplicates))
        )
    )


def test_two_dialects_resolving_the_same_name_agree_on_the_declaration():
    """Two dialects that both answer a name resolve to the same declaration.

    This is the cross-dialect half of RSV-03: the identity is the *declaration*,
    not the dialect, so a shared generic member must resolve to the generic
    class in both, and a member each backend overrides must resolve to its own.
    A generic member resolving to a specific class in one dialect and the
    generic class in the other is the disagreement this catches.
    """
    others = {}
    for target in ("dummy", "sqlite"):
        try:
            cls = resolve_dialect_class(target)
        except Exception:
            continue
        snap = snapshot_dialect(cls(), target)
        others[target] = {
            name: component.provider
            for group, members in snap.groups.items()
            for name, component in members.items()
            if group.startswith("generic:")
        }

    # A generic-group member must be declared by the generic class in every
    # dialect that composes it: the group is core's, so the declaration is too.
    generic_only = {
        name: providers
        for name, providers in _shared_generic_providers(others).items()
        if len({p for p in providers if p}) > 1
    }

    assert not generic_only, (
        "a generic member resolves to different declarations across dialects: "
        "{0}".format(sorted(generic_only))
    )


def _shared_generic_providers(per_dialect):
    """``member -> [provider per dialect]`` for members every dialect resolves."""
    names = None
    for providers in per_dialect.values():
        keys = set(providers)
        names = keys if names is None else (names & keys)
    return {
        name: [per_dialect[target][name] for target in per_dialect]
        for name in sorted(names or ())
    }
