"""Repairable desktop setup and visible startup diagnostics."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]


def requirements(root: Path) -> dict:
    pins = {}
    for name in ('requirements-foundation.txt', 'desktop/requirements-desktop.txt'):
        for line in (root / name).read_text(encoding='utf-8').splitlines():
            line = line.split('#', 1)[0].strip()
            if line:
                package, version = line.split('==', 1)
                pins[package] = version
    return pins


def ready(python: Path, pins: dict) -> bool:
    if not python.is_file():
        return False
    check = (
        "import sys,json,importlib.metadata as m; pins=json.loads(sys.argv[1]); "
        "assert sys.version_info >= (3,10); "
        "assert all(m.version(k)==v for k,v in pins.items()); "
        "import jsonschema,rfc3339_validator,webview"
    )
    try:
        result = subprocess.run([str(python), '-B', '-c', check, json.dumps(pins)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=15, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def prepare(root: Path = ROOT) -> Path:
    env = root / '.venv-desktop'
    python = env / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    pins = requirements(root)
    if not python.is_file():
        print('[OptiPilot] 正在创建桌面专用Python环境...', flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    if not ready(python, pins):
        print('[OptiPilot] 正在安装或修复桌面依赖，需要联网；失败后可再次启动重试。', flush=True)
        process = subprocess.run([str(python), '-m', 'pip', 'install',
            '--disable-pip-version-check', '-r', str(root / 'requirements-foundation.txt'),
            '-r', str(root / 'desktop/requirements-desktop.txt')],
            cwd=root, timeout=300, check=False)
        if process.returncode or not ready(python, pins):
            raise RuntimeError('桌面依赖尚未就绪；检查上述错误后重新双击启动器。')
    return python


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--console', action='store_true')
    args, desktop_args = parser.parse_known_args(argv)
    if sys.version_info < (3, 10):
        print('需要Python 3.10或更新版本', file=sys.stderr)
        return 3
    try:
        python = prepare()
        command = [str(python), '-X', 'utf8', '-B', '-m', 'desktop.app', *desktop_args]
        if args.console or '--smoke' in desktop_args:
            return subprocess.run(command, cwd=ROOT, check=False).returncode
        log = ROOT / 'artifacts/desktop-launch.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open('ab') as stream:
            stream.write(('\nLaunch ' + datetime.now().isoformat() + '\n').encode('utf-8'))
            stream.flush()
            process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                stdout=stream, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            return 0
        if code:
            print(f'桌面启动失败（exit={code}）；诊断日志：{log}', file=sys.stderr)
        return code
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f'[OptiPilot] {error}', file=sys.stderr)
        return 5


if __name__ == '__main__':
    raise SystemExit(main())
