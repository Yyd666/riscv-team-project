"""Real Linux desktop API regression. Does not add formal evaluation samples."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from desktop import app


def wait(api, job_id):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        status = api.run_status(job_id)
        if status['status'] not in ('running', 'cancelling'):
            return status
        time.sleep(0.05)
    raise ValueError('Desktop job did not reach a terminal state')


def check(output):
    if sys.platform != 'linux':
        raise ValueError('Real desktop execution check requires Linux and the registered RISC-V tools')
    if output.exists():
        raise ValueError('Output must be a new directory')
    output.mkdir(parents=True)
    with patch.object(app, 'RUN_ROOT', output / 'runs'), patch.object(app, 'CACHE', output / 'pages'):
        api = app.Api()
        try:
            env = api.environment()
            if not env['run_ready']:
                raise ValueError(env['message'])
            ids = [row['id'] for row in api.benchmarks()]
            assert set(ids) == {'sum_u32', 'dot_i32', 'threshold_count'}
            assert not api.start_run('histogram_count', ['O0'])['ok']
            started = api.start_run('dot_i32', ['O0', 'O2', 'Os'])
            assert started['ok'], started
            status = wait(api, started['job_id'])
            assert status['status'] == 'completed', status
            result_path = Path(status['result_path'])
            added = api.analyze_folder(str(result_path.parent))
            assert added['ok'], added
            report = api.report(added['item']['id'])
            assert report['ok'], report
            assert report['item']['cases_total'] == report['item']['cases_passed'] == 9
            assert report['item']['configurations_passed'] == 3
            assert report['item']['attribution_count'] == 2
            original = result_path.read_bytes()
            changed = json.loads(original)
            changed['selection']['optimization'] = 'O0' if changed['selection']['optimization'] != 'O0' else 'O2'
            try:
                result_path.write_text(json.dumps(changed), encoding='utf-8')
                assert not api.report(added['item']['id'])['ok']
            finally:
                result_path.write_bytes(original)
            assert api.report(added['item']['id'])['ok']
            cancelled = api.start_run('sum_u32', ['O0', 'O2', 'Os'])
            assert cancelled['ok'], cancelled
            assert not api.start_run('sum_u32', ['O0'])['ok']
            requested = api.cancel_run(cancelled['job_id'])
            assert requested['ok']
            terminal = wait(api, cancelled['job_id'])
            assert terminal['status'] == 'cancelled', terminal
            assert api.run_status(cancelled['job_id'])['status'] == 'cancelled'
            proof = {'scope': 'Real Linux desktop-adapter regression, not formal evaluation or native Windows GUI certification',
                'backend': env, 'menu': ids, 'result_path': str(result_path),
                'result_sha256': hashlib.sha256(original).hexdigest(), 'cases': 9, 'configurations': 3,
                'report': report['item'], 'tampered_result_rejected': True,
                'single_job_guard': True, 'cancel_terminal_state': terminal['status'],
                'human_identity_verified': False, 'official_upload_verified': False, 'acceptance_ready': False}
            (output / 'desktop-check.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
            print('PASS: desktop real 3-profile / 9-execution path, report revalidation and cooperative cancellation')
        finally:
            api.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        check(args.output.resolve())
        return 0
    except (OSError, ValueError, AssertionError) as error:
        print('FAIL: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
