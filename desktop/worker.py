"""Linux/WSL desktop adapter. Runs the unchanged CLI and its ProcessRunner."""
from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


def _discover_pythons() -> list[str]:
    current = os.path.abspath(sys.executable)
    candidates = []
    for candidate in (
        Path.home() / '.venvs/optipilot-check/bin/python',
        Path.home() / 'optipilot-wsl/bin/python',
        ROOT / '.venv-execution/bin/python',
        ROOT / '.venv-foundation/bin/python',
    ):
        try:
            # Keep symlink path unresolved: venv pythons symlink to system python3.
            if candidate.is_file() and os.path.abspath(candidate) != current:
                candidates.append(str(candidate))
        except OSError:
            continue
    return list(dict.fromkeys(candidates))


def probe() -> dict:
    missing = []
    if sys.platform != 'linux':
        missing.append('Linux/WSL2')
    if sys.version_info < (3, 10):
        missing.append('Python 3.10+')
    for name in ('jsonschema', 'rfc3339_validator'):
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(name)
    config = json.loads((ROOT / 'config/baseline.json').read_bytes())
    for tool in config['tools'].values():
        if not shutil.which(tool, path=os.defpath):
            missing.append(tool)
    if not missing:
        cc = shutil.which(config['tools']['cc'], path=os.defpath)
        libc = subprocess.run([cc, '-print-file-name=libc.a'], capture_output=True,
                              text=True, timeout=2, check=False)
        if libc.returncode or not Path(libc.stdout.strip()).is_file():
            missing.append('RISC-V static libc')
    payload = {'run_ready': not missing, 'missing': missing, 'python': sys.executable,
               'message': '真实执行环境可用' if not missing else '缺少：' + '、'.join(missing)}
    if any(dep in missing for dep in ('jsonschema', 'rfc3339_validator')):
        candidates = _discover_pythons()
        if candidates:
            payload['suggested_pythons'] = candidates
    return payload


def run(benchmark: str, profiles: list[str], output: Path) -> int:
    if sys.platform != 'linux':
        print('Execution requires Linux/WSL2', file=sys.stderr)
        return 5
    from optipilot.cli import main as cli_main
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    cancel = output / '.desktop-cancel'
    if cancel.exists():
        return 5
    finished = threading.Event()

    def monitor():
        deadline = time.monotonic() + 150
        while not finished.wait(0.05):
            if cancel.exists() or time.monotonic() >= deadline:
                # SIGINT unwinds the existing ProcessRunner finally block, which
                # kills the active tool's process group before the CLI returns.
                os.kill(os.getpid(), signal.SIGINT)
                return

    monitor_thread = threading.Thread(target=monitor, daemon=True)
    monitor_thread.start()
    try:
        return cli_main(['run', '--benchmark', benchmark, '--optimizations', *profiles,
                         '--output', str(output)])
    except KeyboardInterrupt:
        return 5
    finally:
        finished.set()
        monitor_thread.join(timeout=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', action='store_true')
    parser.add_argument('--benchmark')
    parser.add_argument('--optimizations', nargs='+', choices=('O0', 'O2', 'Os'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.probe:
        try:
            result = probe()
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            result = {'run_ready': False, 'missing': [], 'message': str(error)}
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result['run_ready'] else 5
    if not args.benchmark or not args.optimizations or args.output is None:
        parser.error('benchmark, optimizations and output are required')
    return run(args.benchmark, args.optimizations, args.output)


if __name__ == '__main__':
    raise SystemExit(main())
