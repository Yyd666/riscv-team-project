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
import sys
import uuid
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = Path(__file__).resolve().parent / "ui" / "index.html"
CACHE = ROOT / "artifacts" / "desktop-cache"
RUN_ROOT = ROOT / "artifacts" / "desktop-runs"
PORTABLE_CATALOG = Path(__file__).resolve().parent / "portable-catalog.json"
# Direct-script, module and packaged launchers all resolve the same trusted source root.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from desktop.data import (metadata, read_result as _read_result, read_text,
                          snapshot, view_payload)
from desktop.runtime import Runs, environment as check_environment

# 让内嵌报告从属于桌面外壳；报告有严格 CSP，因此把这段固定样式计入哈希白名单。
EMBED_CSS = """
:root{--blue:#0f766e;--teal:#0ea5a4;--bg:#f8fafc;--line:#e2e8f0}
html{scrollbar-width:thin;scrollbar-color:#cbd5e1 transparent}
body{background:#f8fafc!important}
.sidebar,.topbar,#overview > .eyebrow,#overview .title-row,#overview .experiment-line,#evidence,footer{display:none!important}
main{margin-left:0!important;max-width:none!important;padding:14px 24px 28px!important}
#overview{margin-top:0!important}
#overview .notice{margin:2px 0 14px!important;border-radius:10px!important;background:#f0fdfa!important;border-color:#99f6e4!important;color:#115e59!important}
section{margin-top:20px!important}
.section-heading{margin:22px 0 12px!important}
.panel,.stat,.rule{border-radius:12px!important;border-color:#e2e8f0!important;box-shadow:0 1px 2px rgba(15,23,42,.03)!important}
.stat:first-child{border-top:3px solid #0ea5a4!important}
.stat:first-child strong,.tab[aria-pressed=true]{color:#0f766e!important}
.tab[aria-pressed=true]{background:#ecfdf5!important;border-color:#99f6e4!important}
tr.selected{background:#f0fdfa!important}
.bar-fill.selected{background:#0f766e!important}
@media(max-width:960px){
  .summary-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}
  .compare-grid,.rule-grid{grid-template-columns:1fr!important}
}
"""


def _window_geometry(screen_w: int, screen_h: int, scale: float = 1.0) -> tuple[int, int, int, int, int, int]:
    """Compute logical window size/position for WinForms AutoScaleMode.Dpi so it fits on screen."""
    factor = max(1.0, float(scale))
    logical_w = max(800, int(round(int(screen_w) / factor)))
    logical_h = max(600, int(round(int(screen_h) / factor)))
    width = min(1380, max(800, logical_w - 80))
    height = min(880, max(580, logical_h - 80))
    min_w = min(920, width)
    min_h = min(620, height)
    x = max(20, (logical_w - width) // 2)
    y = max(20, (logical_h - height) // 2)
    return width, height, x, y, min_w, min_h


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
        "label": "外部开源程序",
        "batch": ROOT / "artifacts/project-delivery/eval-02-evidence/evaluation-96add3de45344eb98bcec357f0aa5bbb",
        "ui": ROOT / "artifacts/ui-view/eval-02",
    },
)


def _experiment(path: Path, group: dict, *, display=None, item_id=None):
    try:
        item = metadata(_read_result(path), path, group, display=display, item_id=item_id)
    except (OSError, ValueError, TypeError):
        return None
    return item


SNAPSHOT_SCRIPT = """(() => {
  const note = document.getElementById('notice');
  note.textContent = '历史快照：未重验当前原始ELF与归因证据；图表仅表示生成时记录。';
  note.classList.add('warn');
  const fix = () => {
    const status = document.getElementById('pair-status');
    status.textContent = status.textContent.replace('归因文件与当前证据已重验', '历史归因快照：当前证据未重验');
  };
  fix();
  document.getElementById('pair-select').addEventListener('change', fix);
})();"""


def _snapshot_html(html):
    digest = base64.b64encode(hashlib.sha256(SNAPSHOT_SCRIPT.encode('utf-8')).digest()).decode('ascii')
    html = re.sub(r'(script-src\s+)([^;\"]+)',
                  lambda m: m[0] + " 'sha256-" + digest + "'", html, count=1)
    return html.replace('</body>', '<script>' + SNAPSHOT_SCRIPT + '</script></body>', 1)


class Api:
    def __init__(self) -> None:
        self._catalog: dict = {}
        self._local_items: list[dict] = []
        self._runs = Runs(ROOT, RUN_ROOT)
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
        ordered = sorted(valid, key=lambda item: item.stat().st_mtime, reverse=True)[:30]
        added_items = []
        for candidate in reversed(ordered):
            entry = self._add_experiment(candidate, display_folder=path.name, refresh=False)
            if entry.get("ok"):
                added_items.append(entry)
        if not added_items:
            return self._add_experiment(ordered[0], display_folder=path.name)
        self.refresh()
        primary = dict(added_items[-1])
        primary['found'] = len(valid)
        primary['added'] = len(added_items)
        return primary

    def _add_experiment(self, result_path: Path, display_folder=None, *, refresh: bool = True) -> dict:
        try:
            result_path = result_path.expanduser().resolve(strict=True)
            data = _read_result(result_path)
            item = metadata(data, result_path, {'key': 'local', 'label': '本地文件夹'},
                display=f"{display_folder or result_path.parent.name} · {data['benchmark_id']}",
                item_id='local:' + hashlib.sha256(str(result_path).encode('utf-8')).hexdigest()[:16])
        except (OSError, ValueError, TypeError) as error:
            return {'ok': False, 'error': f'实验记录读取失败：{error}'}
        self._local_items = [entry for entry in self._local_items if entry['id'] != item['id']]
        self._local_items.append(item)
        if refresh:
            self.refresh()
        return {'ok': True, 'item': item}

    def environment(self) -> dict:
        return {k: v for k, v in check_environment(ROOT).items() if not k.startswith('_')}

    def benchmarks(self) -> list[dict]:
        from backend.app.execution.engine import _load_assets
        from backend.app.execution_types import ExecutionError
        try:
            _, manifest, _, _ = _load_assets(ROOT)
        except (OSError, ValueError, ExecutionError):
            return []
        return [{"id": row["id"], "name": row.get("name", ""), "description": row.get("description", ""),
                 "family": "登记可执行样例", "split": "smoke"}
                for row in manifest['benchmarks']]

    def start_run(self, benchmark: str, profiles: list[str]) -> dict:
        if (not isinstance(benchmark, str) or not isinstance(profiles, list)
                or not profiles or any(type(p) is not str for p in profiles)
                or len(profiles) != len(set(profiles))
                or any(p not in ('O0', 'O2', 'Os') for p in profiles)):
            return {"ok": False, "error": "程序和O0/O2/Os档位参数无效"}
        return self._runs.start(benchmark, profiles)

    def run_status(self, job_id: str) -> dict:
        return self._runs.status(job_id)

    def cancel_run(self, job_id: str) -> dict:
        return self._runs.cancel(job_id)

    def shutdown(self):
        self._runs.shutdown()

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
        refreshed_local = []
        for old in self._local_items:
            item = _experiment(Path(old['result_path']), {"key": "local", "label": "本地文件夹"},
                               display=old['display'], item_id=old['id'])
            if item:
                refreshed_local.append(item)
                experiments.append(item)
        self._local_items = refreshed_local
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
                portable = json.loads(read_text(PORTABLE_CATALOG))
                if not isinstance(portable, dict) or not isinstance(portable.get('experiments'), list):
                    raise ValueError('便携清单必须包含实验列表')
                for raw in portable.get("experiments", []):
                    if not isinstance(raw, dict) or raw.get('group') not in ('m2', 'eval-02'):
                        continue
                    if not isinstance(raw.get('id'), str) or not isinstance(raw.get('ui_path'), str):
                        continue
                    ui = (ROOT / raw['ui_path']).resolve()
                    if not ui.is_relative_to(ROOT) or ui.suffix.lower() != '.html' or not ui.is_file():
                        continue
                    data = snapshot(ui)
                    group = next(g for g in groups if g['key'] == raw['group'])
                    item = metadata(data['experiment'], None, group, item_id=raw['id'])
                    if any(existing['id'] == item['id'] for existing in experiments):
                        continue
                    item.update(ui_path=str(ui), source_ui_path=str(ui),
                                attribution_count=len(data['attributions']))
                    experiments.append(item)
            except (OSError, ValueError, KeyError, TypeError):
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
        from backend.app.reporting.viewer import write_view, render_view
        output = None
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            output = CACHE / (uuid.uuid4().hex + '.html')
            if item.get('portable'):
                data = snapshot(Path(item.get('source_ui_path') or item['ui_path']))
                html = _snapshot_html(render_view(data))
                with output.open('x', encoding='utf-8', newline='') as stream:
                    stream.write(html)
                path = None
            else:
                # Never trust a cached page to validate a live experiment.
                write_view(Path(item['result_path']), output)
                html = read_text(output)
                data = view_payload(html)
                path = Path(item['result_path'])
            current = metadata(data['experiment'], path,
                {'key': item['group'], 'label': item['group_label']},
                item_id=item['id'], display=item['display'])
            current.update(ui_path=str(output), attribution_count=len(data['attributions']),
                result_sha256=data['result_sha256'],
                validation_scope='historical_snapshot' if item.get('portable') else 'current_record_and_supplied_evidence',
                snapshot=bool(item.get('portable')))
            if item.get('portable'):
                current['source_ui_path'] = item.get('source_ui_path') or item['ui_path']
            item.update(current)
            self._prune_cache(keep=30, keep_path=output)
            return {'ok': True, 'generated': True, 'id': item['id'], 'path': str(output),
                    'html': _embed_html(html), 'bytes': len(html.encode('utf-8')), 'item': dict(current)}
        except (OSError, ValueError, KeyError, TypeError) as error:
            if output:
                output.unlink(missing_ok=True)
            return {'ok': False, 'error': f'{type(error).__name__}: {error}', 'id': item['id']}

    @staticmethod
    def _prune_cache(keep: int = 30, keep_path: Path | None = None) -> None:
        try:
            pages = sorted(CACHE.glob('*.html'), key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            return
        protected = keep_path.resolve() if keep_path is not None else None
        retained = 0
        for page in pages:
            try:
                if protected is not None and page.resolve() == protected:
                    retained += 1
                    continue
                if retained < keep:
                    retained += 1
                    continue
                page.unlink(missing_ok=True)
            except OSError:
                continue

    def report(self, experiment_id: str, force: bool = False) -> dict:
        item = self._find(experiment_id)
        if item is None:
            return {'ok': False, 'error': f'unknown experiment: {experiment_id}'}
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


def smoke(experiment: Path | None = None) -> int:
    api = Api()
    if experiment is not None:
        added = api._add_experiment(experiment)
        if not added.get("ok"):
            print(added["error"], file=sys.stderr)
            return 2
    catalog = api.catalog()
    print(json.dumps({
        "count": catalog["count"],
        "groups": [(g["key"], g["count"]) for g in catalog["groups"]],
        "ids": [item["id"] for item in catalog["experiments"]],
    }, ensure_ascii=False))
    if not catalog["experiments"]:
        print("no experiments discovered", file=sys.stderr)
        return 2
    first = added['item']['id'] if experiment is not None else catalog["experiments"][0]["id"]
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
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="validate catalog/report without opening a window")
    parser.add_argument("--debug", action="store_true", help="open pywebview devtools")
    parser.add_argument("--experiment", type=Path, help="open a local result.json; also supports isolated smoke checks")
    args = parser.parse_args()
    if args.smoke:
        return smoke(args.experiment)
    try:
        import webview
    except Exception as error:  # noqa: BLE001
        print(f"pywebview is required: {error}", file=sys.stderr)
        print("Run Start-Desktop.cmd to install or repair desktop dependencies.", file=sys.stderr)
        return 2
    dpi = 96
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        try:
            dpi = ctypes.windll.user32.GetDpiForSystem() or 96
        except Exception:
            dpi = 96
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
    scale = max(1.0, dpi / 96.0)
    width, height, x, y, min_w, min_h = _window_geometry(screen_w, screen_h, scale)
    api = Api()
    if args.experiment is not None:
        added = api._add_experiment(args.experiment)
        if not added.get('ok'):
            print(added['error'], file=sys.stderr)
            return 2
        api._catalog['initial_selection'] = added['item']['id']
    window = webview.create_window(
        "RISC-V OptiPilot",
        str(UI),
        js_api=api,
        width=width,
        height=height,
        x=x,
        y=y,
        min_size=(min_w, min_h),
        background_color="#0f172a",
    )
    window.events.closing += api.shutdown
    try:
        webview.start(debug=args.debug)
    finally:
        api.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
