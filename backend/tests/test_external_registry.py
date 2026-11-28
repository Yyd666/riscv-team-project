"""Boundary tests for the EVAL-02 external registry and independent oracles."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from scripts.build_external_cases import build as build_cases
from scripts.check_external_bundle import verify_bundle
from scripts.external_registry import EXTERNAL_CORPUS, EXTERNAL_ROOT, load_external_registry
from scripts.run_evaluation_corpus import run_batch
from scripts.seal_external_corpus import CORPUS, SPEC, render, seal

ROOT = Path(__file__).resolve().parents[2]


def load_oracle(path: Path):
    spec = importlib.util.spec_from_file_location("eval02_test_oracle", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExternalRegistryTests(unittest.TestCase):
    def copy_root(self, temporary):
        root = Path(temporary)
        shutil.copytree(ROOT / "evaluation/external", root / "evaluation/external")
        return root

    def patched(self, root):
        return (
            patch("scripts.external_registry.ROOT", root),
            patch("scripts.external_registry.EXTERNAL_ROOT", root / "evaluation/external"),
            patch("scripts.external_registry.EXTERNAL_CORPUS", root / "evaluation/external/corpus.json"),
        )

    def test_three_programs_three_cases_and_registered_hashes(self):
        corpus, raw, programs, licenses = load_external_registry()
        self.assertEqual(corpus["corpus_version"], "external-0.1.0")
        self.assertEqual(len(programs), 3)
        self.assertEqual(len(licenses), 3)
        self.assertEqual({program.program_id for program in programs}, {"base58", "crc32", "siphash"})
        for program in programs:
            self.assertEqual(len(program.cases), 3)
            self.assertEqual(program.case_binding_origin, "registered_hashes")
        self.assertIn("oracle_file", licenses["base58"])
        self.assertIn("upstream_file", licenses["base58"])
        self.assertEqual(raw, EXTERNAL_CORPUS.read_bytes())

    def test_seal_and_independent_oracles_match_frozen_cases(self):
        document = seal(json.loads(SPEC.read_bytes()))
        self.assertEqual(render(document), CORPUS.read_bytes())
        self.assertEqual(build_cases(check=True), 0)
        for entry in document["entries"]:
            oracle = load_oracle(ROOT / entry["oracle"]["file"])
            for case in entry["cases"]:
                stdin = (ROOT / case["stdin"]).read_bytes()
                self.assertEqual(oracle.expected(stdin), (ROOT / case["expected_stdout"]).read_bytes())

    def test_source_hash_tamper_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.copy_root(temporary)
            source = root / "evaluation/external/programs/base58/main.c"
            source.write_bytes(source.read_bytes() + b"\n")
            with patch.multiple("scripts.external_registry", ROOT=root,
                                EXTERNAL_ROOT=root / "evaluation/external",
                                EXTERNAL_CORPUS=root / "evaluation/external/corpus.json"):
                with self.assertRaisesRegex(ValueError, "source hash"):
                    load_external_registry(root, root / "evaluation/external/corpus.json")

    def test_case_and_extra_case_tamper_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.copy_root(temporary)
            case = root / "evaluation/external/programs/crc32/cases/normal.out"
            case.write_bytes(case.read_bytes() + b"tampered")
            with patch.multiple("scripts.external_registry", ROOT=root,
                                EXTERNAL_ROOT=root / "evaluation/external",
                                EXTERNAL_CORPUS=root / "evaluation/external/corpus.json"):
                with self.assertRaisesRegex(ValueError, "expected stdout hash"):
                    load_external_registry(root, root / "evaluation/external/corpus.json")
        with tempfile.TemporaryDirectory() as temporary:
            root = self.copy_root(temporary)
            extra = root / "evaluation/external/programs/siphash/cases/extra.in"
            extra.write_bytes(b"0\n")
            with patch.multiple("scripts.external_registry", ROOT=root,
                                EXTERNAL_ROOT=root / "evaluation/external",
                                EXTERNAL_CORPUS=root / "evaluation/external/corpus.json"):
                with self.assertRaisesRegex(ValueError, "omits or adds cases"):
                    load_external_registry(root, root / "evaluation/external/corpus.json")

    def test_path_escape_and_wrong_manifest_path_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = self.copy_root(temporary)
            manifest = root / "evaluation/external/corpus.json"
            document = json.loads(manifest.read_bytes())
            document["entries"][0]["source"] = "../outside.c"
            manifest.write_bytes((json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode())
            with patch.multiple("scripts.external_registry", ROOT=root,
                                EXTERNAL_ROOT=root / "evaluation/external",
                                EXTERNAL_CORPUS=manifest):
                with self.assertRaises(ValueError):
                    load_external_registry(root, manifest)
        with self.assertRaisesRegex(ValueError, "fixed external corpus path"):
            load_external_registry(ROOT, ROOT / "evaluation/corpus.json")

    def test_external_mode_rejects_subset_or_diagnostic(self):
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(
                ValueError, "complete frozen external registry"):
            run_batch(ROOT, EXTERNAL_CORPUS, Path(temporary), diagnostic=True, mode="external")
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(
                ValueError, "complete frozen external registry"):
            run_batch(ROOT, EXTERNAL_CORPUS, Path(temporary), selected=("base58",), mode="external")

    def test_bundle_checker_detects_tamper_and_self_listing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = root / "payload.txt"
            payload.write_bytes(b"evidence")
            bundle = root / "bundle-sha256.json"
            bundle.write_text(json.dumps({"payload.txt": hashlib.sha256(b"evidence").hexdigest()}))
            self.assertEqual(verify_bundle(root), 1)
            payload.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify_bundle(root)
            bundle.write_text(json.dumps({"bundle-sha256.json": "0" * 64}))
            with self.assertRaisesRegex(ValueError, "must not list itself"):
                verify_bundle(root)

    def test_frozen_registry_still_rejects_external_manifest(self):
        from scripts.evaluation_registry import read_registry
        with self.assertRaisesRegex(ValueError, "registered evaluation/corpus.json"):
            read_registry(ROOT, EXTERNAL_CORPUS)


if __name__ == "__main__":
    unittest.main()
