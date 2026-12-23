# tests/rhosocial/activerecord_test/feature/expression/test_full_coverage_golden.py
"""Round-trip check for the full-coverage golden vectors.

Core vectors live in the shared Python testsuite; each backend's own vectors
live in that backend's repository. Every file must deserialize with the right
registry (core for the shared set, core + that backend's kinds for its own)
and write back byte-identically.
"""

import importlib
import json
from functools import lru_cache
from pathlib import Path

import pytest

from rhosocial.activerecord.backend.expression_registry import (
    CORE_EXPRESSIONS,
    ExpressionRegistry,
    deserialize,
    merge_expressions,
    serialize,
)

ROOT = Path(r"D:\Projects\rhosocial")
CORE_DIR = ROOT / "python-activerecord-testsuite/.worktree/migration/tests/golden/core"
BACKEND_DIRS = {
    "sqlite": ROOT / "python-activerecord/.worktree/migration/tests/golden/backends/sqlite",
    "mysql": ROOT / "python-activerecord-mysql/.worktree/migration/tests/golden/conformance",
    "postgres": ROOT / "python-activerecord-postgres/.worktree/migration/tests/golden/conformance",
    "mariadb": ROOT / "python-activerecord-mariadb/.worktree/migration/tests/golden/conformance",
    "sqlserver": ROOT
    / "python-activerecord-sqlserver/.worktree/migration/tests/golden/conformance",
    "oracle": ROOT / "python-activerecord-oracle/.worktree/migration/tests/golden/conformance",
    "snowflake": ROOT
    / "python-activerecord-snowflake/.worktree/migration/tests/golden/conformance",
    "clickhouse": ROOT
    / "python-activerecord-clickhouse/.worktree/migration/tests/golden/conformance",
    "bigquery": ROOT / "python-activerecord-bigquery/.worktree/migration/tests/golden/conformance",
    "firebird": ROOT / "python-activerecord-firebird/.worktree/migration/tests/golden/conformance",
}


@lru_cache(maxsize=None)
def _registry(name):
    if name == "core":
        return ExpressionRegistry(dict(CORE_EXPRESSIONS)).freeze()
    module = importlib.import_module(
        f"rhosocial.activerecord.backend.impl.{name}.expression_registry"
    )
    own = vars(module).get(f"{name.upper()}_EXPRESSIONS") or {}
    return ExpressionRegistry(merge_expressions(CORE_EXPRESSIONS, own)).freeze()


def _cases():
    for name, directory in [("core", CORE_DIR), *sorted(BACKEND_DIRS.items())]:
        for path in sorted(directory.glob("*.json")):
            yield f"{name}/{path.stem}", path, name


# Local sibling repositories are absent in CI; this is a local self-check.
pytestmark = pytest.mark.skipif(
    not CORE_DIR.is_dir(),
    reason=f"local sibling vector directory not available: {CORE_DIR}",
)
CASES = tuple(_cases())


@pytest.mark.parametrize(
    "path,name", [(path, name) for _, path, name in CASES], ids=[i for i, _, _ in CASES]
)
def test_full_coverage_vector_round_trip(path, name):
    want = path.read_bytes()
    artifact = json.loads(want)
    node = deserialize(artifact, registry=_registry(name))
    got = json.dumps(serialize(node), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    assert got == want, f"{name}/{path.name}: round trip changed the bytes"


def test_full_coverage_counts():
    assert len(CASES) == 142 + 1188
