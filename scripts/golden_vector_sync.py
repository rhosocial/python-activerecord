# scripts/golden_vector_sync.py
"""Byte-level sync and verification of the 440 golden vectors across 14 repos.

The Go testsuite copy is the single writer; the other 13 are byte copies. A
port that edits its own copy is the failure mode this script exists to catch.

Usage::

    python scripts/golden_vector_sync.py --check     # report drift, no writes
    python scripts/golden_vector_sync.py --sync      # copy authority -> 13 mirrors
    python scripts/golden_vector_sync.py --digest    # print the aggregate token
"""

import argparse
import hashlib
from pathlib import Path

from golden_vector_support import EXPECTED_VECTOR_COUNT, vector_files

ROOT = Path(r"D:\Projects\rhosocial")
AUTHORITY = ROOT / "go-activerecord-testsuite/conformance/testdata/conformance"

MIRRORS = (
    ROOT / "go-activerecord/backend/artifact/testdata/conformance",
    ROOT / "go-activerecord-mariadb/backend/artifact/testdata/conformance",
    ROOT / "go-activerecord-postgres/backend/artifact/testdata/conformance",
    ROOT / "rust-activerecord-testsuite/testdata/conformance",
    ROOT / "rust-activerecord/tests/golden/conformance",
    ROOT / "rust-activerecord-mysql/tests/golden/conformance",
    ROOT / "rust-activerecord-mariadb/tests/golden/conformance",
    ROOT / "rust-activerecord-postgres/tests/golden/conformance",
    ROOT / "ts-activerecord-testsuite/vectors/conformance",
    ROOT / "ts-activerecord/tests/golden/conformance",
    ROOT / "ts-activerecord-mysql/tests/golden/conformance",
    ROOT / "ts-activerecord-mariadb/tests/golden/conformance",
    ROOT / "ts-activerecord-postgres/tests/golden/conformance",
)


def digest(directory: Path) -> str:
    """Hash name+bytes pairs in filename order: sensitive to both bytes and names."""
    files = vector_files(directory)
    if len(files) != EXPECTED_VECTOR_COUNT:
        raise ValueError(f"{directory}: expected {EXPECTED_VECTOR_COUNT} vectors, got {len(files)}")
    stream = hashlib.sha256()
    for path in files:
        stream.update(path.name.encode("utf-8"))
        stream.update(b"\0")
        stream.update(path.read_bytes())
    return stream.hexdigest().upper()


def check() -> bool:
    base = digest(AUTHORITY)
    print(f"authority {AUTHORITY}: {base}")
    clean = True
    for mirror in MIRRORS:
        got = digest(mirror)
        status = "OK" if got == base else "DRIFT"
        if got != base:
            clean = False
        print(f"{status} {got}  {mirror}")
    return clean


def sync() -> None:
    source = {p.name: p.read_bytes() for p in vector_files(AUTHORITY)}
    if len(source) != EXPECTED_VECTOR_COUNT:
        raise ValueError(f"authority has {len(source)} vectors, expected {EXPECTED_VECTOR_COUNT}")
    for mirror in MIRRORS:
        target = vector_files(mirror)
        if len(target) != EXPECTED_VECTOR_COUNT:
            raise ValueError(
                f"{mirror}: expected {EXPECTED_VECTOR_COUNT} vectors, got {len(target)}"
            )
        for path in target:
            path.write_bytes(source[path.name])
        print(f"synced {len(source)} vectors -> {mirror}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="report drift without writing")
    group.add_argument("--sync", action="store_true", help="copy the authority to all mirrors")
    group.add_argument("--digest", action="store_true", help="print the authority aggregate token")
    args = parser.parse_args()
    if args.digest:
        print(digest(AUTHORITY))
        return
    if args.sync:
        sync()
        return
    if not check():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
