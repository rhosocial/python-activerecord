"""What makes one capability member, and what makes two of them one.

A member's identity is the tuple ``(group, name, role, address)`` where the
address is the expression class its parameter points at. The parameter's *name*
carries no identity, which matters more than it sounds: 29 SQLite formatters all
take one called ``expr``, and each addresses a different class. Reading the
parameter name instead of the annotation would collapse all 29 into one member
and then report the surface as having lost 28 of them.

``RULE_IDS = ("GRP-01",)``

Two claims, and the second is why the first has a soft edge:

1.  **One address is one member.** Two members with the same identity tuple are
    the same declaration counted twice, not two members. This is the failure a
    duplicate member causes -- the surface over-reports what the dialect
    answers, so a caller gating on "this dialect has that capability" is told
    twice by one engine.

2.  **A member annotated with the shared base is under-specified.** It is
    reported as such, not treated as colliding with every other
    ``BaseExpression`` member. The alternative -- failing on the annotation --
    would make the test a demand that 317 members each name a narrower class,
    which is a formatting preference rather than a claim about capability.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

from rhosocial.activerecord.testsuite.feature.rules.contracts.dialect_diff import (
    resolve_dialect_class,
    snapshot_dialect,
)

RULE_IDS = ("GRP-01",)

SQLITE = "sqlite"

#: The shape a signature arrives in: ``(expr: 'DataType') -> 'Tuple[str, tuple]'``.
_ADDRESS = re.compile(r"expr: \x27([^\x27]+)\x27")

#: The annotation every expression node shares, spelled the way annotations in
#: this tree spell it -- module-qualified and bare.
_BASE_EXPRESSION = ("BaseExpression", "bases.BaseExpression")


def _dialect():
    return resolve_dialect_class(SQLITE)()


def _snapshot():
    return snapshot_dialect(_dialect(), SQLITE)


def _address(component) -> str:
    """The expression class this member's parameter addresses.

    Read from the signature the kernel already carries rather than from a fresh
    ``inspect.signature`` call, so the two cannot disagree about what they read.
    """
    match = _ADDRESS.search(component.signature or "")
    if match:
        return match.group(1)
    return ""


Identity = Tuple[str, str, str, str]


def _identity(group: str, name: str, component) -> Identity:
    return (group, name, component.role or "", _address(component))


def _members() -> List[Tuple[str, str, object]]:
    snapshot = _snapshot()
    return [
        (group, name, component)
        for group, members in snapshot.groups.items()
        for name, component in members.items()
    ]


def test_one_address_is_one_member():
    """Two members with the same identity are one declaration, not two.

    The identity tuple is the whole of what a member is. A repeat means the
    resolved surface names the same group, name, role and address twice, which
    can only happen if two classes each declare it and both were walked -- and a
    member whose provider the kernel could not settle is exactly that. The
    failure names the tuple so the second declarer is findable.
    """
    seen: Dict[Identity, List[str]] = {}
    for group, name, component in _members():
        seen.setdefault(_identity(group, name, component), []).append(
            component.provider
        )

    repeated = sorted(
        "{0}:{1} role={2} address={3} declared by {4}".format(
            group, name, role or "-", address or "-", providers
        )
        for (group, name, role, address), providers in seen.items()
        if len(providers) > 1
    )
    assert not repeated, "members with one identity and two declarers: {0}".format(
        repeated
    )


def test_the_addressed_class_is_read_from_the_annotation():
    """A member's address comes from its annotation, not its parameter name.

    Every formatter in the surface takes a parameter, and 29 of them take one
    with the same name. If the address were read from the parameter name, those
    29 would share one address and report as one member. The claim here is that
    they do not: the data-type formatters each address the class their
    annotation names, and the count of distinct addresses among them is the
    count of the formatters.
    """
    members = [
        (group, name, component)
        for group, name, component in _members()
        if component.role == "formatter" and name.startswith("format_data_type_")
    ]
    assert members, "the sqlite surface declares no data-type formatter"

    addresses = [_address(component) for _, _, component in members]
    distinct = set(addresses)
    assert len(distinct) == len(addresses), (
        "data-type formatters share an addressed class, so one address is more "
        "than one member: {0}".format(sorted(distinct))
    )
    assert "" not in distinct, (
        "a data-type formatter's annotation is unreadable, so its address is "
        "unknown: {0}".format(sorted(
            name for _, name, c in members if not _address(c)
        ))
    )


def test_a_member_annotated_with_the_shared_base_is_reported_as_such():
    """Under-specified members are reported, not counted as collisions.

    A member addressed as ``BaseExpression`` names the class every expression
    node shares, which says where the member sits in the tree and nothing about
    what it answers. Treating those as collisions would fail on 317 members for
    a formatting preference; ignoring them would hide a surface that never names
    a narrower class. So the test measures and reports the count, and asserts
    the two things that actually matter about it:

    * the count is measurable rather than a guess, so a regression that pushes
      every member onto the base is a visible move;
    * no member is *both* base-addressed and carrying an identity another
      member also carries, which is the case that would make the count hide a
      real duplicate behind an under-specified address.
    """
    members = _members()
    base_members = [
        (group, name)
        for group, name, component in members
        if _address(component) in _BASE_EXPRESSION
    ]

    # The count is the report: it is printed rather than asserted, because the
    # number itself is a fact about this tree today and not a contract.
    print(
        "under-specified members (addressed as BaseExpression): {0} of {1}".format(
            len(base_members), len(members)
        )
    )

    identities: Dict[Identity, List[str]] = {}
    for group, name, component in members:
        identities.setdefault(_identity(group, name, component), []).append(
            component.provider
        )
    hidden = sorted(
        str(identity)
        for identity, providers in identities.items()
        if len(providers) > 1 and identity[3] in _BASE_EXPRESSION
    )
    assert not hidden, (
        "a base-addressed identity is declared twice, so the under-specified "
        "count hides a duplicate: {0}".format(hidden)
    )