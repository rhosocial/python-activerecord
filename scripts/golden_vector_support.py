# scripts/golden_vector_support.py
"""Shared machinery for the 440 Python-authored golden conformance vectors.

The vectors are the authoritative wire form. This module owns the one copy of
the read-side tables, the byte encoding, and the rebuild step; both the
round-trip test and the regeneration CLI import it so the two can never drift.

A vector is read with the widest registry available (core + every installed
backend + opt-in reader kinds) because the conformance reader is a trusted
caller. Writing uses the shipped ``serialize`` only.
"""

import importlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterator, Tuple

from rhosocial.activerecord.backend import impl
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    deserialize,
    merge_expressions,
    serialize,
)
from rhosocial.activerecord.backend.expression_registry.registry import ExpressionRegistry

#: The authoritative copy. All other repo copies are byte-synced from here.
DEFAULT_VECTOR_DIR = Path(
    r"D:\Projects\rhosocial\go-activerecord-testsuite\conformance\testdata\conformance"
)
EXPECTED_VECTOR_COUNT = 439

#: The pre-migration wire kinds for values. The migration replaced the
#: ``Literal`` class with ``Parameter``, whose own kind is ``parameter``; the
#: aliases below keep the old wire readable without changing shipped classes.
LEGACY_VALUE_KINDS = (
    "null_value",
    "boolean_value",
    "integer_value",
    "float_value",
    "nan_value",
    "infinity_value",
    "decimal_value",
    "string_value",
    "binary_value",
    "timestamp_value",
    "date_value",
    "time_value",
    "interval_value",
    "uuid_value",
)

# Kinds whose classes exist but which the default collector leaves out: raw
# SQL is caller-vouched, and the object base kinds declare no formatter.
_OPT_IN_CLASSES = (
    "rhosocial.activerecord.backend.expression.operators.operators:RawSQLPredicate",
    "rhosocial.activerecord.backend.expression.objects.base:SchemaObject",
    "rhosocial.activerecord.backend.expression.objects.relation:RelationObject",
    "rhosocial.activerecord.backend.expression.objects.routine:RoutineObject",
    "rhosocial.activerecord.backend.expression.objects.type_:TypeObject",
)


def vector_files(directory: Path) -> Tuple[Path, ...]:
    if not directory.is_dir():
        raise ValueError(f"conformance vector directory not found: {directory}")
    return tuple(sorted(directory.glob("*.json")))


@lru_cache(maxsize=1)
def merged_registry() -> ExpressionRegistry:
    """Core's kinds plus every installed backend's own kinds."""
    mappings = [CORE_EXPRESSIONS]
    for base in impl.__path__:
        for child in sorted(Path(base).iterdir()):
            if not child.is_dir() or not (child / "expression_registry.py").is_file():
                continue
            module = importlib.import_module(
                f"rhosocial.activerecord.backend.impl.{child.name}.expression_registry"
            )
            own = vars(module).get(f"{child.name.upper()}_EXPRESSIONS")
            if own is not None:
                mappings.append(own)
    return ExpressionRegistry(merge_expressions(*mappings)).freeze()


def _legacy_parameter_classes() -> Dict[str, type]:
    """``kind -> Parameter`` subclass that still reports the legacy wire kind.

    Classes are installed as module attributes: the registry stores a fully
    qualified name and imports it on resolution, so a dynamically created class
    must be reachable by name from this module.
    """
    classes: Dict[str, type] = {}
    for kind in LEGACY_VALUE_KINDS:
        name = "_Legacy" + "".join(part.title() for part in kind.split("_"))
        cls = type(name, (Parameter,), {"kind": staticmethod(lambda kind=kind: kind)})
        globals()[name] = cls
        classes[kind] = cls
    return classes


_LEGACY_PARAMETER_CLASSES = _legacy_parameter_classes()


@lru_cache(maxsize=1)
def compatibility_registry() -> ExpressionRegistry:
    """Merged table widened for the wire kinds the migration left behind."""
    registry = merged_registry().twin()
    for cls in _LEGACY_PARAMETER_CLASSES.values():
        registry.register_node(cls)
    for spec in _OPT_IN_CLASSES:
        module_name, _, class_name = spec.partition(":")
        cls = getattr(importlib.import_module(module_name), class_name)
        if cls.kind() not in registry.node_kinds():
            registry.register_node(cls)
    return registry.freeze()


def readers() -> Iterator[Tuple[str, ExpressionRegistry]]:
    yield "merged", merged_registry()
    yield "compatibility", compatibility_registry()


def decode(path: Path):
    """Read one vector with the widest reader, reporting every refusal."""
    artifact = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for label, registry in readers():
        try:
            return deserialize(artifact, registry=registry), errors
        except Exception as exc:  # noqa: BLE001 - report every reader's refusal
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    raise ValueError(f"{path.name}: no reader could deserialize ({'; '.join(errors)})")


def normalize_artifact(value: Any) -> Any:
    """Rewrite legacy typed-value nodes to the unified ``parameter`` kind.

    This is a wire-level rewrite: only the ``kind`` string changes, and
    ``params`` (``value`` plus ``inline``) travels untouched. Doing it before
    deserialization means the new spelling is validated by the shipped reader
    and then written by the shipped ``serialize``.
    """
    if isinstance(value, dict):
        if value.get("kind") in LEGACY_VALUE_KINDS:
            return {"kind": "parameter", "params": normalize_artifact(value.get("params"))}
        return {key: normalize_artifact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_artifact(item) for item in value]
    return value


def encode(artifact: Dict[str, Any]) -> str:
    return json.dumps(artifact, separators=(",", ":"), ensure_ascii=False)


def rebuild(path: Path, *, normalize: bool = True) -> Tuple[str, str]:
    """Return (generated text, reader label) for one vector.

    The old vector is normalized to the new value spelling, read with the
    shipped reader, and written back with the shipped serializer. Reading
    before writing is what applies the migration's current ``get_params()``
    shapes (new defaults, dropped fields, renamed kinds) to the vector.
    """
    artifact = json.loads(path.read_text(encoding="utf-8"))
    if normalize:
        artifact = normalize_artifact(artifact)
    errors = []
    for label, registry in readers():
        try:
            node = deserialize(artifact, registry=registry)
            break
        except Exception as exc:  # noqa: BLE001 - report every reader's refusal
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    else:
        raise ValueError(f"{path.name}: no reader could deserialize ({'; '.join(errors)})")
    return encode(serialize(node)), label
