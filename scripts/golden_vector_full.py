# scripts/golden_vector_full.py
"""Generate golden vectors for every auto-constructible expression kind.

Core kinds go into one shared set; each backend's own kinds go into its own
set. A node is emitted only when it survives ``serialize -> deserialize ->
serialize`` with byte-identical JSON. Kinds the generic constructor cannot
build are reported, never silently skipped.
"""

import argparse
import dataclasses
import enum
import importlib
import inspect
import json
import typing
from pathlib import Path

from golden_vector_support import DEFAULT_VECTOR_DIR, encode, vector_files

from rhosocial.activerecord.backend.expression.bases.bases import BaseExpression
from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSION_REGISTRY,
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)

BACKENDS = (
    "sqlite",
    "mysql",
    "postgres",
    "mariadb",
    "sqlserver",
    "oracle",
    "snowflake",
    "clickhouse",
    "bigquery",
    "firebird",
)


def _minimal(cls, depth=0):
    """Build a legal instance from constructor annotations."""
    if depth > 4:
        raise ValueError("nesting too deep")
    hints = {}
    try:
        hints = typing.get_type_hints(cls.__init__)
    except Exception:
        pass
    kwargs = {}
    for name, parameter in inspect.signature(cls.__init__).parameters.items():
        if name in ("self", "dialect"):
            continue
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            continue
        if parameter.default is not parameter.empty:
            kwargs[name] = parameter.default
            continue
        ann = hints.get(name, parameter.annotation)
        origin = typing.get_origin(ann)
        args = typing.get_args(ann)
        if origin is typing.Union:
            ann = next((item for item in args if item is not type(None)), ann)
            origin, args = typing.get_origin(ann), typing.get_args(ann)
        if inspect.isclass(ann):
            if issubclass(ann, enum.Enum):
                value = list(ann)[0]
            elif dataclasses.is_dataclass(ann):
                value = _minimal(ann, depth + 1)
            elif issubclass(ann, str):
                value = "x"
            elif issubclass(ann, int):
                value = 0
            elif issubclass(ann, bool):
                value = False
            elif issubclass(ann, float):
                value = 0.0
            elif issubclass(ann, list):
                value = []
            elif issubclass(ann, dict):
                value = {}
            elif issubclass(ann, tuple):
                value = ()
            elif issubclass(ann, BaseExpression):
                from rhosocial.activerecord.backend.expression.column_types.column import Column

                value = Column(None, "x")
            else:
                value = None
        elif origin in (list, tuple, typing.List):
            value = []
        elif origin is dict:
            value = {}
        else:
            value = None
        kwargs[name] = value
    return cls(None, **kwargs)


def _resolve(fqn):
    module, _, name = fqn.rpartition(".")
    return getattr(importlib.import_module(module), name)


def _roundtrip(instance, registry):
    text = encode(serialize(instance))
    json.loads(text)
    rebuilt = deserialize(json.loads(text), registry=registry)
    return text if encode(serialize(rebuilt)) == text else None


def _emit(mapping, registry, out_dir, covered=None, seeds=None):
    from golden_vector_seeds_auto import find_instance

    out_dir.mkdir(parents=True, exist_ok=True)
    generated, gaps = [], []
    for kind, fqn in sorted(mapping.items()):
        if covered and kind in covered:
            continue
        cls = _resolve(fqn)
        text = None
        for build in ((seeds or {}).get(kind), lambda cls=cls: _minimal(cls), None):
            if build is None:
                continue
            try:
                text = _roundtrip(build(), registry)
            except Exception:
                pass
            if text is not None:
                break
        if text is None:
            instance = find_instance(cls, lambda node: _roundtrip(node, registry) is not None)
            if instance is not None:
                text = _roundtrip(instance, registry)
        if text is None:
            gaps.append((kind, "no legal constructor input found")[:2])
            continue
        (out_dir / f"{kind}.json").write_bytes(text.encode("utf-8"))
        generated.append(kind)
    return generated, gaps


def _load_seeds():
    seeds = {}
    for module_name in (
        "golden_seeds_oracle_clickhouse",
        "golden_seeds_mysql_postgres",
        "golden_seeds_sqlite_mariadb_sqlserver",
        "golden_seeds_small_backends",
    ):
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            continue
        seeds.update(getattr(module, "SEEDS", {}))
    return seeds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="staging root directory")
    args = parser.parse_args()

    covered = {
        json.loads(path.read_text(encoding="utf-8"))["kind"]
        for path in vector_files(DEFAULT_VECTOR_DIR)
    }
    seeds = _load_seeds()
    core_gen, core_gaps = _emit(
        CORE_EXPRESSIONS, CORE_EXPRESSION_REGISTRY, args.out / "core", covered, seeds
    )
    print(f"core: generated {len(core_gen)}, gaps {len(core_gaps)}, total {len(CORE_EXPRESSIONS)}")

    backend_gaps = {}
    for name in BACKENDS:
        module = importlib.import_module(
            f"rhosocial.activerecord.backend.impl.{name}.expression_registry"
        )
        own = vars(module).get(f"{name.upper()}_EXPRESSIONS") or {}
        registry = ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, own)).freeze()
        generated, gaps = _emit(own, registry, args.out / "backends" / name, seeds=seeds)
        print(f"{name:<12}: generated {len(generated)}, gaps {len(gaps)}, total {len(own)}")
        backend_gaps[name] = dict(gaps)

    report = args.out / "gaps.json"
    report.write_text(
        json.dumps(
            {"core": dict(core_gaps), "backends": backend_gaps}, indent=2, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    print(f"gap report: {report}")


if __name__ == "__main__":
    main()
