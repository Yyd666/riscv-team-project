"""RISC-V OptiPilot 本地桌面外壳。

分析流水线和 HTML 查看器保持原样；本模块只提供 pywebview 原生窗口、
实验浏览、报告生成/内嵌预览，以及通过 WSL2 启动真实实验。
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import json
import re
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = Path(__file__).resolve().parent / "ui" / "index.html"
CACHE = ROOT / "artifacts" / "desktop-cache"
RUN_ROOT = ROOT / "artifacts" / "desktop-runs"
CORPUS = ROOT / "evaluation" / "corpus.json"
PORTABLE_CATALOG = Path(__file__).resolve().parent / "portable-catalog.json"
WSL_DISTRO = "Ubuntu-Dev"
_PROFILE_CHOICES = ("O0", "O2", "Os")
_RUN_LOCK = threading.Lock()
_RUNS: dict[str, dict] = {}

# 让内嵌报告从属于桌面外壳；报告有严格 CSP，因此把这段固定样式计入哈希白名单。
EMBED_CSS = """
.sidebar{display:none!important}
main{margin-left:0!important;max-width:none!important;padding:0 28px 28px!important}
.topbar{display:none!important}
#overview > .eyebrow, #overview .title-row, .eyebrow{display:none!important}
#overview{margin-top:0!important}
#overview .notice, #overview .experiment-line, #evidence, footer{display:none!important}
section{margin-top:20px!important}
"""


def _embed_html(html: str) -> str:
    if "optipilot-embed-style" in html:
        return html
    digest = base64.b64encode(hashlib.sha256(EMBED_CSS.encode("utf-8")).digest()).decode("ascii")
    match = re.search(r"style-src\s+([^;\"]+)", html)
    if match:
        html = html[:match.end(1)] + f" 'sha256-{digest}'" + html[match.end(1):]
    style = f'<style id="optipilot-embed-style">{EMBED_CSS}</style>'
    return html.replace("</head>", style + "</head>", 1)

# 固定实验分组：M2 与 EVAL-02 的目录和已生成页面目录
GROUPS = (
    {
        "key": "m2",
        "label": "M2 原 12 程序",
        "batch": ROOT / "artifacts/m2-independent-ci/40464387344/evaluation-57a711959d304f51a127584cde5bfcaf",
        "ui": ROOT / "artifacts/ui-view/m2",
    },
    {
        "key": "eval-02",
        "label": "EVAL-02 外部来源",
        "batch": ROOT / "artifacts/project-delivery/eval-02-evidence/evaluation-96add3de45344eb98bcec357f0aa5bbb",
        "ui": ROOT / "artifacts/ui-view/eval-02",
    },
)


def _read_result(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _experiment(path: Path, group: dict, *, display: str | None = None,
                item_id: str | None = None) -> dict | None:
    try:
        data = _read_result(path)
    except (OSError, ValueError):
        return None
    program = str(data.get("benchmark_id") or path.parent.name)
    variants = data.get("variants") or []
    profiles = [str(v.get("optimization", "?")) for v in variants]
    statuses = {str(v.get("optimization", "?")): str(v.get("status", "?")) for v in variants}
    ui_dir = group.get("ui")
    ui = ui_dir / f"{program}.html" if ui_dir else None
    selection = (data.get("selection") or {}).get("optimization")
    selected = next((v for v in variants if v.get("optimization") == selection), None)
    selected_metrics = (selected or {}).get("metrics") or {}
    all_runs = [run for variant in variants for run in (variant.get("runs") or [])]
    o2 = next((v for v in variants if v.get("optimization") == "O2"), None)
    o2_text = ((o2 or {}).get("metrics") or {}).get("text_section_bytes")
    text_bytes = selected_metrics.get("text_section_bytes")
    compare_delta = text_bytes - o2_text if isinstance(text_bytes, int) and isinstance(o2_text, int) else None
    return {
        "id": item_id or program,
        "display": display or program.replace("_", " "),
        "program": program,
        "group": group["key"],
        "group_label": group["label"],
        "experiment_id": data.get("experiment_id", ""),
        "is_mock": bool(data.get("is_mock", False)),
        "created_at": data.get("created_at", ""),
        "profiles": profiles,
        "statuses": statuses,
        "selection": selection,
        "text_section_bytes": text_bytes,
        "kernel_code_bytes": selected_metrics.get("kernel_code_bytes"),
        "instruction_count": selected_metrics.get("kernel_static_instruction_count"),
        "compressed_instruction_count": selected_metrics.get("kernel_compressed_instruction_count"),
        "cases_total": len(all_runs),
        "cases_passed": sum(1 for run in all_runs if run.get("status") == "passed"),
        "compare_delta": compare_delta,
        "attribution_count": len(list((path.parent / "attribution").glob("*/attribution.json"))),
        "result_path": str(path),
        "ui_path": str(ui) if ui is not None and ui.is_file() else "",
    }


# 把 Windows 路径转换成 WSL2 可执行的 /mnt/<盘符>/... 路径
def _linux_path(path: Path) -> str:
    path = path.resolve()
    if sys.platform != "win32":
        return str(path)
    drive = path.drive.rstrip(":").lower()
    return "/mnt/" + drive + "/" + "/".join(path.parts[1:])


class Api:
    def __init__(self) -> None:
        self._catalog: dict = {}
        self._local_items: list[dict] = []
        self.refresh()

    def choose_folder(self) -> str | None:
        """打开系统文件夹选择器，返回绝对路径。"""
        try:
            import webview
            window = next(iter(webview.windows), None)
            if window is None:
                return None
            selected = window.create_file_dialog(webview.FOLDER_DIALOG, allow_multiple=False)
        except Exception:
            return None
        if not selected:
            return None
        return str(selected[0] if isinstance(selected, (list, tuple)) else selected)

    def analyze_folder(self, folder: str) -> dict:
        """分析用户选择的本地实验目录；要求目录中存在 result.json。"""
        path = Path(folder).expanduser().resolve()
        if not path.is_dir():
            return {"ok": False, "error": f"不是文件夹：{path}"}
        candidates = []
        direct = path / "result.json"
        if direct.is_file():
            candidates.append(direct)
        candidates.extend(path.glob("experiments/*/result.json"))
        candidates.extend(path.glob("*/result.json"))
        candidates.extend(path.glob("*/*/result.json"))
        candidates = list(dict.fromkeys(candidates))
        valid = []
        for candidate in candidates:
            try:
                data = _read_result(candidate)
            except (OSError, ValueError):
                continue
            if data.get("benchmark_id") and data.get("variants"):
                valid.append(candidate)
        if not valid:
            return {"ok": False, "error": "该文件夹没有可分析的 result.json 实验记录。请选择实验目录，或先用“运行”生成实验。"}
        result_path = max(valid, key=lambda item: item.stat().st_mtime)
        local_group = {"key": "local", "label": "本地文件夹", "ui": None}
        result_data = _read_result(result_path)
        item = _experiment(
            result_path, local_group,
            display=f"{path.name} · {result_data.get('benchmark_id', result_path.parent.name)}",
            item_id="local:" + hashlib.sha256(str(result_path).encode("utf-8")).hexdigest()[:16],
        )
        if item is None:
            return {"ok": False, "error": "result.json 读取失败"}
        self._local_items = [entry for entry in self._local_items if entry["id"] != item["id"]]
        self._local_items.append(item)
        self.refresh()
        return {"ok": True, "item": item, "found": len(valid)}

    def environment(self) -> dict:
        wsl = shutil.which("wsl.exe") or shutil.which("wsl")
        return {"wsl": bool(wsl), "distro": WSL_DISTRO, "run_ready": bool(wsl)}

    def benchmarks(self) -> list[dict]:
        try:
            data = json.loads(CORPUS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [
            {
                "id": str(entry["program_id"]),
                "family": str(entry.get("family", "")),
                "split": str(entry.get("split", "")),
            }
            for entry in data.get("entries", [])
        ]

    # 校验登记程序和档位后，在后台线程启动 WSL2 真实编译/QEMU 任务
    def start_run(self, benchmark: str, profiles: list[str]) -> dict:
        targets = {item["id"] for item in self.benchmarks()}
        if benchmark not in targets:
            return {"ok": False, "error": f"未登记的程序：{benchmark}"}
        profiles = [str(item) for item in profiles]
        if not profiles or len(set(profiles)) != len(profiles) or any(
            item not in _PROFILE_CHOICES for item in profiles
        ):
            return {"ok": False, "error": "优化档位必须是 O0/O2/Os 的非空组合"}
        wsl = shutil.which("wsl.exe") or shutil.which("wsl")
        if not wsl:
            return {"ok": False, "error": "找不到 wsl.exe；运行实验需要 WSL2"}
        run_name = f"{benchmark}-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        run_dir = RUN_ROOT / run_name
        try:
            run_dir.mkdir(parents=True)
        except OSError as error:
            return {"ok": False, "error": str(error)}
        linux_root = _linux_path(ROOT)
        linux_run = _linux_path(run_dir)
        command = (
            f"cd {shlex.quote(linux_root)} && exec python3 -m optipilot run "
            f"--benchmark {shlex.quote(benchmark)} "
            f"--optimizations {' '.join(profiles)} "
            f"--output {shlex.quote(linux_run)}"
        )
        argv = [wsl, "-d", WSL_DISTRO, "--", "bash", "-lc", command]
        try:
            process = subprocess.Popen(
                argv,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as error:
            return {"ok": False, "error": str(error)}
        job_id = uuid.uuid4().hex
        record = {
            "process": process,
            "status": "running",
            "exit_code": None,
            "run_dir": str(run_dir),
            "result_path": None,
            "command": " ".join(argv),
            "log": deque(maxlen=600),
        }
        with _RUN_LOCK:
            _RUNS[job_id] = record
        threading.Thread(target=self._watch_run, args=(job_id,), daemon=True).start()
        return {"ok": True, "job_id": job_id, "run_dir": str(run_dir), "command": command}

    def _watch_run(self, job_id: str) -> None:
        with _RUN_LOCK:
            record = _RUNS.get(job_id)
        if not record:
            return
        process = record["process"]
        try:
            if process.stdout is not None:
                for line in process.stdout:
                    with _RUN_LOCK:
                        record["log"].append(line.rstrip())
            code = process.wait()
        except OSError as error:
            with _RUN_LOCK:
                record["status"] = "failed"
                record["log"].append(f"process error: {error}")
            return
        result_path = None
        try:
            candidates = sorted(Path(record["run_dir"]).rglob("result.json"))
            if candidates:
                result_path = str(candidates[0])
        except OSError:
            pass
        with _RUN_LOCK:
            record["exit_code"] = code
            record["result_path"] = result_path
            record["status"] = "completed" if code == 0 else "failed"
            if code == 0 and result_path:
                record["log"].append(f"result={result_path}")

    def run_status(self, job_id: str) -> dict:
        with _RUN_LOCK:
            record = _RUNS.get(job_id)
            if not record:
                return {"ok": False, "error": "未知运行任务"}
            return {
                "ok": True,
                "status": record["status"],
                "exit_code": record["exit_code"],
                "run_dir": record["run_dir"],
                "result_path": record["result_path"],
                "log": "\n".join(list(record["log"])[-160:]),
            }

    def cancel_run(self, job_id: str) -> dict:
        with _RUN_LOCK:
            record = _RUNS.get(job_id)
            if not record:
                return {"ok": False, "error": "未知运行任务"}
            process = record["process"]
            record["status"] = "cancelled"
        try:
            process.terminate()
        except OSError as error:
            return {"ok": False, "error": str(error)}
        return {"ok": True, "status": "cancelled"}

    def refresh(self) -> dict:
        groups = []
        experiments = []
        for group in GROUPS:
            batch = group["batch"]
            entries = []
            if batch.is_dir():
                for result_path in sorted((batch / "experiments").glob("*/result.json")):
                    item = _experiment(result_path, group)
                    if item is not None:
                        entries.append(item)
                        experiments.append(item)
            groups.append({
                "key": group["key"],
                "label": group["label"],
                "count": len(entries),
                "batch": str(batch),
            })
        desktop_group = {"key": "desktop", "label": "桌面运行", "ui": None}
        desktop_entries = []
        if RUN_ROOT.is_dir():
            result_paths = sorted(
                RUN_ROOT.rglob("result.json"),
                key=lambda path: path.stat().st_mtime,
                reverse=True,
            )
            for result_path in result_paths:
                run_dir = result_path.parent.parent
                try:
                    data = _read_result(result_path)
                except (OSError, ValueError):
                    continue
                program = str(data.get("benchmark_id") or result_path.parent.name)
                display = f"{program.replace('_', ' ')} · {run_dir.name[-8:]}"
                item = _experiment(
                    result_path, desktop_group,
                    display=display, item_id=f"desktop:{run_dir.name}:{program}",
                )
                if item is not None:
                    desktop_entries.append(item)
                    experiments.append(item)
        groups.append({
            "key": "desktop",
            "label": "桌面运行",
            "count": len(desktop_entries),
            "batch": str(RUN_ROOT),
        })
        for item in self._local_items:
            experiments.append(item)
        groups.append({
            "key": "local",
            "label": "本地文件夹",
            "count": len(self._local_items),
            "batch": "",
        })
        # 教师版/便携包没有原批次 result.json 时，读取预生成页面清单；
        # 即使已经打开了一个本地文件夹，也保留 15 个预生成报告。
        has_registered = any(item["group"] in ("m2", "eval-02") for item in experiments)
        if not has_registered and PORTABLE_CATALOG.is_file():
            try:
                portable = json.loads(PORTABLE_CATALOG.read_text(encoding="utf-8"))
                for raw in portable.get("experiments", []):
                    ui = ROOT / raw["ui_path"]
                    if not ui.is_file():
                        continue
                    if any(existing["id"] == raw["id"] for existing in experiments):
                        continue
                    item = dict(raw)
                    item["ui_path"] = str(ui)
                    item["result_path"] = ""
                    item["portable"] = True
                    experiments.append(item)
            except (OSError, ValueError):
                pass
            for group in groups:
                if group["key"] in ("m2", "eval-02"):
                    group["count"] = sum(1 for item in experiments if item["group"] == group["key"])
        self._catalog = {
            "project_root": str(ROOT),
            "groups": groups,
            "experiments": experiments,
            "count": len(experiments),
            "portable": any(item.get("portable") for item in experiments),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        return self._catalog

    def catalog(self) -> dict:
        return self._catalog

    def _find(self, experiment_id: str) -> dict | None:
        for item in self._catalog.get("experiments", []):
            if item["id"] == experiment_id:
                return item
        return None

    def _generate(self, item: dict) -> dict:
        from backend.app.reporting.viewer import write_view

        CACHE.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{item['group']}-{item['id']}-{int(time.time() * 1000)}")
        output = CACHE / f"{safe}.html"
        try:
            write_view(Path(item["result_path"]), output)
            html = _embed_html(output.read_text(encoding="utf-8"))
        except Exception as error:  # noqa: BLE001 - surface a useful desktop error
            return {
                "ok": False,
                "error": f"{type(error).__name__}: {error}",
                "traceback": traceback.format_exc(limit=4),
                "id": item["id"],
            }
        item["ui_path"] = str(output)
        return {
            "ok": True,
            "generated": True,
            "id": item["id"],
            "path": str(output),
            "html": html,
            "bytes": len(html.encode("utf-8")),
        }

    def report(self, experiment_id: str, force: bool = False) -> dict:
        item = self._find(experiment_id)
        if item is None:
            return {"ok": False, "error": f"unknown experiment: {experiment_id}"}
        path = Path(item["ui_path"]) if item.get("ui_path") else None
        if path is not None and path.is_file() and (not force or item.get("portable")):
            try:
                html = _embed_html(path.read_text(encoding="utf-8"))
            except OSError as error:
                return {"ok": False, "error": str(error)}
            return {
                "ok": True,
                "generated": False,
                "id": item["id"],
                "path": str(path),
                "html": html,
                "bytes": len(html.encode("utf-8")),
            }
        return self._generate(item)

    def open_in_browser(self, experiment_id: str) -> dict:
        result = self.report(experiment_id)
        if not result.get("ok"):
            return result
        webbrowser.open(Path(result["path"]).as_uri())
        return {"ok": True, "path": result["path"]}

    def reveal(self, experiment_id: str) -> dict:
        item = self._find(experiment_id)
        if item is None:
            return {"ok": False, "error": f"unknown experiment: {experiment_id}"}
        result = self.report(experiment_id)
        if not result.get("ok"):
            return result
        target = Path(result["path"]).parent
        try:
            if sys.platform == "win32":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                webbrowser.open(target.as_uri())
        except OSError as error:
            return {"ok": False, "error": str(error)}
        return {"ok": True, "path": str(target)}

    def open_project(self) -> dict:
        try:
            if sys.platform == "win32":
                os.startfile(str(ROOT))  # type: ignore[attr-defined]
            else:
                webbrowser.open(ROOT.as_uri())
        except OSError as error:
            return {"ok": False, "error": str(error)}
        return {"ok": True, "path": str(ROOT)}


def smoke() -> int:
    api = Api()
    catalog = api.catalog()
    print(json.dumps({
        "count": catalog["count"],
        "groups": [(g["key"], g["count"]) for g in catalog["groups"]],
        "ids": [item["id"] for item in catalog["experiments"]],
    }, ensure_ascii=False))
    if not catalog["experiments"]:
        print("no experiments discovered", file=sys.stderr)
        return 2
    first = catalog["experiments"][0]["id"]
    result = api.report(first)
    print(json.dumps({
        "report_id": first,
        "ok": result.get("ok"),
        "generated": result.get("generated"),
        "bytes": result.get("bytes"),
        "path": result.get("path"),
        "error": result.get("error"),
    }, ensure_ascii=False))
    return 0 if result.get("ok") else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="validate catalog/report without opening a window")
    parser.add_argument("--debug", action="store_true", help="open pywebview devtools")
    args = parser.parse_args()
    if args.smoke:
        return smoke()
    try:
        import webview
    except Exception as error:  # noqa: BLE001
        print(f"pywebview is required: {error}", file=sys.stderr)
        print("Install: .venv-foundation\\Scripts\\python.exe -m pip install -r desktop\\requirements-desktop.txt", file=sys.stderr)
        return 2
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    if not UI.is_file():
        print(f"desktop UI file is missing: {UI}", file=sys.stderr)
        return 2
    screen_w, screen_h = 1440, 900
    if sys.platform == "win32":
        try:
            screen_w = ctypes.windll.user32.GetSystemMetrics(0)
            screen_h = ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            pass
    width = min(1280, max(1000, screen_w - 200))
    height = min(840, max(700, screen_h - 160))
    x = max(20, (screen_w - width) // 2)
    y = max(20, (screen_h - height) // 2)
    api = Api()
    webview.create_window(
        "RISC-V OptiPilot",
        str(UI),
        js_api=api,
        width=width,
        height=height,
        x=x,
        y=y,
        min_size=(1080, 700),
        background_color="#0f172a",
    )
    webview.start(debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
