# scripts/generate_golden_vectors.py
"""Regenerate all 440 golden vectors from the shipped Python classes.

Every vector is read with the widest reader, rebuilt as a current expression
node, and written back with the shipped ``serialize``. The 22 vectors whose
kinds or params the migration retired are rebuilt by explicit seeds in
``golden_vector_seeds.py``. The output is what the current Python code says the
wire is: no compatibility reader, no wire rewrite, no per-vector exception.

Usage::

    python scripts/generate_golden_vectors.py --check          # dry run, no writes
    python scripts/generate_golden_vectors.py --out DIR        # stage into DIR
    python scripts/generate_golden_vectors.py --write          # overwrite authority
"""

import argparse
import hashlib
from pathlib import Path
from typing import Dict

from golden_vector_seeds import SEEDS
from golden_vector_support import (
    DEFAULT_VECTOR_DIR,
    EXPECTED_VECTOR_COUNT,
    encode,
    normalize_artifact,
    readers,
    vector_files,
)

from rhosocial.activerecord.backend.expression_registry import deserialize, serialize


def _generated() -> Dict[str, str]:
    outputs: Dict[str, str] = {}
    failures = []
    for path in vector_files(DEFAULT_VECTOR_DIR):
        import json

        artifact = normalize_artifact(json.loads(path.read_text(encoding="utf-8")))
        node = None
        errors = []
        for label, registry in readers():
            try:
                node = deserialize(artifact, registry=registry)
                break
            except Exception as exc:  # noqa: BLE001 - try every reader table
                errors.append(f"{label}: {type(exc).__name__}: {exc}")
        if node is None:
            seed = SEEDS.get(path.stem)
            if seed is None:
                failures.append(f"{path.name}: {'; '.join(errors)}")
                continue
            try:
                node = seed(artifact)
            except Exception as exc:  # noqa: BLE001 - report the seed failure
                failures.append(f"{path.name}: seed: {type(exc).__name__}: {exc}")
                continue
        outputs[path.name] = encode(serialize(node))
    if failures:
        raise ValueError(
            f"{len(failures)} vectors could not be rebuilt:\n" + "\n".join(failures[:30])
        )
    if len(outputs) != EXPECTED_VECTOR_COUNT:
        raise ValueError(f"generated {len(outputs)} vectors, expected {EXPECTED_VECTOR_COUNT}")
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="dry run: report, never write")
    group.add_argument("--out", type=Path, metavar="DIR", help="stage generated files in DIR")
    group.add_argument("--write", action="store_true", help="overwrite the authoritative directory")
    args = parser.parse_args()

    outputs = _generated()
    old = {p.name: p.read_bytes() for p in vector_files(DEFAULT_VECTOR_DIR)}
    changed = sorted(name for name, text in outputs.items() if old[name] != text.encode("utf-8"))
    digest = (
        hashlib.sha256(
            b"".join(name.encode() + b"\0" + outputs[name].encode() for name in sorted(outputs))
        )
        .hexdigest()
        .upper()
    )
    print(
        f"vectors: {len(outputs)}, changed: {len(changed)}, unchanged: {len(outputs) - len(changed)}"
    )
    print(f"aggregate token: {digest}")
    for name in changed:
        print(f"  CHANGE {name}")

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, text in outputs.items():
            (args.out / name).write_bytes(text.encode("utf-8"))
        print(f"staged {len(outputs)} vectors in {args.out}")
    elif args.write:
        for name, text in outputs.items():
            (DEFAULT_VECTOR_DIR / name).write_bytes(text.encode("utf-8"))
        print(f"wrote {len(outputs)} vectors to {DEFAULT_VECTOR_DIR}")


if __name__ == "__main__":
    main()
