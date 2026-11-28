"""Build or verify the EVAL-02 case bytes from the independent Python oracles.

The frozen corpus stores the resulting .in/.out files and their SHA-256 values.
This script is a generator/checker only; the evaluator does not execute it.
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = ROOT / "evaluation/external"
ORACLES = EXTERNAL / "oracles"


def load_oracle(name: str):
    path = ORACLES / (name + ".py")
    spec = importlib.util.spec_from_file_location("eval02_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normal_values() -> list[int]:
    return [0x00010203 + index * 0x04040404 for index in range(8)]


def boundary_values() -> list[int]:
    seed = [0xFFFFFFFF, 0, 1, 0x80000000, 0x7FFFFFFF]
    return (seed + [((index + 1) * 0x01010101) & 0xFFFFFFFF for index in range(59)])[:64]


CASES = {
    "base58": {
        "normal": normal_values(),
        "boundary": boundary_values(),
        "special": [0],
    },
    "crc32": {
        "normal": normal_values(),
        "boundary": boundary_values(),
        "special": [],
    },
    "siphash": {
        "normal": normal_values(),
        "boundary": boundary_values(),
        "special": [],
    },
}


def render(values: list[int]) -> bytes:
    return (str(len(values)) + "\n" + " ".join(str(value) for value in values) + "\n").encode("ascii")


def build(check: bool) -> int:
    failures = 0
    for program, cases in CASES.items():
        oracle = load_oracle(program + "_ref")
        directory = EXTERNAL / "programs" / program / "cases"
        directory.mkdir(parents=True, exist_ok=True)
        for case_id, values in cases.items():
            stdin = render(values)
            stdout = oracle.expected(stdin)
            for suffix, content in ((".in", stdin), (".out", stdout)):
                path = directory / (case_id + suffix)
                if check:
                    if not path.is_file() or path.read_bytes() != content:
                        print(f"MISMATCH: {path.relative_to(ROOT)}", file=sys.stderr)
                        failures += 1
                else:
                    path.write_bytes(content)
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    return build(args.check)


if __name__ == "__main__":
    raise SystemExit(main())
