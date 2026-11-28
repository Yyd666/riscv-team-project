"""Synthetic boundary checks; these fixtures are not independent ELF annotations."""
import json
from pathlib import Path
import tempfile
import unittest

from scripts.review_external_elf import inside, sha, verify_inputs


class ExternalReviewInputTests(unittest.TestCase):
    def fixture(self, root):
        batch_id = 'evaluation-' + 'a' * 32
        batch = root / batch_id
        batch.mkdir()
        (batch / 'batch.json').write_bytes(b'{}')
        (batch / 'corpus.json').write_bytes(b'{}')
        manifest = {p.relative_to(root).as_posix(): sha(p) for p in batch.iterdir()}
        (root / 'bundle-sha256.json').write_text(json.dumps(manifest), encoding='utf-8')
        return {'batch_id': batch_id, 'bundle_files': 2,
                'bundle_manifest_sha256': sha(root / 'bundle-sha256.json'),
                'batch_sha256': sha(batch / 'batch.json'), 'corpus_sha256': sha(batch / 'corpus.json')}

    def test_pinned_inputs_reject_tampering_and_unlisted_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = self.fixture(root)
            self.assertEqual(verify_inputs(root, target), root.resolve() / target['batch_id'])
            (root / 'unexpected.txt').write_bytes(b'not in the frozen input')
            with self.assertRaisesRegex(ValueError, 'additional'):
                verify_inputs(root, target)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = self.fixture(root)
            (root / target['batch_id'] / 'corpus.json').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'hash changed'):
                verify_inputs(root, target)

    def test_manifest_and_path_binding_cannot_be_bypassed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = self.fixture(root)
            target['bundle_manifest_sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'manifest changed'):
                verify_inputs(root, target)
            for name in ['../escape', '/absolute', 'C:\\escape']:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    inside(root, name)


if __name__ == '__main__':
    unittest.main()
