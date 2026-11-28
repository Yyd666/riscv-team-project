"""Verify an EVAL-02 evidence bundle against its bundle-sha256.json.

The bundle manifest excludes only itself. Every other path must stay inside
the evidence root and match the recorded SHA-256 byte for byte.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.evidence_hashes import sha256_file


def verify_bundle(root: Path) -> int:
    root = root.resolve(strict=True)
    manifest_path = root / "bundle-sha256.json"
    if not manifest_path.is_file():
        raise ValueError("bundle-sha256.json is missing")
    manifest = json.loads(manifest_path.read_bytes())
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("bundle-sha256.json must be a non-empty object")
    if "bundle-sha256.json" in manifest:
        raise ValueError("The bundle manifest must not list itself")
    for relative, digest in manifest.items():
        if not isinstance(relative, str) or not isinstance(digest, str):
            raise ValueError("Invalid bundle entry")
        posix = PurePosixPath(relative)
        if posix.is_absolute() or ".." in posix.parts or "\\" in relative or ":" in relative:
            raise ValueError("Bundle entry escapes the evidence root: " + relative)
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("Bundle entry is missing or escapes: " + relative)
        if sha256_file(path) != digest:
            raise ValueError("Bundle hash mismatch: " + relative)
    return len(manifest)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    try:
        count = verify_bundle(args.root)
    except (OSError, ValueError) as error:
        print("FAIL: " + str(error), file=sys.stderr)
        return 1
    print(f"PASS: {count} evidence files match bundle-sha256.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
