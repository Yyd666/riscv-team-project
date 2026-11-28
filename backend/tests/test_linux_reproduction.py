"""Boundary tests; synthetic fixtures do not count as real reproduction evidence."""
import copy
import builtins
from contextlib import redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from scripts.prepare_review_copy import relocate
from scripts.unpack_review_input import unpack
from scripts.verify_linux_reproduction import check_summary, expected_counts, ROOT


def save(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding='utf-8')


class ReviewRelocationTests(unittest.TestCase):
    def fixture(self, root):
        batch = root / 'input/evidence/original-batch'
        names = ['experiments/x/result.json', 'corpus.json',
                 *('experiments/x/O0/' + name for name in
                   ['program.elf', 'analysis/readelf-symbols.txt',
                    'analysis/readelf-sections.txt', 'analysis/objdump-kernel.txt'])]
        manifest = {}
        for name in names:
            path = batch / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'synthetic fixture; not ELF evidence')
            manifest[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        save(batch / 'batch.json', {'batch_id': 'evaluation-old', 'artifact_sha256': manifest,
             'programs': [{'program_id': 'p', 'result_path': '/old/evaluation-old/experiments/x/result.json'}]})
        review = {'batch_id': 'evaluation-old', 'reviewer_id': 'a', 'created_at': 'kept',
                  'programs': [{'program_id': 'p', 'profiles': {'O0': {
                      'elf_sha256': manifest['experiments/x/O0/program.elf'],
                      'kernel_start': 4096, 'instructions_16': 2,
                      'evidence': ['/old/evaluation-old/' + name + '#kept'
                                   for name in names if '/O0/' in name]}}}]}
        for name in ['reviewer-a.json', 'reviewer-b.json']:
            save(root / 'input/reviews' / name, review)
        save(root / 'input/reviews/adjudication.json', {'signoffs': ['original-a', 'original-b']})
        return root / 'input'

    def test_preserves_original_bytes_and_all_non_path_review_fields(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            before = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
            with patch('builtins.print'):
                self.assertEqual(relocate(source, root / 'derived'), 0)
            self.assertEqual(before, {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()})
            old = json.loads((source / 'reviews/reviewer-a.json').read_bytes())
            derived = json.loads((root / 'derived/reviews/reviewer-a.json').read_bytes())
            derived['programs'][0]['profiles']['O0']['evidence'] = old['programs'][0]['profiles']['O0']['evidence']
            self.assertEqual(derived, old)
            record = json.loads((root / 'derived/relocation.json').read_bytes())
            self.assertFalse(record['full_gnu_review_validated'])
            self.assertFalse(record['human_identity_verified'])
            self.assertFalse(record['acceptance_ready'])

    def test_corrupt_original_is_rejected_before_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            (source / 'evidence/original-batch/experiments/x/O0/program.elf').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                relocate(source, root / 'derived')
            self.assertFalse((root / 'derived').exists())

    def test_output_must_not_modify_original_input_tree(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = self.fixture(Path(temporary))
            with self.assertRaisesRegex(ValueError, 'outside'):
                relocate(source, source / 'derived')

    def test_windows_validate_is_explicitly_incomplete(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            with patch('scripts.prepare_review_copy.sys.platform', 'win32'), patch('builtins.print'):
                self.assertEqual(relocate(source, root / 'derived', validate=True), 5)
            record = json.loads((root / 'derived/relocation.json').read_bytes())
            self.assertFalse(record['full_gnu_review_validated'])

    def test_annotation_elf_hash_mismatch_rejected_before_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            path = source / 'reviews/reviewer-a.json'
            review = json.loads(path.read_bytes())
            review['programs'][0]['profiles']['O0']['elf_sha256'] = '0' * 64
            save(path, review)
            with self.assertRaisesRegex(ValueError, 'Annotation ELF'):
                relocate(source, root / 'derived')
            self.assertFalse((root / 'derived').exists())

    def test_evidence_cannot_escape_profile_or_root(self):
        for reference in ['corpus.json', 'experiments/x/Os/program.elf',
                          '/old/evaluation-old/experiments/x/O0/../O0/program.elf',
                          '/outside/program.elf']:
            with self.subTest(reference=reference), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = self.fixture(root)
                path = source / 'reviews/reviewer-a.json'
                review = json.loads(path.read_bytes())
                review['programs'][0]['profiles']['O0']['evidence'][0] = reference
                save(path, review)
                with self.assertRaises(ValueError):
                    relocate(source, root / 'derived')
                self.assertFalse((root / 'derived').exists())

    def test_missing_validator_dependency_returns_5_without_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            original_import = builtins.__import__
            def unavailable(name, *args, **kwargs):
                if name == 'scripts.validate_reviews':
                    raise ModuleNotFoundError('test-only missing jsonschema')
                return original_import(name, *args, **kwargs)
            with patch('scripts.prepare_review_copy.sys.platform', 'linux'), \
                    patch('builtins.__import__', side_effect=unavailable), redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(relocate(source, root / 'derived', validate=True), 5)
            self.assertIn('FAIL: GNU review dependency unavailable', errors.getvalue())
            self.assertFalse((root / 'derived').exists())

    def test_missing_adjudication_fails_before_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.fixture(root)
            (source / 'reviews/adjudication.json').unlink()
            with self.assertRaises(OSError):
                relocate(source, root / 'derived')
            self.assertFalse((root / 'derived').exists())


class HistoricalArchiveTests(unittest.TestCase):
    def archive(self, root, entries):
        path = root / 'input.tar.xz'
        with tarfile.open(path, 'w:xz') as bundle:
            for name, data in entries:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                bundle.addfile(member, io.BytesIO(data))
        raw = path.read_bytes()
        return path, {'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'original_batch_sha256': hashlib.sha256(b'original').hexdigest()}

    def test_valid_archive_and_reject_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, manifest = self.archive(root, [('evidence/original-batch/batch.json', b'original')])
            unpack(archive, manifest, root / 'out')
            self.assertEqual((root / 'out/evidence/original-batch/batch.json').read_bytes(), b'original')
            with self.assertRaisesRegex(ValueError, 'must not exist'):
                unpack(archive, manifest, root / 'out')

    def test_traversal_duplicate_and_symlink_are_rejected(self):
        for name in ['../escape', '/absolute', 'evidence/../../escape', 'C:\\escape']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive, manifest = self.archive(root, [(name, b'bad')])
                with self.assertRaisesRegex(ValueError, 'Unsafe'):
                    unpack(archive, manifest, root / 'out')
                self.assertFalse((root / 'out').exists())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, manifest = self.archive(root, [('reviews/a', b'a'), ('reviews/a', b'b')])
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                unpack(archive, manifest, root / 'out')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, manifest = self.archive(root, [])
            with tarfile.open(archive, 'w:xz') as bundle:
                member = tarfile.TarInfo('reviews/link')
                member.type, member.linkname = tarfile.SYMTYPE, '/tmp/escape'
                bundle.addfile(member)
            manifest['size_bytes'] = archive.stat().st_size
            manifest['sha256'] = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                unpack(archive, manifest, root / 'out')

    def test_changed_archive_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, manifest = self.archive(root, [])
            manifest['sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                unpack(archive, manifest, root / 'out')
            self.assertFalse((root / 'out').exists())

    def test_missing_or_wrong_batch_binding_rejected_before_writes(self):
        for entries, expected in [([('reviews/a', b'a')], 'missing'),
                                  ([('evidence/original-batch/batch.json', b'wrong')], 'mismatch')]:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive, manifest = self.archive(root, entries)
                with self.assertRaisesRegex(ValueError, 'Original batch binding ' + expected):
                    unpack(archive, manifest, root / 'out')
                self.assertFalse((root / 'out').exists())


class ReproductionGateTests(unittest.TestCase):
    def protocol(self):
        corpus = {'entries': [{'program_id': f'p{i}', 'cases': [
            {'case_id': f'c{j}'} for j in range(3)]} for i in range(12)]}
        baseline = json.loads((ROOT / 'config/baseline.json').read_bytes())
        policy = json.loads((ROOT / 'config/attribution-policy.json').read_bytes())
        return corpus, baseline, policy

    def test_passing_flag_does_not_hide_missing_cases_or_review_claims(self):
        corpus, baseline, policy = self.protocol()
        metrics = {'program_count': 12, 'attempted_variants': 36, 'passed_variants': 36,
                   'executed_cases': 108, 'failed_cases': 0, 'comparison_count': 24,
                   'independent_byte_error_denominator': 24, 'byte_error_exact_rate': 1.0,
                   'claimed_verified_rules': 48, 'independently_correct_verified_rules': 48}
        summary = {'metrics': metrics, 'automated_checks_passed': True,
                   'formal_ineligible_programs': [], 'missing_programs': [],
                   'acceptance_ready': False, 'independent_human_review': 'not_assessed'}
        check_summary(summary, corpus, baseline, policy)
        for key, value in [('executed_cases', 107), ('independently_correct_verified_rules', 47)]:
            changed = copy.deepcopy(summary)
            changed['metrics'][key] = value
            with self.assertRaises(ValueError):
                check_summary(changed, corpus, baseline, policy)
        changed = copy.deepcopy(summary)
        changed['independent_human_review'] = 'passed'
        with self.assertRaisesRegex(ValueError, 'Old annotations'):
            check_summary(changed, corpus, baseline, policy)

    def test_case_counts_come_from_corpus_and_protocol_changes_are_explicit(self):
        corpus, baseline, policy = self.protocol()
        expected = expected_counts(corpus, baseline, policy)
        corpus['entries'][0]['cases'].append({'case_id': 'additional'})
        changed = expected_counts(corpus, baseline, policy)
        self.assertEqual(changed['executed_cases'], expected['executed_cases'] + len(baseline['profiles']))
        self.assertEqual(changed['comparison_count'], expected['comparison_count'])
        baseline['profiles']['O3'] = ['-O3']
        with self.assertRaisesRegex(ValueError, 'Unsupported.*protocol'):
            expected_counts(corpus, baseline, policy)


if __name__ == '__main__':
    unittest.main()
