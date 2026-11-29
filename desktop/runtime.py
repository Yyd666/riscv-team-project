"""Bounded desktop launch, environment checks and cooperative Linux cancellation."""
from __future__ import annotations

from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import uuid

MAX_OUTPUT = 1024 * 1024
WINDOWS_PROBE_TIMEOUT_S = 30
LINUX_PROBE_TIMEOUT_S = 8


def linux_path(path: Path) -> str:
    path = path.resolve()
    if sys.platform != 'win32':
        return str(path)
    if len(path.drive) != 2 or path.drive[1] != ':':
        raise ValueError('WSL执行需要本地盘符路径，不支持UNC目录')
    return '/mnt/' + path.drive[0].lower() + '/' + '/'.join(path.parts[1:])


def environment(root: Path) -> dict:
    distro = os.environ.get('OPTIPILOT_WSL_DISTRO', 'Ubuntu-Dev')
    backend = 'wsl' if sys.platform == 'win32' else 'linux'
    result = {'wsl': False, 'distro': distro, 'backend': backend, 'run_ready': False}
    if sys.platform == 'win32':
        wsl = shutil.which('wsl.exe')
        if not wsl:
            return dict(result, message='找不到wsl.exe；可以浏览报告，运行需要WSL2')
        result['wsl'] = True
        python = os.environ.get('OPTIPILOT_WSL_PYTHON') or 'python3'
        try:
            prefix = [wsl, '-d', distro, '--cd', linux_path(root), '--exec', python]
        except ValueError as error:
            return dict(result, message=str(error))
    elif sys.platform == 'linux':
        prefix = [sys.executable]
    else:
        return dict(result, message='真实执行仅支持Linux/WSL2；当前为浏览模式')
    timeout = WINDOWS_PROBE_TIMEOUT_S if sys.platform == 'win32' else LINUX_PROBE_TIMEOUT_S
    result['probe_timeout_s'] = timeout
    deadline = time.monotonic() + timeout

    def probe(command):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout)
        process = subprocess.run([*command, '-B', '-m', 'desktop.worker', '--probe'],
            cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=remaining,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)
        if time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired(command, timeout)
        checked = json.loads(process.stdout.decode('utf-8', errors='replace'))
        if not isinstance(checked, dict):
            raise ValueError('环境检查未返回对象')
        return process, checked

    try:
        process, checked = probe(prefix)
        if (sys.platform == 'win32' and not os.environ.get('OPTIPILOT_WSL_PYTHON')
                and not (process.returncode == 0 and checked.get('run_ready') is True)):
            candidates = checked.get('suggested_pythons', [checked.get('suggested_python')])
            seen = {prefix[-1]}
            for candidate in candidates[:4] if isinstance(candidates, list) else []:
                if (not isinstance(candidate, str) or not candidate.startswith('/')
                        or '\x00' in candidate or candidate in seen):
                    continue
                seen.add(candidate)
                alt_prefix = [wsl, '-d', distro, '--cd', linux_path(root), '--exec', candidate]
                try:
                    alt_proc, alt_checked = probe(alt_prefix)
                except (OSError, ValueError):
                    continue
                if alt_proc.returncode == 0 and alt_checked.get('run_ready') is True:
                    prefix, process, checked = alt_prefix, alt_proc, alt_checked
                    break
        result.update(run_ready=process.returncode == 0 and checked.get('run_ready') is True,
                      message=str(checked.get('message', '环境检查失败'))[:2000],
                      missing=checked.get('missing', []), python=checked.get('python', prefix[-1]))
    except subprocess.TimeoutExpired:
        result.update(error_code='ENVIRONMENT_TIMEOUT',
            message=f'环境检查超时（{timeout}秒）；首次启动可能较慢，请点击“重试环境”。已保存的报告仍可查看。')
    except (OSError, ValueError) as error:
        result['message'] = f'执行环境不可用（{backend}/{distro}）：{type(error).__name__}；请检查发行版、Python依赖和工具链'
    if result['run_ready']:
        result['_prefix'] = prefix
    return result


class Runs:
    def __init__(self, root: Path, output: Path):
        self.root, self.output = root, output
        self.lock = threading.Lock()
        self.records = {}
        self.closed = False

    def start(self, benchmark: str, profiles: list[str]) -> dict:
        from backend.app.execution.engine import _load_assets, validate_request
        from backend.app.execution_types import ExecutionRequest, ExecutionError
        with self.lock:
            if self.closed or any(r['status'] in ('running', 'cancelling') for r in self.records.values()):
                return {'ok': False, 'error': '已有实验运行或正在取消，请等待清理完成'}
        try:
            _, manifest, _, _ = _load_assets(self.root)
            validate_request(ExecutionRequest(benchmark, tuple(profiles)), manifest)
        except (ExecutionError, TypeError, ValueError) as error:
            return {'ok': False, 'error': str(error)}
        checked = environment(self.root)
        if not checked['run_ready']:
            return {'ok': False, 'error': checked['message'], 'environment': checked}
        with self.lock:
            if self.closed or any(r['status'] in ('running', 'cancelling') for r in self.records.values()):
                return {'ok': False, 'error': '已有实验运行或正在取消，请等待清理完成'}
            job_id = uuid.uuid4().hex
            directory = self.output / f"{benchmark}-{datetime.now():%Y%m%d-%H%M%S}-{job_id[:8]}"
            try:
                directory.mkdir(parents=True)
                argv = [*checked['_prefix'], '-B', '-m', 'desktop.worker', '--benchmark', benchmark,
                        '--optimizations', *profiles, '--output', linux_path(directory)]
                process = subprocess.Popen(argv, cwd=self.root, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except (OSError, ValueError) as error:
                return {'ok': False, 'error': str(error)}
            record = {'process': process, 'status': 'running', 'exit_code': None,
                      'run_dir': str(directory), 'result_path': None, 'log': deque(maxlen=600),
                      'cancel_requested': False, 'output_limit': False, 'timed_out': False}
            self.records[job_id] = record
            thread = threading.Thread(target=self._watch, args=(record,), daemon=True)
            record['thread'] = thread
            thread.start()
        return {'ok': True, 'job_id': job_id, 'run_dir': str(directory), 'command': argv}

    def _request_cancel(self, record):
        (Path(record['run_dir']) / '.desktop-cancel').touch(exist_ok=True)
        record['cancel_requested'] = True
        record['status'] = 'cancelling'

    def _watch(self, record):
        process = record['process']
        reader_error = []

        def read():
            total = 0
            try:
                with (Path(record['run_dir']) / 'desktop-output.log').open('wb') as log:
                    read_chunk = getattr(process.stdout, 'read1', process.stdout.read)
                    while chunk := read_chunk(4096):
                        room = MAX_OUTPUT - total
                        saved = chunk[:max(0, room)]
                        log.write(saved)
                        total += len(saved)
                        with self.lock:
                            record['log'].append(saved.decode('utf-8', errors='replace'))
                            if total >= MAX_OUTPUT:
                                record['output_limit'] = True
                                self._request_cancel(record)
                                break
            except OSError as error:
                reader_error.append(str(error))

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        started, cancelling_at = time.monotonic(), None
        while process.poll() is None:
            with self.lock:
                if time.monotonic() - started > 170 and not record['cancel_requested']:
                    record['timed_out'] = True
                    try:
                        self._request_cancel(record)
                    except OSError:
                        pass
                cancelling = record['cancel_requested'] or record['timed_out']
            if cancelling:
                cancelling_at = cancelling_at or time.monotonic()
                if time.monotonic() - cancelling_at > 10:
                    process.kill()
                    break
            time.sleep(0.05)
        code = process.wait()
        reader.join(timeout=2)
        if process.stdout is not None:
            process.stdout.close()
        candidates = sorted(Path(record['run_dir']).glob('exec-*/result.json'))
        with self.lock:
            record['exit_code'] = code
            record['result_path'] = str(candidates[0]) if len(candidates) == 1 else None
            if record['output_limit'] or record['timed_out'] or reader_error:
                record['status'] = 'failed'
                record['log'].append('桌面执行超时、输出超限或日志读取失败；不计为成功')
            elif record['cancel_requested']:
                record['status'] = 'cancelled'
            else:
                record['status'] = 'completed' if code == 0 and len(candidates) == 1 else 'failed'

    def status(self, job_id):
        with self.lock:
            record = self.records.get(job_id)
            if record is None:
                return {'ok': False, 'error': '未知运行任务'}
            return {'ok': True, **{k: record[k] for k in
                    ('status', 'exit_code', 'run_dir', 'result_path')},
                    'log': ''.join(list(record['log'])[-160:])}

    def cancel(self, job_id):
        with self.lock:
            record = self.records.get(job_id)
            if record is None:
                return {'ok': False, 'error': '未知运行任务'}
            if record['status'] not in ('running', 'cancelling'):
                return {'ok': True, 'status': record['status']}
            try:
                self._request_cancel(record)
            except OSError as error:
                return {'ok': False, 'error': str(error)}
            return {'ok': True, 'status': 'cancelling'}

    def shutdown(self):
        with self.lock:
            self.closed = True
            records = list(self.records.values())
            for record in records:
                if record['status'] in ('running', 'cancelling'):
                    try:
                        self._request_cancel(record)
                    except OSError:
                        pass
        deadline = time.monotonic() + 12
        for record in records:
            thread = record.get('thread')
            if thread:
                thread.join(timeout=max(0, deadline - time.monotonic()))
