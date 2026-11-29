"""Desktop regressions. Fabricated inputs are never evaluation evidence."""
import copy
import base64
import hashlib
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from desktop import app, bootstrap, runtime
from backend.app.reporting.viewer import build_view_data, render_view, write_view
from backend.tests.test_reporting import document
from backend.tests import test_viewer

ROOT = Path(__file__).resolve().parents[2]


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / 'experiment/result.json'
        self.source.parent.mkdir()
        payload = document()
        payload['is_mock'] = True
        self.source.write_text(json.dumps(payload), encoding='utf-8')
        self.patches = [patch.object(app, 'CACHE', self.root / 'cache'),
                        patch.object(app, 'RUN_ROOT', self.root / 'runs'),
                        patch.object(app, 'GROUPS', ()),
                        patch.object(app, 'PORTABLE_CATALOG', self.root / 'missing.json')]
        for p in self.patches:
            p.start()
        self.api = app.Api()

    def tearDown(self):
        self.api.shutdown()
        for p in reversed(self.patches):
            p.stop()
        self.temp.cleanup()

    def local(self):
        answer = self.api.analyze_folder(str(self.source.parent))
        self.assertTrue(answer['ok'], answer)
        return answer['item']['id']

    def test_direct_and_module_entry_generate_without_repo_pythonpath(self):
        named_input = self.source.with_name('experiment.mock.json')
        named_input.write_bytes(self.source.read_bytes())
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join(p for p in env.get('PYTHONPATH', '').split(os.pathsep)
                                           if p and Path(p).resolve() != ROOT)
        for entry in ([str(ROOT / 'desktop/app.py')], ['-m', 'desktop.app']):
            with self.subTest(entry=entry):
                result = subprocess.run([sys.executable, '-B', *entry, '--smoke',
                    '--experiment', str(named_input)], cwd=ROOT, env=env,
                    capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr.decode('utf-8', errors='replace'))

    def test_cache_never_accepts_invalid_live_record(self):
        item_id = self.local()
        first = self.api.report(item_id)
        self.assertTrue(first['ok'], first)
        changed = json.loads(self.source.read_bytes())
        changed['selection']['optimization'] = 'Os'
        self.source.write_text(json.dumps(changed), encoding='utf-8')
        rejected = self.api.report(item_id)
        self.assertFalse(rejected['ok'])
        self.assertIn('Selection', rejected['error'])
        self.assertTrue(Path(first['path']).is_file())

    def test_live_summary_comes_from_rendered_payload(self):
        item_id = self.local()
        first = self.api.report(item_id)
        changed = json.loads(self.source.read_bytes())
        changed['variants'][0]['metrics']['text_section_bytes'] = 82
        self.source.write_text(json.dumps(changed), encoding='utf-8')
        second = self.api.report(item_id)
        self.assertTrue(second['ok'], second)
        self.assertEqual(second['item']['text_section_bytes'], 82)
        self.assertNotEqual(first['path'], second['path'])
        self.assertEqual(app.view_payload(second['html'])['experiment']['variants'][0]['metrics']['text_section_bytes'], 82)

    def test_cached_real_evidence_is_rechecked(self):
        folder = self.root / 'real-mode-fixture'
        folder.mkdir()
        source = test_viewer.ViewerTests().real_mode_fixture(folder)
        self.source = source
        item_id = self.local()
        self.assertTrue(self.api.report(item_id)['ok'])
        (folder / 'O0/analysis/readelf-symbols.txt').write_text('tampered', encoding='utf-8')
        self.assertFalse(self.api.report(item_id)['ok'])

    def test_menu_is_exact_cli_registry(self):
        offered = {row['id'] for row in self.api.benchmarks()}
        expected = {row['id'] for row in json.loads((ROOT / 'benchmarks/manifest.json').read_bytes())['benchmarks']}
        self.assertEqual(offered, expected)
        with patch.object(runtime, 'environment') as probe:
            rejected = self.api.start_run('histogram_count', ['O0'])
        self.assertFalse(rejected['ok'])
        probe.assert_not_called()

    def test_failed_configuration_remains_in_denominator(self):
        item = self.api._find(self.local())
        self.assertEqual((item['cases_passed'], item['cases_total'], item['cases_executed']), (1, 2, 1))
        self.assertEqual((item['configurations_passed'], item['configurations_total']), (1, 2))

    def test_all_failed_record_loads_refreshes_and_renders_without_recommendation(self):
        original = (ROOT / 'contracts/examples/experiment.failed.mock.json').read_bytes()
        self.source.write_bytes(original)
        item_id = self.local()
        for item in (self.api._find(item_id), self.api.refresh()['experiments'][0]):
            self.assertIsNone(item['selection'])
            self.assertIsNone(item['text_section_bytes'])
            self.assertIsNone(item['kernel_code_bytes'])
            self.assertEqual((item['cases_passed'], item['cases_total'], item['cases_executed']), (0, 9, 0))
            self.assertEqual((item['configurations_passed'], item['configurations_total']), (0, 3))
        answer = self.api.report(item_id)
        self.assertTrue(answer['ok'], answer)
        self.assertIsNone(answer['item']['selection'])
        self.assertIsNone(app.view_payload(answer['html'])['experiment']['selection'])
        self.assertEqual(self.source.read_bytes(), original)
        batch = self.root / 'batch'
        failed = batch / 'experiments/failed/result.json'
        failed.parent.mkdir(parents=True)
        failed.write_bytes(original)
        with patch.object(app, 'GROUPS', ({'key': 'm2', 'label': '失败回归夹具', 'batch': batch},)):
            catalog = self.api.refresh()
            self.assertEqual(catalog['groups'][0]['count'], 1)
            self.assertIsNone(catalog['experiments'][0]['selection'])

    def test_failed_example_direct_smoke_entry(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'desktop/app.py'), '--smoke',
            '--experiment', str(ROOT / 'contracts/examples/experiment.failed.mock.json')],
            cwd=ROOT, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode('utf-8', errors='replace'))

    def test_disk_snapshot_preserves_executable_csp_hashes(self):
        self.source.write_bytes((ROOT / 'contracts/examples/experiment.failed.mock.json').read_bytes())
        page = self.root / 'snapshot.html'
        write_view(self.source, page)
        data = app.snapshot(page)
        item = app.metadata(data['experiment'], None, {'key': 'm2', 'label': '失败历史快照'})
        item.update(ui_path=str(page), source_ui_path=str(page))
        self.api._catalog = {'experiments': [item]}
        answer = self.api.report(item['id'])
        self.assertTrue(answer['ok'], answer)
        self.assertIsNone(answer['item']['selection'])
        raw = Path(answer['path']).read_bytes()  # read_text would conceal Windows newline translation.
        policy = re.search(br'http-equiv="Content-Security-Policy" content="([^"]+)"', raw)[1]
        counts = {'script': 0, 'style': 0}
        for match in re.finditer(br'<(script|style)([^>]*)>(.*?)</\1>', raw, re.S):
            tag, attributes, body = match.groups()
            if b'application/json' in attributes:
                continue
            counts[tag.decode()] += 1
            self.assertNotIn(b'\r\n', body)
            token = b"'sha256-" + base64.b64encode(hashlib.sha256(body).digest()) + b"'"
            self.assertIn(token, policy)
        self.assertEqual(counts, {'script': 2, 'style': 1})

    def test_invalid_json_shape_and_oversized_input_are_diagnosed(self):
        for text in ('[]', '{}', ' ' * (16 * 1024 * 1024 + 1)):
            self.source.write_text(text, encoding='utf-8')
            self.assertFalse(self.api.analyze_folder(str(self.source.parent))['ok'])

    def test_snapshot_uses_embedded_summary_and_never_supplied_script(self):
        page = self.root / 'historical.html'
        page.write_text(render_view(build_view_data(self.source)).replace('</body>',
            '<script>window.UNTRUSTED_SCRIPT_RAN=true</script></body>'), encoding='utf-8')
        data = app.snapshot(page)
        item = app.metadata(data['experiment'], None, {'key': 'm2', 'label': '历史夹具'})
        item.update(ui_path=str(page), source_ui_path=str(page))
        self.api._catalog = {'experiments': [item]}
        answer = self.api.report(item['id'])
        self.assertTrue(answer['ok'], answer)
        self.assertTrue(answer['item']['snapshot'])
        self.assertEqual(answer['item']['selection'], 'O2')
        self.assertIn('历史快照', answer['html'])
        self.assertNotIn('UNTRUSTED_SCRIPT_RAN', answer['html'])

    def test_missing_wsl_distribution_or_dependencies_disables_run(self):
        for process in (subprocess.CompletedProcess([], 1, b'distro missing', b''),
                        subprocess.CompletedProcess([], 5, json.dumps({'run_ready': False,
                            'message': '缺少jsonschema', 'missing': ['jsonschema']}).encode(), b'')):
            with patch.object(runtime.sys, 'platform', 'win32'), \
                    patch.object(runtime.shutil, 'which', return_value='wsl.exe'), \
                    patch.object(runtime, 'linux_path', return_value='/mnt/c/repository'), \
                    patch.object(runtime.subprocess, 'run', return_value=process) as run:
                result = runtime.environment(ROOT)
                self.assertFalse(result['run_ready'])
                self.assertNotIn('bash', run.call_args.args[0])
        with patch.object(runtime.sys, 'platform', 'win32'), \
                patch.object(runtime.shutil, 'which', return_value='wsl.exe'), \
                patch.object(runtime, 'linux_path', return_value='/mnt/c/repository'), \
                patch.object(runtime.subprocess, 'run', side_effect=subprocess.TimeoutExpired('probe', 8)):
            self.assertFalse(runtime.environment(ROOT)['run_ready'])

    def test_windows_probe_has_cold_start_budget_and_timeout_can_be_retried(self):
        success = subprocess.CompletedProcess([], 0, b'{"run_ready":true,"message":"ready"}', b'')
        with patch.object(runtime.sys, 'platform', 'win32'), \
                patch.object(runtime.shutil, 'which', return_value='wsl.exe'), \
                patch.object(runtime, 'linux_path', return_value='/mnt/c/repository'), \
                patch.object(runtime.subprocess, 'run', side_effect=[
                    subprocess.TimeoutExpired('probe', 30), success]) as run:
            first = runtime.environment(ROOT)
            self.assertFalse(first['run_ready'])
            self.assertEqual(first['error_code'], 'ENVIRONMENT_TIMEOUT')
            self.assertIn('重试环境', first['message'])
            self.assertNotIn('_prefix', first)
            recovered = runtime.environment(ROOT)
            self.assertTrue(recovered['run_ready'])
            self.assertIn('_prefix', recovered)
            self.assertEqual([call.kwargs['timeout'] for call in run.call_args_list], [30, 30])

    def test_window_backend_handles_positioning_and_windows_starts_maximized(self):
        native = MagicMock()
        with patch.dict(sys.modules, {'webview': native}), \
                patch.object(app.sys, 'platform', 'win32'), \
                patch.object(app.sys, 'argv', ['desktop.app']), \
                patch.object(app, 'Api', return_value=self.api):
            self.assertEqual(app.main(), 0)
        options = native.create_window.call_args.kwargs
        self.assertTrue(options['maximized'])
        self.assertNotIn('x', options)
        self.assertNotIn('y', options)
        native.start.assert_called_once()

    def test_cancel_waits_for_worker_and_preserves_cancelled_terminal_state(self):
        folder = self.root / 'cancel'
        folder.mkdir()

        class Process:
            stdout = io.BytesIO(b'bounded test log')
            def poll(self):
                return -2 if (folder / '.desktop-cancel').exists() else None
            def wait(self):
                return -2
            def kill(self):
                raise AssertionError('Cooperative cancellation must not need kill')

        manager = self.api._runs
        record = {'process': Process(), 'status': 'running', 'exit_code': None,
                  'run_dir': str(folder), 'result_path': None, 'log': runtime.deque(maxlen=600),
                  'cancel_requested': False, 'output_limit': False, 'timed_out': False}
        manager.records['fixture'] = record
        self.assertEqual(manager.cancel('fixture')['status'], 'cancelling')
        manager._watch(record)
        self.assertEqual(manager.status('fixture')['status'], 'cancelled')
        self.assertEqual(manager.cancel('fixture')['status'], 'cancelled')

    def test_shutdown_requests_cooperative_cleanup(self):
        folder = self.root / 'closing'
        folder.mkdir()
        self.api._runs.records['fixture'] = {'run_dir': str(folder), 'status': 'running'}
        self.api.shutdown()
        self.assertTrue((folder / '.desktop-cancel').is_file())

    @unittest.skipUnless(sys.platform == 'linux', 'SIGINT/process-group cleanup requires Linux')
    def test_worker_sigint_reaps_active_processrunner_child(self):
        folder = self.root / 'signal-cleanup'
        folder.mkdir()
        pidfile = folder / 'child.pid'
        script = """
import os,sys
from pathlib import Path
from unittest.mock import patch
from desktop.worker import run
from backend.app.execution import experiment_session, ProcessRunner
root, output, pidfile = map(Path, sys.argv[1:])
def cli(arguments):
    with experiment_session(root, output) as context:
        source = 'import os,time;from pathlib import Path;Path(sys.argv[1]).write_text(str(os.getpid()));time.sleep(30)'
        ProcessRunner(context).run([sys.executable,'-c','import sys;'+source,str(pidfile)],
            cwd=context.workspace, timeout_s=35, max_output_bytes=4096)
with patch('optipilot.cli.main', cli):
    raise SystemExit(run('sum_u32', ['O0'], output))
"""
        process = subprocess.Popen([sys.executable, '-B', '-c', script, str(ROOT), str(folder), str(pidfile)],
                                   cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            while not pidfile.exists() and process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(pidfile.exists())
            child_pid = int(pidfile.read_text())
            (folder / '.desktop-cancel').touch()
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 5, stderr.decode('utf-8', errors='replace'))
            with self.assertRaises(ProcessLookupError):
                os.kill(child_pid, 0)
        finally:
            if process.poll() is None:
                (folder / '.desktop-cancel').touch()
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()

    def test_existing_incomplete_environment_is_repaired_and_retried(self):
        root = self.root / 'launcher'
        for name in ('requirements-foundation.txt', 'desktop/requirements-desktop.txt'):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('jsonschema==4.23.0\n', encoding='utf-8')
        python = root / '.venv-desktop' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
        python.parent.mkdir(parents=True)
        python.touch()
        with patch.object(bootstrap, 'ready', return_value=False), \
                patch.object(bootstrap.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)) as pip, \
                redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                bootstrap.prepare(root)
            self.assertIn('pip', pip.call_args.args[0])
        with patch.object(bootstrap, 'ready', side_effect=[False, True]), \
                patch.object(bootstrap.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as pip, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(bootstrap.prepare(root), python)
            pip.assert_called_once()

    def test_all_launchers_use_bootstrap_and_have_no_control_characters(self):
        english = (ROOT / 'Start-Desktop.cmd').read_bytes()
        self.assertEqual(english, (ROOT / '启动桌面版.cmd').read_bytes())
        self.assertIn(b'desktop\\bootstrap.py', english)
        self.assertFalse(any(byte < 32 and byte not in (9, 10, 13) for byte in english))
        self.assertIn('Start-Desktop.cmd', (ROOT / 'desktop/run-desktop.cmd').read_text(encoding='utf-8'))

    def test_high_dpi_window_geometry_scales_within_screen_bounds(self):
        width, height, x, y, min_w, min_h = app._window_geometry(2560, 1600, 1.5)
        self.assertEqual((width, height), (1380, 880))
        self.assertEqual((min_w, min_h), (920, 620))
        self.assertLessEqual((x + width) * 1.5, 2560)
        self.assertLessEqual((y + height) * 1.5, 1600)
        small = app._window_geometry(1920, 1080, 1.5)
        self.assertLessEqual(small[0] * 1.5, 1920)
        self.assertLessEqual(small[1] * 1.5, 1080)

    def test_analyze_folder_imports_multiple_results_and_prunes_cache(self):
        batch = self.root / 'batch-local'
        for idx, name in enumerate(('a', 'b')):
            sub = batch / 'experiments' / name
            sub.mkdir(parents=True)
            payload = document()
            payload['is_mock'] = True
            payload['experiment_id'] = f'exp-{idx}'
            (sub / 'result.json').write_text(json.dumps(payload), encoding='utf-8')
        answer = self.api.analyze_folder(str(batch))
        self.assertTrue(answer['ok'], answer)
        self.assertEqual(answer['found'], 2)
        self.assertEqual(answer['added'], 2)
        local_items = [item for item in self.api.catalog()['experiments'] if item['group'] == 'local']
        self.assertEqual(len(local_items), 2)
        cache = self.root / 'cache'
        cache.mkdir(exist_ok=True)
        (cache / 'keep.png').write_bytes(b'png')
        for idx in range(4):
            page = cache / f'page-{idx}.html'
            page.write_text('html', encoding='utf-8')
            os.utime(page, (1000 + idx, 1000 + idx))
        app.Api._prune_cache(keep=2)
        self.assertTrue((cache / 'keep.png').is_file())
        self.assertEqual(sorted(p.name for p in cache.glob('*.html')), ['page-2.html', 'page-3.html'])

    def test_wsl_suggested_python_auto_probe_without_shell(self):
        first = subprocess.CompletedProcess([], 5, json.dumps({
            'run_ready': False,
            'missing': ['rfc3339_validator'],
            'suggested_python': '/home/yyd/.venvs/optipilot-check/bin/python',
            'message': '缺少：rfc3339_validator',
        }).encode('utf-8'), b'')
        second = subprocess.CompletedProcess([], 0, json.dumps({
            'run_ready': True,
            'missing': [],
            'message': '真实执行环境可用',
        }).encode('utf-8'), b'')
        with patch.object(runtime.sys, 'platform', 'win32'), \
                patch.object(runtime.shutil, 'which', return_value='wsl.exe'), \
                patch.object(runtime, 'linux_path', return_value='/mnt/c/repository'), \
                patch.dict(os.environ, {'OPTIPILOT_WSL_PYTHON': ''}, clear=False), \
                patch.object(runtime.subprocess, 'run', side_effect=[first, second]) as run:
            result = runtime.environment(ROOT)
            self.assertTrue(result['run_ready'])
            self.assertEqual(run.call_count, 2)
            self.assertEqual(result['_prefix'][-1], '/home/yyd/.venvs/optipilot-check/bin/python')
            for call in run.call_args_list:
                self.assertNotIn('bash', call.args[0])
                self.assertNotIn('sh', call.args[0])

    def test_desktop_css_has_no_fixed_min_width_overflow_trap(self):
        css = (ROOT / 'desktop/ui/style.css').read_text(encoding='utf-8')
        self.assertNotIn('min-width: 900px', css)
        self.assertIn('flex-wrap: wrap', css)


if __name__ == '__main__':
    unittest.main()
