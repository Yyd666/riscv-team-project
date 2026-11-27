"""Results UI regression checks; fabricated fixtures are not experiment evidence."""
import copy
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr

from backend.app.attribution import generate_attributions
from backend.app.reporting import ReportInputError
from backend.app.reporting.viewer import build_view_data, render_view, write_view
from backend.tests.test_attribution import artifacts
from backend.tests.test_reporting import document
from optipilot.cli import main

ROOT = Path(__file__).resolve().parents[2]


class ViewerTests(unittest.TestCase):
    def save_result(self, folder, result=None):
        source = folder / 'experiment/result.json'
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(json.dumps(result or document()), encoding='utf-8')
        return source

    def real_mode_fixture(self, folder):
        # Synthetic bytes in real-mode records exercise the binding gate only.
        result = artifacts(folder)
        result['is_mock'] = False
        (folder / 'source').mkdir()
        (folder / 'source/main.c').write_bytes(b'unit fixture source')
        (folder / 'baseline.json').write_bytes(b'unit fixture baseline')
        result['source_sha256'] = hashlib.sha256(b'unit fixture source').hexdigest()
        result['baseline_config_sha256'] = hashlib.sha256(b'unit fixture baseline').hexdigest()
        execution = copy.deepcopy(result)
        for variant in execution['variants']:
            variant['status'] = 'execution_passed'
            profile = folder / variant['optimization']
            variant['elf_sha256'] = hashlib.sha256((profile/'program.elf').read_bytes()).hexdigest()
            (profile/'analysis/record.json').write_text(json.dumps({
                'elf_sha256': variant['elf_sha256'],
                'artifact_sha256': {key: hashlib.sha256((profile/'analysis'/name).read_bytes()).hexdigest()
                    for key, name in [('symbols','readelf-symbols.txt'), ('sections','readelf-sections.txt'), ('disassembly','objdump-kernel.txt')]},
            }), encoding='utf-8')
            variant['runs'] = [{'case_id': r['case_id'], 'status': r['status'], 'process': r} for r in variant['runs']]
        (folder/'execution.json').write_text(json.dumps(execution), encoding='utf-8')
        source = folder/'result.json'
        source.write_text(json.dumps(result), encoding='utf-8')
        generate_attributions(source)
        return source

    def test_record_only_does_not_claim_evidence_rechecked(self):
        with tempfile.TemporaryDirectory() as directory:
            data = build_view_data(self.save_result(Path(directory)))
            self.assertEqual(data['attributions'], [])
            self.assertEqual(data['record_validation'], 'schema_outputs_and_selection')

    def test_real_mode_rechecks_bytes_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.real_mode_fixture(root)
            data = build_view_data(source)
            self.assertEqual(data['attributions'][0]['verification'], 'evidence_rechecked')
            (root/'O0/analysis/readelf-symbols.txt').write_text('tampered', encoding='utf-8')
            with self.assertRaises(ReportInputError):
                build_view_data(source)

    def test_mock_stays_synthetic_and_does_not_invent_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self.save_result(Path(directory), json.loads((ROOT/'contracts/examples/experiment.mock.json').read_text(encoding='utf-8')))
            pair = source.parent/'attribution/O2-Os/attribution.json'
            pair.parent.mkdir(parents=True)
            mock = json.loads((ROOT/'contracts/examples/attribution.complete.mock.json').read_text(encoding='utf-8'))
            mock['experiment_json_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
            pair.write_text(json.dumps(mock), encoding='utf-8')
            self.assertEqual(build_view_data(source)['attributions'][0]['verification'], 'synthetic')

    def test_unknown_bytes_preserve_partial_and_abstention(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = artifacts(root, unknown=True)
            source = root/'result.json'
            source.write_text(json.dumps(result), encoding='utf-8')
            generate_attributions(source)
            pair = build_view_data(source)['attributions'][0]['document']
            self.assertEqual(pair['status'], 'partial')
            self.assertEqual(pair['rules'][0]['status'], 'abstained')

    def test_tampered_sidecar_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.real_mode_fixture(root)
            sidecar = next((root/'attribution').glob('*/attribution.json'))
            payload = json.loads(sidecar.read_text(encoding='utf-8'))
            payload['experiment_json_sha256'] = 'f'*64
            sidecar.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaises(ReportInputError):
                build_view_data(source)

    def test_duplicate_pair_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self.real_mode_fixture(Path(directory))
            sidecar = next((source.parent/'attribution').glob('*/attribution.json'))
            with self.assertRaisesRegex(ReportInputError, 'Duplicate'):
                build_view_data(source, [sidecar, sidecar])

    def test_external_sidecar_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.save_result(root)
            external = root/'outside.json'; external.write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ReportInputError, 'inside'):
                build_view_data(source, [external])

    def test_schema_and_selection_gates_are_reused(self):
        for kind in ('missing_field', 'false_selection', 'wrong_stdout'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                result = document()
                if kind == 'missing_field':
                    del result['environment']
                elif kind == 'false_selection':
                    result['selection']['optimization'] = 'Os'
                else:
                    result['variants'][0]['runs'][0]['stdout'] = 'wrong'
                with self.assertRaises(ReportInputError):
                    build_view_data(self.save_result(Path(directory), result))

    def test_hostile_diagnostics_are_inert_data(self):
        with tempfile.TemporaryDirectory() as directory:
            result = document()
            result['variants'][1]['diagnostics'] = '</script><img src=x onerror=alert(1)>__SCRIPT__'
            html = render_view(build_view_data(self.save_result(Path(directory), result)))
            self.assertNotIn('</script><img', html)
            self.assertIn('\\u003c/script\\u003e', html)
            self.assertIn("default-src 'none'", html)
            self.assertNotIn('eval(', html)
            self.assertNotIn('innerHTML', html)
            class Tags(HTMLParser):
                def __init__(self):
                    super().__init__(); self.scripts = []; self.images = []
                def handle_starttag(self, tag, attrs):
                    if tag == 'script': self.scripts.append(dict(attrs))
                    if tag == 'img': self.images.append(dict(attrs))
            tags = Tags(); tags.feed(html)
            self.assertEqual(len(tags.scripts), 2)
            self.assertEqual(tags.images, [])

    def test_output_cannot_overwrite_inputs_or_existing_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.save_result(root)
            original = source.read_bytes()
            for target in (source, source.parent/'O2/program.html'):
                with self.assertRaises(ReportInputError):
                    write_view(source, target)
            target = root/'viewer.html'
            target.write_text('keep', encoding='utf-8')
            with self.assertRaises(ReportInputError):
                write_view(source, target)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(target.read_text(encoding='utf-8'), 'keep')

    def test_cli_entry_and_generated_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.save_result(root)
            target = root/'viewer.html'
            with redirect_stderr(io.StringIO()):
                code = main(['view', '--experiment', str(source), '--output', str(target)])
            self.assertEqual(code, 0)
            self.assertIn('RISC-V代码体积分析工具', target.read_text(encoding='utf-8'))
            self.assertFalse(list(root.glob('.optipilot-view-*')))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(['view','--experiment',str(source),'--output',str(target)]), 2)


if __name__ == '__main__':
    unittest.main()
