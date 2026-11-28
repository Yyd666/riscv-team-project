"""Seal or verify the EVAL-02 external corpus manifest.

Only the fixed ``evaluation/external/spec.json`` is an input. Every compiled
source, upstream original, license, adaptation diff, oracle and case byte is
hashed into ``evaluation/external/corpus.json``; expected stdout is recomputed
from the independent Python oracle before sealing, rather than trusting the C
program or another optimization level.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sys

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = ROOT / "evaluation/external"
SPEC = EXTERNAL / "spec.json"
CORPUS = EXTERNAL / "corpus.json"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inside(relative: str, prefix: str = "evaluation/external/") -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative:
        raise ValueError("External asset must be a repository-relative POSIX path")
    posix = PurePosixPath(relative)
    if posix.is_absolute() or ".." in posix.parts or not relative.startswith(prefix):
        raise ValueError("External asset is outside its fixed directory: " + relative)
    base = ROOT.resolve(strict=True)
    path = (base / relative).resolve(strict=True)
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("External asset escapes the repository or is not a file: " + relative)
    if path.stat().st_size > 1048576:
        raise ValueError("External asset exceeds the 1 MiB limit: " + relative)
    return path


def oracle_module(entry: dict):
    path = inside(entry["oracle"]["file"])
    spec = importlib.util.spec_from_file_location("eval02_" + entry["program_id"], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "expected", None)):
        raise ValueError("Oracle lacks expected(stdin): " + str(path))
    return module


def seal(spec: dict) -> dict:
    if spec.get("schema_version") != "0.1.0" or spec.get("status") != "frozen":
        raise ValueError("External spec must be schema 0.1.0 and frozen")
    if not isinstance(spec.get("corpus_version"), str) or not spec["corpus_version"]:
        raise ValueError("External corpus_version is missing")
    entries = spec.get("entries")
    if not isinstance(entries, list) or len(entries) != 3:
        raise ValueError("EVAL-02 requires exactly three external programs")
    ids = [entry.get("program_id") for entry in entries]
    families = [entry.get("family") for entry in entries]
    projects = [entry.get("upstream", {}).get("project") for entry in entries]
    if len(set(ids)) != 3 or not all(isinstance(item, str) and item for item in ids):
        raise ValueError("External program IDs must be three unique strings")
    if len(set(families)) != 3 or not all(isinstance(item, str) and item for item in families):
        raise ValueError("EVAL-02 requires three distinct algorithm families")
    if len(set(projects)) < 2:
        raise ValueError("EVAL-02 requires at least two independent upstream projects")

    sealed = json.loads(json.dumps(spec))
    for entry in sealed["entries"]:
        program = entry["program_id"]
        if entry.get("split") != "external" or entry.get("source_origin") != "external_upstream":
            raise ValueError("External entry provenance is invalid: " + program)
        source = inside(entry["source"])
        if source != (EXTERNAL / "programs" / program / "main.c").resolve(strict=True):
            raise ValueError("External source path is not the fixed program path: " + program)
        entry["source_sha256"] = sha(source)
        upstream = entry.get("upstream")
        if not isinstance(upstream, dict):
            raise ValueError("External upstream metadata is missing: " + program)
        commit = upstream.get("commit")
        if not isinstance(commit, str) or len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
            raise ValueError("Upstream commit must be a 40-character SHA: " + program)
        if not isinstance(upstream.get("url"), str) or not upstream["url"].startswith("https://github.com/"):
            raise ValueError("Upstream URL is invalid: " + program)
        if not isinstance(upstream.get("path"), str) or not upstream["path"]:
            raise ValueError("Upstream source path is missing: " + program)
        upstream_file = inside(upstream["file"])
        project_dir = upstream["project"].rsplit("/", 1)[-1].lower()
        if upstream_file.parent.name.lower() != project_dir:
            raise ValueError("Upstream file is not under its project directory: " + program)
        if upstream_file.name != PurePosixPath(upstream["path"]).name:
            raise ValueError("Upstream path does not match the registered file: " + program)
        upstream["file_sha256"] = sha(upstream_file)
        license_file = inside(upstream["license_file"])
        license_name = license_file.name.upper()
        if "LICENSE" not in license_name and "COPYING" not in license_name:
            raise ValueError("License file name is not recognized: " + program)
        upstream["license_sha256"] = sha(license_file)
        adaptation = inside(upstream["adaptation_file"], "evaluation/external/adaptation/")
        upstream["adaptation_sha256"] = sha(adaptation)

        oracle = entry.get("oracle")
        if not isinstance(oracle, dict) or not isinstance(oracle.get("method"), str) or not oracle["method"]:
            raise ValueError("Oracle method is missing: " + program)
        oracle["sha256"] = sha(inside(oracle["file"]))
        module = oracle_module(entry)

        cases = entry.get("cases")
        if not isinstance(cases, list) or len(cases) != 3:
            raise ValueError("EVAL-02 requires exactly three cases per program: " + program)
        seen = set()
        for case in cases:
            case_id = case.get("case_id")
            if not isinstance(case_id, str) or case_id in seen:
                raise ValueError("Case IDs must be unique strings: " + program)
            seen.add(case_id)
            stdin = inside(case["stdin"])
            expected = inside(case["expected_stdout"])
            if stdin != (EXTERNAL / "programs" / program / "cases" / (case_id + ".in")).resolve(strict=True):
                raise ValueError("Case input path is not fixed: " + program + "/" + case_id)
            if expected != stdin.with_suffix(".out"):
                raise ValueError("Case output must pair with its input: " + program + "/" + case_id)
            stdin_bytes = stdin.read_bytes()
            expected_bytes = expected.read_bytes()
            if module.expected(stdin_bytes) != expected_bytes:
                raise ValueError("Independent oracle disagrees with frozen stdout: " + program + "/" + case_id)
            case["stdin_sha256"] = sha(stdin)
            case["expected_stdout_sha256"] = sha(expected)
        actual = {path.resolve(strict=True) for path in (source.parent / "cases").glob("*.in")}
        registered = {(ROOT / case["stdin"]).resolve(strict=True) for case in cases}
        if actual != registered:
            raise ValueError("Case registry does not match the program cases directory: " + program)
    return sealed


def render(document: dict) -> bytes:
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        spec = json.loads(SPEC.read_bytes())
        document = seal(spec)
        raw = render(document)
        if args.check:
            if not CORPUS.is_file() or CORPUS.read_bytes() != raw:
                print("FAIL: external corpus.json differs from the sealed spec", file=sys.stderr)
                return 1
            print("PASS: external corpus manifest is sealed")
            return 0
        CORPUS.write_bytes(raw)
        print(f"sealed {CORPUS.relative_to(ROOT)} ({len(document['entries'])} programs)")
        return 0
    except (OSError, ValueError, KeyError, ImportError) as error:
        print("FAIL: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
