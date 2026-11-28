"""EVAL-02 external registration adapter.

The frozen 12-program registry keeps its original path and trust checks. This
module reads only the separately versioned ``evaluation/external/corpus.json``,
requires fixed external layouts, and hashes every compiled source, upstream
original, license, adaptation diff, oracle and case before compilation.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.evaluation_registry import ProgramAssets, prepare_program

EXTERNAL_ROOT = ROOT / "evaluation/external"
EXTERNAL_CORPUS = EXTERNAL_ROOT / "corpus.json"
MAX_BYTES = 1048576


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file(relative: str, prefix: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative:
        raise ValueError("External asset must be a repository-relative POSIX path")
    posix = PurePosixPath(relative)
    if posix.is_absolute() or ".." in posix.parts or not relative.startswith(prefix):
        raise ValueError("External asset is outside its fixed directory: " + relative)
    base = ROOT.resolve(strict=True)
    path = (base / relative).resolve(strict=True)
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("External asset escapes the repository or is not a file: " + relative)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("External asset exceeds the 1 MiB limit: " + relative)
    return path


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_external_registry(root: Path = ROOT, path: Path | None = None
                           ) -> tuple[dict, bytes, list[ProgramAssets], dict[str, dict]]:
    """Validate the fixed external manifest and seal its bytes before execution."""
    root = root.resolve(strict=True)
    if path is None:
        path = EXTERNAL_CORPUS
    _require(path.resolve(strict=True) == (root / "evaluation/external/corpus.json").resolve(strict=True),
             "Only the fixed external corpus path is executable")
    raw = _file("evaluation/external/corpus.json", "evaluation/external/").read_bytes()
    try:
        corpus = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid external corpus JSON") from error
    _require(isinstance(corpus, dict), "External corpus must be an object")
    _require(corpus.get("schema_version") == "0.1.0", "Unsupported external corpus schema")
    _require(corpus.get("status") == "frozen", "External corpus must be frozen")
    _require(isinstance(corpus.get("corpus_version"), str) and corpus["corpus_version"],
             "External corpus_version is missing")
    entries = corpus.get("entries")
    _require(isinstance(entries, list) and len(entries) == 3,
             "EVAL-02 requires exactly three external programs")
    ids = [entry.get("program_id") for entry in entries if isinstance(entry, dict)]
    _require(len(ids) == 3 and len(set(ids)) == 3
             and all(isinstance(item, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", item) for item in ids),
             "External program IDs must be three unique identifiers")
    families = {entry.get("family") for entry in entries if isinstance(entry, dict)}
    projects = {entry.get("upstream", {}).get("project") for entry in entries if isinstance(entry, dict)}
    _require(len(families) == 3 and None not in families, "EVAL-02 requires three distinct families")
    _require(len(projects) >= 2 and None not in projects,
             "EVAL-02 requires at least two independent upstream projects")

    programs: list[ProgramAssets] = []
    licenses: dict[str, dict] = {}
    for entry in entries:
        _require(isinstance(entry, dict), "External entry must be an object")
        program = entry["program_id"]
        _require(entry.get("split") == "external", f"{program}: split must be external")
        _require(entry.get("source_origin") == "external_upstream",
                 f"{program}: source_origin must be external_upstream")
        _require(isinstance(entry.get("license"), str) and entry["license"],
                 f"{program}: license is missing")
        expected_source = (EXTERNAL_ROOT / "programs" / program / "main.c").resolve(strict=True)
        source = _file(entry.get("source"), f"evaluation/external/programs/{program}/")
        _require(source == expected_source, f"{program}: source path is not the fixed program path")
        _require(_digest(source) == entry.get("source_sha256"),
                 f"{program}: source hash differs from the sealed registry")

        upstream = entry.get("upstream")
        _require(isinstance(upstream, dict), f"{program}: upstream metadata is missing")
        _require(isinstance(upstream.get("project"), str) and upstream["project"],
                 f"{program}: upstream project is missing")
        _require(isinstance(upstream.get("url"), str) and upstream["url"].startswith("https://github.com/"),
                 f"{program}: upstream URL is invalid")
        commit = upstream.get("commit")
        _require(isinstance(commit, str) and re.fullmatch(r"[a-f0-9]{40}", commit) is not None,
                 f"{program}: upstream commit must be a full SHA")
        _require(isinstance(upstream.get("path"), str) and upstream["path"],
                 f"{program}: upstream source path is missing")
        upstream_file = _file(upstream.get("file"), "evaluation/external/upstream/")
        project_dir = upstream["project"].rsplit("/", 1)[-1].lower()
        _require(upstream_file.parent.name.lower() == project_dir,
                 f"{program}: upstream file is not under its project directory")
        _require(upstream_file.name == PurePosixPath(upstream["path"]).name,
                 f"{program}: upstream path does not match the registered file")
        _require(_digest(upstream_file) == upstream.get("file_sha256"),
                 f"{program}: upstream original hash mismatch")
        license_file = _file(upstream.get("license_file"), "evaluation/external/licenses/")
        _require(_digest(license_file) == upstream.get("license_sha256"),
                 f"{program}: license hash mismatch")
        adaptation = _file(upstream.get("adaptation_file"), "evaluation/external/adaptation/")
        _require(_digest(adaptation) == upstream.get("adaptation_sha256"),
                 f"{program}: adaptation diff hash mismatch")

        oracle = entry.get("oracle")
        _require(isinstance(oracle, dict) and isinstance(oracle.get("method"), str) and oracle["method"],
                 f"{program}: oracle metadata is missing")
        oracle_file = _file(oracle.get("file"), "evaluation/external/oracles/")
        _require(_digest(oracle_file) == oracle.get("sha256"),
                 f"{program}: oracle hash mismatch")

        cases = entry.get("cases")
        _require(isinstance(cases, list) and len(cases) == 3,
                 f"{program}: EVAL-02 requires exactly three cases")
        seen = set()
        for case in cases:
            _require(isinstance(case, dict), f"{program}: case must be an object")
            case_id = case.get("case_id")
            _require(isinstance(case_id, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", case_id),
                     f"{program}: invalid case ID")
            _require(case_id not in seen, f"{program}: duplicate case ID")
            seen.add(case_id)
            case_prefix = f"evaluation/external/programs/{program}/cases/"
            stdin = _file(case.get("stdin"), case_prefix)
            expected = _file(case.get("expected_stdout"), case_prefix)
            _require(stdin.name == case_id + ".in" and expected == stdin.with_suffix(".out"),
                     f"{program}: case paths must pair in the fixed cases directory")
            _require(_digest(stdin) == case.get("stdin_sha256"),
                     f"{program}/{case_id}: stdin hash mismatch")
            _require(_digest(expected) == case.get("expected_stdout_sha256"),
                     f"{program}/{case_id}: expected stdout hash mismatch")
        programs.append(prepare_program(root, entry, diagnostic=False))
        licenses[program] = {
            "project": upstream["project"],
            "url": upstream["url"],
            "commit": commit,
            "license": entry["license"],
            "license_file": upstream["license_file"],
            "license_sha256": upstream["license_sha256"],
            "license_bytes": license_file.read_bytes(),
            "upstream_file": upstream["file"],
            "upstream_sha256": upstream["file_sha256"],
            "adaptation_file": upstream["adaptation_file"],
            "adaptation_sha256": upstream["adaptation_sha256"],
            "oracle_file": oracle["file"],
            "oracle_sha256": oracle["sha256"],
            "source_file": entry["source"],
            "source_sha256": entry["source_sha256"],
        }
    return corpus, raw, programs, licenses
