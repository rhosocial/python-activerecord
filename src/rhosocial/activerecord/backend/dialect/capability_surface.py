# src/rhosocial/activerecord/backend/dialect/capability_surface.py
"""Resolve a dialect's capability surface, and the difference between two.

A dialect capability is a set of feature groups; each group owns a disjoint set of
support switches, validators and formatters. Two dialects differ either in group
composition or in the behaviour of a shared group.

The kernel compares *dialect instances*, not connection configs: the optional
dialect configuration is whatever affects the resolved capability values, so the
caller creates two dialect objects and diffs their resolved surface.

Two things here are deliberately separated, because they have different
audiences:

* the **kernel** -- group naming, snapshot, diff, formatting -- is backend-neutral
  and lives in this module so every backend imports the same one;
* the **CLI** -- argument parsing, exit codes, process wiring -- lives in the
  skill script that wraps this module.

Group naming is the contract the rules depend on. ``generic:`` is the shared
vocabulary declared by ``backend/dialect`` mixins and protocols; ``<backend>:``
is the proprietary vocabulary of one implementation package. A group name is
therefore an address, not a label: it says which layer owns the members in it.
Any capability that needs a new member must create a new group rather than
extend an existing generic one.

What this module cannot see: members a dialect provides through ``__getattr__``,
members created at run time, and classes mixed in dynamically. It also cannot
judge whether a switch's value is *correct* -- only whether two dialects agree.
"""

from __future__ import annotations

import importlib
import inspect
import re
import typing
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

#: The implementation package every concrete dialect lives under.
IMPL_ROOT = "rhosocial.activerecord.backend.impl"

#: Shared mixin vocabulary.
GENERIC_MIXIN_PREFIX = "rhosocial.activerecord.backend.dialect.mixins"

#: Shared protocol vocabulary.
GENERIC_PROTOCOL_PREFIX = "rhosocial.activerecord.backend.dialect.protocols"

#: Prefix marking a shared-vocabulary group.
GENERIC_GROUP_PREFIX = "generic"

#: A capability switch answers a yes/no question about the dialect.
SUPPORT_PREFIX = "supports_"

#: A validator judges whether a node's arguments are legal in this dialect.
VALIDATOR_PREFIX = "validate_"

#: A formatter formats a node as SQL.
FORMATTER_PREFIX = "format_"

#: A gated group's gate validator is named ``validate_<group>_gate``; the suffix
#: makes the group-level check recognisable without a second registration table.
GATE_VALIDATOR_SUFFIX = "_gate"

#: A group is either a functional domain or a container. A container holds
#: members belonging to finer domains and answers no single capability question,
#: so it never has a master gate.
DOMAIN_KIND = "domain"
CONTAINER_KIND = "container"

#: Classification states a snapshot can report for a group. ``unclassified`` is
#: the migration state: the group has not declared whether it is gated, ungated
#: or a container yet. The rule layer treats it as a finding, not as "no gate".
CLASSIFICATION_GATE = "gate"
CLASSIFICATION_NONE = "none"
CLASSIFICATION_CONTAINER = "container"
CLASSIFICATION_UNCLASSIFIED = "unclassified"

#: Marker names a group may declare in its class body. Read from ``vars``/MRO,
#: never through ``getattr``.
KIND_MARKER = "__capability_kind__"
GATE_MARKER = "__capability_gate__"
GROUP_MARKER = "__capability_group__"

_MARKER_MISSING = object()


def _class_marker(cls: type, name: str) -> Any:
    """Read a class-body marker without ``getattr``.

    Only the declaring class's own body is read. A marker declared on one mixin
    must not leak into an unrelated group through a subclass's MRO: a dialect that
    composes a container mixin is not itself a container.
    """
    return vars(cls).get(name, _MARKER_MISSING)


@dataclass(frozen=True)
class GroupInfo:
    """The gate classification of one resolved feature group.

    ``kind`` separates a functional domain from a container. ``classification``
    records the declaration: ``gate`` (a gate validator exists), ``none``
    (explicitly ungated), ``container``, or ``unclassified`` (the migration
    state). ``gate_switch`` / ``gate_validator`` are the derived names, and
    ``gate_open`` is the switch's resolved answer for this dialect instance.
    """

    name: str
    kind: str = DOMAIN_KIND
    classification: str = CLASSIFICATION_UNCLASSIFIED
    gate_validator: Optional[str] = None
    gate_switch: Optional[str] = None
    gate_open: Optional[bool] = None


@dataclass(frozen=True)
class Component:
    """One capability member as resolved on a concrete dialect."""

    name: str
    role: str
    group: str
    provider: str
    signature: str
    value: Optional[bool] = None
    error: Optional[str] = None


@dataclass
class DialectSnapshot:
    """A concrete dialect's resolved capability surface."""

    target: str
    dialect_class: str
    instance_of: str
    groups: Dict[str, Dict[str, Component]] = field(default_factory=dict)
    group_info: Dict[str, GroupInfo] = field(default_factory=dict)
    switch_values: Dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class GroupDifference:
    """A member-level difference inside one shared feature group."""

    group: str
    member: str
    kind: str
    left: Any = None
    right: Any = None


@dataclass
class DiffResult:
    left: str
    right: str
    only_in_left_groups: List[str] = field(default_factory=list)
    only_in_right_groups: List[str] = field(default_factory=list)
    shared_groups: List[str] = field(default_factory=list)
    group_differences: List[GroupDifference] = field(default_factory=list)

    @property
    def different_groups(self) -> List[str]:
        """Shared groups with at least one member difference."""
        return sorted({difference.group for difference in self.group_differences})

    @property
    def equal_groups(self) -> List[str]:
        """Shared groups with no member difference."""
        return sorted(set(self.shared_groups) - set(self.different_groups))

    @property
    def is_equal(self) -> bool:
        return not (self.only_in_left_groups or self.only_in_right_groups or self.group_differences)


def snake(name: str) -> str:
    """Convert CamelCase to snake_case without breaking initialisms badly."""
    first = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    second = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", first)
    return second.lower()


def strip_suffix(name: str, suffix: str) -> str:
    if name.endswith(suffix) and len(name) > len(suffix):
        return name[: -len(suffix)]
    return name


#: Class-name spelling for backends whose product spelling is not ``.title()``.
_BACKEND_CLASS_PREFIXES = {
    "sqlite": "SQLite",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mariadb": "MariaDB",
    "mysql": "MySQL",
    "sqlserver": "SQLServer",
}


def strip_backend_class_prefix(name: str, backend: Optional[str]) -> str:
    """Strip ``SQLite``/``PostgreSQL``-style prefixes before snake-casing.

    Without this, ``SQLiteDateTime`` becomes ``sq_lite_date_time`` instead of
    ``sqlite:date_time``.
    """
    if not backend:
        return name
    prefix = _BACKEND_CLASS_PREFIXES.get(backend, backend.title())
    if name.startswith(prefix) and len(name) > len(prefix):
        return name[len(prefix) :]
    return name


def _derive_group(provider: type) -> str:
    """Derive a stable feature-group name from the winning provider class.

    Generic (shared) mixins and generic protocols are grouped under ``generic:``.
    Backend mixins and backend protocols are grouped under ``<backend>:`` so a
    proprietary SQLite capability never shares a group with PostgreSQL.

    This is the address the whole rule layer keys on. A member resolved into a
    ``generic:`` group is a claim about the shared vocabulary; if a backend
    actually provided it, the provider's module decides, and that is exactly the
    attribution the composition rules then check.
    """
    module = provider.__module__ or ""
    class_name = strip_suffix(strip_suffix(provider.__name__, "Support"), "Mixin")
    backend = None

    parts = module.split(".")
    if "impl" in parts:
        impl_index = parts.index("impl")
        if impl_index + 1 < len(parts):
            backend = parts[impl_index + 1]

    if backend is None:
        if GENERIC_MIXIN_PREFIX in module:
            # generic:array, generic:auto_increment_column, generic:cte, ...
            return (
                GENERIC_GROUP_PREFIX
                + ":"
                + module.split(GENERIC_MIXIN_PREFIX + ".", 1)[-1].split(".", 1)[0]
            )
        if GENERIC_PROTOCOL_PREFIX in module:
            # A protocol judges whether a dialect implements something; the mixin
            # it pairs with carries the implementation. They are one functional
            # group, so the group is read from the path the protocol file lives
            # at instead of from its own class spelling:
            # ``protocols/ddl/table/create_table.py`` -> ``generic:ddl_table``,
            # which is the group ``TableMixin`` already owns from
            # ``mixins/ddl_table.py``. Spelling it from the class name made the
            # same member land in ``generic:create_table`` as well.
            #
            # The leaf module is dropped and what names the object directory is
            # kept, so the depth of the path decides: a protocol nested as
            # ``protocols/<domain>/<object>/<leaf>.py`` gets ``<domain>_<object>``.
            # A protocol whose leaf sits directly in a domain directory
            # (``protocols/query/array.py``) is that domain's single object and
            # keeps the class-name rule, which already agrees with its mixin, as
            # does a top-level protocol with no directory to name.
            remainder = module.split(GENERIC_PROTOCOL_PREFIX + ".", 1)[-1]
            directory = remainder.split(".")[:-1]
            if len(directory) > 1:
                return GENERIC_GROUP_PREFIX + ":" + "_".join(directory)
            # A protocol whose leaf sits directly in a domain directory is that
            # domain's single object, and the directory names it. Reading the
            # class name instead would spell the group from a camel-case
            # decomposition, which splits a name the language spells as one
            # word: DateTimeSupport becomes date_time while the module and type
            # beside it say datetime. The module leaf is the domain's own
            # spelling, so it is what the group is read from.
            leaf = strip_suffix(remainder.rsplit(".", 1)[-1], "_support")
            return GENERIC_GROUP_PREFIX + ":" + leaf
        if module == "rhosocial.activerecord.backend.dialect.base":
            return GENERIC_GROUP_PREFIX + ":base"
        return GENERIC_GROUP_PREFIX + ":" + snake(class_name)

    # The implementation package spells its own groups in its module names, so
    # the leaf is read from the path: a camel-case class decomposition splits a
    # name the language spells as one word, and the same class can be reached
    # through several modules. The class name is the fallback for a provider
    # whose module carries no spelling of its own.
    leaf = (provider.__module__ or "").rsplit(".", 1)[-1]
    derived = strip_suffix(strip_suffix(leaf, "_mixin"), "_support")
    if not derived:
        derived = snake(strip_backend_class_prefix(class_name, backend))
    if not derived:
        derived = snake(class_name)
    return backend + ":" + derived


def group_for_provider(provider: type) -> str:
    """Derive a group name, honouring an explicit ``__capability_group__``.

    A group may declare its stable id in the class body. That is how a module
    carrying several domains (``introspection``), a group being renamed
    (``sequence``), or a split (``returning_insert``) states its address without
    relying on the module filename. The marker is read from ``vars``; the
    generic/specific prefix is still derived from where the provider is declared.

    Without the marker the address is derived from the provider, normalising the
    spellings a module cannot avoid:

    * a module spelled ``ddl_type_.py`` keeps its trailing underscore so it does
      not shadow a builtin, but a group name is an address, not an identifier --
      the underscore is noise;
    * ``_mixin`` / a class's ``Mixin`` suffix says which *role* the class plays.
      The address names the domain, so the mixin that carries a domain and the
      protocol for that domain must land on the same group: ``returning_mixin``
      and ``returning`` are one group, not two.
    """
    explicit = _class_marker(provider, GROUP_MARKER)
    if explicit is not _MARKER_MISSING and explicit:
        module = provider.__module__ or ""
        parts = module.split(".")
        if "impl" in parts:
            impl_index = parts.index("impl")
            if impl_index + 1 < len(parts):
                return parts[impl_index + 1] + ":" + str(explicit)
        return GENERIC_GROUP_PREFIX + ":" + str(explicit)

    scope, _, name = _derive_group(provider).partition(":")
    if name.endswith("_mixin"):
        name = name[: -len("_mixin")]
    return scope + ":" + name.rstrip("_")


def gate_names_for_group(group: str) -> Tuple[str, str]:
    """Derive the gate switch and gate validator names for a group.

    ``generic:<g>``      -> ``supports_<g>``, ``validate_<g>_gate``
    ``<backend>:<g>``    -> ``supports_<g>``, ``validate_<g>_gate``

    The backend scope is part of the group's address, not of its member names.
    A backend declares ``supports_fts5`` on its own dialect, not
    ``supports_sqlite_fts5``; the scope already keeps the two vocabularies
    apart, so re-spelling it into the member name would invent a method no
    dialect has. The names are derived, never registered, and a caller looks
    for them inside the group: a same-named method elsewhere is not the gate.
    """
    _, _, name = group.partition(":")
    return ("supports_" + name, "validate_" + name + GATE_VALIDATOR_SUFFIX)


def resolve_dialect_class(target: str) -> type:
    """Resolve a dialect target to a class.

    Accepts ``backend`` aliases such as ``sqlite`` and ``dummy``, explicit
    ``module:Class`` values, and ``module.Class`` values.
    """
    if ":" in target:
        module_name, _, class_name = target.partition(":")
        module = importlib.import_module(module_name)
        return typing.cast(type, getattr(module, class_name))

    if target.lower() in {"generic-dialect", "generic"}:
        module = importlib.import_module("rhosocial.activerecord.backend.dialect.base")
        return typing.cast(type, module.SQLDialectBase)

    alias = target.lower()
    module = importlib.import_module(IMPL_ROOT + "." + alias + ".dialect")
    candidates = []
    for name, obj in inspect.getmembers(module, inspect.isclass):
        if not name.endswith("Dialect"):
            continue
        if (obj.__module__ or "") != module.__name__:
            continue
        candidates.append(obj)
    if not candidates:
        raise ValueError(f"no concrete Dialect class found in module {module.__name__}")
    # SQLite has exactly one; a backend with several should be referenced by
    # module:Class rather than being resolved by a stable ordering accident.
    candidates.sort(key=lambda cls: (len(cls.__name__), cls.__name__))
    return candidates[0]


def instantiate_dialect(dialect_class: type) -> Any:
    """Create a dialect instance without inventing required connection data."""
    try:
        return dialect_class()
    except TypeError:
        # Core dialects expose an optional version probe; the generic default
        # is the SQL-standard reference configuration.
        try:
            return dialect_class(None)
        except TypeError as exc:
            raise ValueError(
                "dialect {0} needs constructor data; instantiate it in your own "
                "harness and compare DialectSnapshot objects instead".format(dialect_class.__name__)
            ) from exc


def role_for_method(name: str) -> Optional[str]:
    if name.startswith(SUPPORT_PREFIX):
        return "switch"
    if name.startswith(VALIDATOR_PREFIX):
        return "validator"
    if name.startswith(FORMATTER_PREFIX):
        return "formatter"
    return None


def requires_arguments(method: Any) -> bool:
    signature = inspect.signature(method)
    for parameter in signature.parameters.values():
        if (
            parameter.kind
            in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            )
            and parameter.default is inspect.Parameter.empty
        ):
            return True
    return False


#: Modules that hold language structure rather than a capability domain: the base
#: class every dialect inherits, and the exception classes.
NON_GROUP_MODULES = (
    "rhosocial.activerecord.backend.dialect.base",
    "rhosocial.activerecord.backend.dialect.exceptions",
)

#: Directories and module names holding name and identifier formatters. They
#: format an identifier; they do not answer a capability question, so they are not
#: a functional domain.
NAME_OBJECT_MARKERS = (".protocols.object.", ".mixins.object_")


def _is_name_object(provider: type) -> bool:
    """Whether this provider carries names or identifiers rather than a capability.

    A name object spells its role in its own name whichever directory it lives in:
    ``object_table_name``, ``TableNameMixin``, ``routine_object_mixin``,
    ``TypeObjectSupport``. Strip the role suffix -- ``Mixin``/``Support`` for a
    class, ``_mixin``/``_support`` for a module -- and what is left ends with
    ``_object``.

    The path marker alone is not enough: ``mixins/routine_object_mixin.py`` does not
    sit under ``object/``, and its members are spelled ``format_*`` exactly like a
    capability member's.
    """
    module_leaf = (provider.__module__ or "").rsplit(".", 1)[-1]
    spellings = [module_leaf, strip_suffix(provider.__name__, "Mixin")]
    for spelling in spellings:
        for suffix in ("_mixin", "_support"):
            spelling = strip_suffix(spelling, suffix)
        if spelling.endswith("_object"):
            return True
    return False


def is_capability_domain(provider: type) -> bool:
    """Whether this provider declares a capability group rather than something else.

    Three shapes are not capability domains and must never appear as groups:

    * the base class and the exception classes -- language structure, not a domain;
    * name and identifier formatters, wherever they sit -- they format a name, they
      answer no capability question, and they are one member each;
    * a provider with no capability member at all, which never forms a group
      anyway.

    The test is by path and by the provider's own name, never by member spelling:
    a name formatter is spelled ``format_*`` and so looks exactly like a capability
    member. Only the shape of the declaration says which one it is.
    """
    module = provider.__module__ or ""
    for candidate in NON_GROUP_MODULES:
        if module == candidate or module.startswith(candidate + "."):
            return False
    if _is_name_object(provider):
        return False
    for marker in NAME_OBJECT_MARKERS:
        if marker in module:
            return False
    return True


def snapshot_dialect(dialect: Any, target: str) -> DialectSnapshot:
    """Resolve one dialect instance into its capability groups."""
    dialect_class = type(dialect)
    snapshot = DialectSnapshot(
        target=target,
        dialect_class=dialect_class.__name__,
        instance_of=f"{dialect_class.__module__}.{dialect_class.__name__}",
    )
    mro = dialect_class.__mro__
    for name in sorted(dir(dialect)):
        role = role_for_method(name)
        if role is None:
            continue
        provider = next((cls for cls in mro if name in vars(cls)), None)
        if provider is None or not is_capability_domain(provider):
            continue
        method = getattr(dialect, name)
        signature = str(inspect.signature(method))
        value = None
        error = None
        if role == "switch" and not requires_arguments(method):
            try:
                value = bool(method())
                snapshot.switch_values[name] = value
            except Exception as exc:  # noqa: BLE001 - capability probe must not crash the diff
                # A version-dependent switch can require dialect adaptation. The
                # diff may still compare group composition and other switches,
                # so the failure is recorded instead of aborting the whole run.
                error = "{0}: {1}".format(type(exc).__name__, exc)
        component = Component(
            name=name,
            role=role,
            group=group_for_provider(provider),
            provider=f"{provider.__module__}.{provider.__name__}",
            signature=signature,
            value=value,
            error=error,
        )
        snapshot.groups.setdefault(component.group, {})[name] = component

    for group in snapshot.groups:
        switch_name, validator_name = gate_names_for_group(group)
        providers = [
            cls for cls in mro if is_capability_domain(cls) and group_for_provider(cls) == group
        ]
        kind: str = DOMAIN_KIND
        explicit_gate: Any = _MARKER_MISSING
        for cls in providers:
            kind_value = _class_marker(cls, KIND_MARKER)
            if kind_value is not _MARKER_MISSING:
                kind = str(kind_value)
            gate_value = _class_marker(cls, GATE_MARKER)
            if gate_value is not _MARKER_MISSING:
                explicit_gate = gate_value

        if kind == CONTAINER_KIND:
            classification = CLASSIFICATION_CONTAINER
            gate_validator = None
        elif explicit_gate is False:
            classification = CLASSIFICATION_NONE
            gate_validator = None
        else:
            if explicit_gate is True:
                candidate_validator: Optional[str] = validator_name
            elif isinstance(explicit_gate, str) and explicit_gate:
                candidate_validator = explicit_gate
            else:
                candidate_validator = None
            gate_validator = (
                candidate_validator
                if candidate_validator is not None
                and any(candidate_validator in vars(cls) for cls in providers)
                and any(switch_name in vars(cls) for cls in providers)
                else None
            )
            classification = (
                CLASSIFICATION_GATE if gate_validator is not None else CLASSIFICATION_UNCLASSIFIED
            )
        gate_switch = (
            switch_name
            if classification == CLASSIFICATION_GATE
            and any(switch_name in vars(cls) for cls in providers)
            else None
        )
        gate_open = (
            snapshot.switch_values.get(gate_switch)
            if classification == CLASSIFICATION_GATE
            else None
        )
        snapshot.group_info[group] = GroupInfo(
            name=group,
            kind=kind,
            classification=classification,
            gate_validator=gate_validator,
            gate_switch=gate_switch,
            gate_open=gate_open,
        )
    return snapshot


def switch_state(component: Component) -> str:
    """Format a switch value or its unresolved reason as a short string."""
    if component.value is None:
        reason = component.error or "no value"
        if len(reason) > 80:
            reason = reason[:77] + "..."
        return "unresolved({0})".format(reason)
    return str(component.value)


def diff_snapshots(left: DialectSnapshot, right: DialectSnapshot) -> DiffResult:
    """Compute the capability difference between two dialect snapshots."""
    result = DiffResult(left=left.target, right=right.target)
    left_groups = set(left.groups)
    right_groups = set(right.groups)
    result.only_in_left_groups = sorted(left_groups - right_groups)
    result.only_in_right_groups = sorted(right_groups - left_groups)
    result.shared_groups = sorted(left_groups & right_groups)

    for group in result.shared_groups:
        left_members = left.groups[group]
        right_members = right.groups[group]
        for member in sorted(set(left_members) | set(right_members)):
            left_component = left_members.get(member)
            right_component = right_members.get(member)
            if left_component is None:
                result.group_differences.append(
                    GroupDifference(
                        group=group,
                        member=member,
                        kind="presence_only_in_right",
                        right=right_component.provider,
                    )
                )
                continue
            if right_component is None:
                result.group_differences.append(
                    GroupDifference(
                        group=group,
                        member=member,
                        kind="presence_only_in_left",
                        left=left_component.provider,
                    )
                )
                continue
            if left_component.value != right_component.value:
                if left_component.value is None or right_component.value is None:
                    # A protected probe that needs adaptation, or a dialect whose
                    # switch value could not be resolved. Comparing the resolved
                    # string keeps that visible without hiding a real True/False
                    # change behind a crash.
                    result.group_differences.append(
                        GroupDifference(
                            group=group,
                            member=member,
                            kind="support_switch_unresolved",
                            left=switch_state(left_component),
                            right=switch_state(right_component),
                        )
                    )
                    continue
                result.group_differences.append(
                    GroupDifference(
                        group=group,
                        member=member,
                        kind="support_switch_value",
                        left=left_component.value,
                        right=right_component.value,
                    )
                )
                continue
            if left_component.signature != right_component.signature:
                result.group_differences.append(
                    GroupDifference(
                        group=group,
                        member=member,
                        kind="signature",
                        left=left_component.signature,
                        right=right_component.signature,
                    )
                )
    return result


def result_to_dict(result: DiffResult) -> Dict[str, Any]:
    return {
        "left": result.left,
        "right": result.right,
        "is_equal": result.is_equal,
        "only_in_left_groups": result.only_in_left_groups,
        "only_in_right_groups": result.only_in_right_groups,
        "shared_groups": result.shared_groups,
        "group_differences": [
            {
                "group": difference.group,
                "member": difference.member,
                "kind": difference.kind,
                "left": difference.left,
                "right": difference.right,
            }
            for difference in result.group_differences
        ],
        "equal_groups": list(result.equal_groups),
        "different_groups": list(result.different_groups),
    }


def format_member_difference(result, difference):
    if difference.kind == "support_switch_value":
        return "    {0}: {1} -> {2}".format(difference.member, difference.left, difference.right)
    if difference.kind == "presence_only_in_left":
        return "    {0}: only in {1} ({2})".format(difference.member, result.left, difference.left)
    if difference.kind == "presence_only_in_right":
        return "    {0}: only in {1} ({2})".format(
            difference.member, result.right, difference.right
        )
    if difference.kind == "support_switch_unresolved":
        return "    {0}: {1} != {2}".format(difference.member, difference.left, difference.right)
    return "    {0}: {1} != {2}".format(difference.member, difference.left, difference.right)


def format_text(
    result: DiffResult,
    result_dict: Dict[str, Any],
    group_kind: str = "different",
) -> str:
    """Format a text report with an optional group-level listing.

    ``group_kind`` accepts ``different`` (member details), ``equal`` (shared
    groups with no member difference) and ``all`` (both listings plus details).
    """
    lines = []  # type: List[str]
    lines.append("Dialect Capability Diff: {0} -> {1}".format(result.left, result.right))
    lines.append("composition:")
    lines.append(
        "  only in {0}: {1}".format(result.left, ", ".join(result.only_in_left_groups) or "-")
    )
    lines.append(
        "  only in {0}: {1}".format(result.right, ", ".join(result.only_in_right_groups) or "-")
    )
    lines.append("  shared groups: {0}".format(len(result.shared_groups)))
    lines.append("  equal groups: {0}".format(len(result.equal_groups)))
    lines.append("  different groups: {0}".format(len(result.different_groups)))
    lines.append("member differences: {0}".format(len(result.group_differences)))

    if group_kind in ("equal", "all"):
        lines.append("")
        lines.append("equal groups:")
        for group in result.equal_groups:
            lines.append("  {0}".format(group))

    if group_kind in ("different", "all"):
        lines.append("")
        lines.append("different groups:")
        for group in result.different_groups:
            lines.append("  {0}".format(group))
        if result.group_differences:
            lines.append("")
            current_group = None
            for difference in result.group_differences:
                if difference.group != current_group:
                    current_group = difference.group
                    lines.append("  [{0}]".format(current_group))
                lines.append(format_member_difference(result, difference))

    lines.append("")
    lines.append("equal: {0}".format(result.is_equal))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# support degree, and the difference from the generic layer
# ---------------------------------------------------------------------------
#: How a member answers, at the level a caller cares about. The first three are
#: provenance -- where the implementation in force was declared -- and the fourth
#: is a member nothing declares.
REUSE = "reuse"
OVERRIDE = "override"
PROPRIETARY = "proprietary"
ABSENT = "absent"


def member_support(dialect: Any, component: Component) -> str:
    """``reuse`` / ``override`` / ``proprietary`` / ``absent`` for one member.

    Read from provenance rather than from the switch value, because the two
    answer different questions. A switch answering ``False`` means "this engine
    does not do it"; provenance means "whose implementation decided that". The
    second is what a reader comparing a backend with the shared vocabulary needs:
    a ``reuse`` member is generic's answer holding, an ``override`` is the
    backend's answer replacing generic's, and a ``proprietary`` member is one
    generic never declared.

    Delegates to :func:`..capabilities.classify_origin`, which already answers
    this for a single method name; this adds the component framing the snapshot
    carries.
    """
    from .capabilities import classify_origin

    origin = classify_origin(dialect, component.name)
    return origin if origin in (REUSE, OVERRIDE, PROPRIETARY, ABSENT) else ABSENT


def group_support(
    dialect: Any,
    snapshot: DialectSnapshot,
    include_member_detail: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Per-group support degree for one resolved dialect.

    Each entry carries the group's layer, its member count, how many are reuse /
    override / proprietary, and the switch tally. The tally separates the three
    answers a switch can give: yes, no, and "could not be evaluated" -- a probe
    that raised is a fact about this server, not a missing capability, and
    folding it into "no" would report a refusal nobody made.

    ``include_member_detail`` adds the per-member view, which is what turns this
    into a diagnostic: whose declaration is in force, and what it answered. It is
    off by default because it repeats a fully-qualified class name per member,
    and that is most of the payload -- a summary a caller prints for a human does
    not need it, while `-vv` does.
    """
    support: Dict[str, Dict[str, Any]] = {}
    for group, members in snapshot.groups.items():
        info = snapshot.group_info.get(group)
        counts = {REUSE: 0, OVERRIDE: 0, PROPRIETARY: 0, ABSENT: 0}
        switches = {"yes": 0, "no": 0, "unresolved": 0}
        for component in members.values():
            counts[member_support(dialect, component)] += 1
            if component.role != "switch":
                continue
            if component.value is None:
                switches["unresolved"] += 1
            elif component.value:
                switches["yes"] += 1
            else:
                switches["no"] += 1
        support[group] = {
            "layer": "generic" if group.startswith(GENERIC_GROUP_PREFIX + ":") else "specific",
            "members": len(members),
            "reuse": counts[REUSE],
            "override": counts[OVERRIDE],
            "proprietary": counts[PROPRIETARY],
            "absent": counts[ABSENT],
            "switches": switches,
            "kind": info.kind if info else DOMAIN_KIND,
            "classification": (info.classification if info else CLASSIFICATION_UNCLASSIFIED),
            "master_gate": info.gate_switch if info else None,
            "gate_validator": info.gate_validator if info else None,
            "gate_open": info.gate_open if info else None,
        }
        if include_member_detail:
            # The diagnostic view, created only when asked for: "why does this
            # dialect answer that" is a question about *whose* declaration is in
            # force, and the provider is the answer. Deliberately whole -- role,
            # value, provider, signature and the unresolved reason -- so a reader
            # can act on it without going back to the source.
            support[group]["member_detail"] = {
                name: {
                    "role": component.role,
                    "value": component.value,
                    "support": member_support(dialect, component),
                    "provider": component.provider,
                    "signature": component.signature,
                    "error": component.error,
                }
                for name, component in members.items()
            }
    return support


def differences_from_generic(dialect: Any, snapshot: DialectSnapshot) -> Dict[str, List[str]]:
    """Where this dialect's answer differs from the shared vocabulary.

    Two shapes, and both are differences:

    * a ``generic:<g>`` group holding members this backend declares -- the shared
      vocabulary is present and the backend has replaced part of it;
    * a ``<backend>:<g>`` group at all -- vocabulary the shared layer never
      declared, so every member in it is an addition.

    A group that is wholly generic's own answer does not appear: that is the
    agreement, and listing it would bury the differences.
    """
    differences: Dict[str, List[str]] = {}
    for group, members in snapshot.groups.items():
        if group.startswith(GENERIC_GROUP_PREFIX + ":"):
            overridden = [
                name
                for name, component in members.items()
                if member_support(dialect, component) in (OVERRIDE, PROPRIETARY)
            ]
            if overridden:
                differences[group] = sorted(overridden)
        else:
            differences[group] = sorted(members)
    return differences


def describe_dialect(
    dialect: Any,
    target: Optional[str] = None,
    include_member_detail: bool = False,
) -> Dict[str, Any]:
    """The support report a reader wants: every group, and the distance from generic.

    One call answers what a caller otherwise assembles by hand: which capability
    groups this dialect answers, how many members each holds, whose implementation
    is in force for them, and which of those differ from the shared vocabulary.
    ``target`` names the backend in group prefixes; it is derived from the class
    module when omitted.

    ``include_member_detail`` passes through to :func:`group_support`. Leave it
    off for a summary -- the per-member view repeats a class name per member and
    dominates the payload -- and turn it on for the diagnostic view.
    """
    if target is None:
        module = type(dialect).__module__
        marker = "backend.impl."
        target = (
            module.split(marker)[1].split(".")[0] if marker in module else type(dialect).__name__
        )
    snapshot = snapshot_dialect(dialect, target)
    support = group_support(dialect, snapshot, include_member_detail)
    differences = differences_from_generic(dialect, snapshot)

    generic_groups = sorted(g for g, s in support.items() if s["layer"] == "generic")
    specific_groups = sorted(g for g, s in support.items() if s["layer"] == "specific")
    return {
        "target": target,
        "dialect_class": snapshot.dialect_class,
        "groups": support,
        "generic_groups": generic_groups,
        "specific_groups": specific_groups,
        "differences": differences,
        "totals": {
            "groups": len(support),
            "generic_groups": len(generic_groups),
            "specific_groups": len(specific_groups),
            "members": sum(s["members"] for s in support.values()),
            "reuse": sum(s["reuse"] for s in support.values()),
            "override": sum(s["override"] for s in support.values()),
            "proprietary": sum(s["proprietary"] for s in support.values()),
            "differences": sum(len(v) for v in differences.values()),
        },
    }


class CapabilitySupport(Enum):
    """The four answers to "is this group available on this dialect?".

    A bool cannot carry them: "no" means three different things. The order is
    fixed -- address, composition, gate -- and each step is a precondition for
    the next.
    """

    UNADDRESSABLE = "unaddressable"
    ABSENT = "absent"
    GATED = "gated"
    SUPPORTED = "supported"


class CapabilityUnresolvedError(ValueError):
    """A gated group's gate switch could not be evaluated on this dialect."""


def capability_support(
    dialect: Any,
    group: str,
    *,
    addressable: bool = True,
    target: Optional[str] = None,
) -> CapabilitySupport:
    """Answer the four-valued question for one group on one dialect.

    ``addressable`` is supplied by the caller because only it knows whether the
    group name belongs to this dialect's capability space (the generic vocabulary
    plus the backend's own). The kernel can then answer the other three states:

    * not addressable -> ``unaddressable``;
    * addressable but not composed -> ``absent``;
    * composed with a closed gate -> ``gated``;
    * composed with an open gate or no gate -> ``supported``.

    A gate switch that cannot be evaluated raises :class:`CapabilityUnresolvedError`
    rather than being read as open or closed: both answers would be a claim the
    probe did not make.
    """
    if not addressable:
        return CapabilitySupport.UNADDRESSABLE
    snapshot = snapshot_dialect(dialect, target or type(dialect).__name__)
    info = snapshot.group_info.get(group)
    if group not in snapshot.groups:
        return CapabilitySupport.ABSENT
    if info is None or info.gate_switch is None:
        return CapabilitySupport.SUPPORTED
    if info.gate_open is None:
        raise CapabilityUnresolvedError(
            "the gate {0} of group {1} could not be evaluated".format(info.gate_switch, group)
        )
    return CapabilitySupport.GATED if not info.gate_open else CapabilitySupport.SUPPORTED


def _member_answer(detail: Dict[str, Any]) -> str:
    """How one member answered, in one word, for the debugging view.

    A switch reads ``True`` / ``False``; a probe that raised reads
    ``unresolved`` with its reason appended, because the reason is the whole
    point of looking -- a version-dependent probe failing is a fact about the
    server, and hiding it behind "False" reports a refusal nobody made. A
    formatter or validator has no answer to give, so it reads ``-``.
    """
    if detail.get("role") != "switch":
        return "-"
    if detail.get("value") is None:
        reason = detail.get("error") or "no value"
        return "unresolved({0})".format(reason[:60])
    return "True" if detail["value"] else "False"


def format_support_lines(surface: Dict[str, Any], verbose: int = 0) -> List[str]:
    """The group-level view as plain lines, so any front end can print it.

    Deliberately free of markup and of any console dependency: the backends' CLIs
    do not share a formatting layer, and nine copies of this layout would drift.
    A caller with a styled console feeds these lines through it; a caller writing
    JSON ignores this function and reads ``describe_dialect`` directly.

    Two sections, because they answer different questions. The first lists every
    group with its support degree: how many members, and whether the answer in
    force is generic's own, a replacement of generic's, or vocabulary generic never
    declared. The second lists only the differences, which is what a reader
    comparing this dialect against the framework actually needs.
    """
    if not surface:
        return []

    totals = surface["totals"]
    lines = [
        "Capability Groups (support degree):",
        "  {0} groups ({1} generic, {2} specific); {3} members: "
        "{4} reuse, {5} override, {6} proprietary; {7} answers differ from the "
        "shared vocabulary".format(
            totals["groups"],
            totals["generic_groups"],
            totals["specific_groups"],
            totals["members"],
            totals["reuse"],
            totals["override"],
            totals["proprietary"],
            totals["differences"],
        ),
    ]

    for layer, keys, title in (
        ("generic", surface["generic_groups"], "Shared vocabulary"),
        ("specific", surface["specific_groups"], "This backend's own vocabulary"),
    ):
        if not keys:
            continue
        lines.append("")
        lines.append("  {0} ({1} layer)".format(title, layer))
        for group in keys:
            stats = surface["groups"][group]
            switches = stats["switches"]
            tally = "yes={0} no={1}".format(switches["yes"], switches["no"])
            if switches["unresolved"]:
                # A probe that raised is a fact about this server, not a missing
                # capability; reporting it apart keeps it from reading as a refusal.
                tally += " unresolved={0}".format(switches["unresolved"])
            origin = ", ".join(
                "{0} {1}".format(stats[label], label)
                for label in ("reuse", "override", "proprietary")
                if stats[label]
            )
            lines.append(
                "    {0:<34} {1:>4} members  ({2})  {3}".format(
                    group.split(":", 1)[1], stats["members"], origin or "-", tally
                )
            )
            if verbose >= 2:
                # The debugging view: whose declaration is in force for each
                # member, and what it answered. A member whose provider is the
                # dialect class itself is the shape to watch for -- it means the
                # answer was written in the composition skeleton rather than in
                # the domain that owns the question.
                #
                # The detail is only present when the caller asked for it, so a
                # surface created for a summary formats without it; that keeps the
                # default payload small rather than paying for a diagnostic view
                # nobody requested.
                detail_rows = stats.get("member_detail")
                if detail_rows:
                    for name, detail in sorted(detail_rows.items()):
                        answer = _member_answer(detail)
                        provider = (detail["provider"] or "").rsplit(".", 1)[-1] or "-"
                        lines.append(
                            "        {0:<40} {1:<12} {2:<10} <- {3}".format(
                                name, answer, detail["support"], provider
                            )
                        )

    differences = surface.get("differences") or {}
    if not differences:
        return lines
    lines.append("")
    lines.append("Differences from the shared vocabulary:")
    for group, members in sorted(differences.items()):
        lines.append("  {0} ({1})".format(group, len(members)))
        if verbose >= 1:
            lines.extend("      {0}".format(member) for member in members)
    if verbose == 0:
        lines.append("  Pass -v to list each differing member.")
    return lines


__all__ = [
    "ABSENT",
    "Component",
    "DialectSnapshot",
    "DiffResult",
    "GroupDifference",
    "OVERRIDE",
    "PROPRIETARY",
    "REUSE",
    "describe_dialect",
    "diff_snapshots",
    "differences_from_generic",
    "group_for_provider",
    "group_support",
    "instantiate_dialect",
    "is_capability_domain",
    "member_support",
    "format_member_difference",
    "format_support_lines",
    "requires_arguments",
    "resolve_dialect_class",
    "result_to_dict",
    "role_for_method",
    "snake",
    "snapshot_dialect",
    "strip_suffix",
    "switch_state",
]
