"""Validated desktop metadata and explicitly unverified historical snapshots."""
from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path

from backend.app.reporting.markdown import ReportInputError, validate_result

MAX_BYTES = 16 * 1024 * 1024
SNAPSHOT_SCOPE = (
    "历史HTML快照：仅校验内嵌记录结构、登记输出和推荐规则；"
    "没有重验当前原始ELF或归因证据。图表表示快照生成时记录，不能替代独立复核或比赛验收。"
)


def read_text(path: Path) -> str:
    with path.open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ReportInputError('桌面输入超过16 MiB上限')
    return raw.decode('utf-8')


def read_result(path: Path) -> dict:
    return dict(validate_result(json.loads(read_text(path))))


def metadata(data: dict, path: Path | None, group: dict, *, item_id=None, display=None) -> dict:
    variants = data['variants']
    selection = data.get('selection') or {}
    optimization = selection.get('optimization')
    selected = next((v for v in variants if v['optimization'] == optimization), {})
    metrics = selected.get('metrics') or {}
    o2 = next((v for v in variants if v['optimization'] == 'O2'), {})
    o2_text = (o2.get('metrics') or {}).get('text_section_bytes')
    size = metrics.get('text_section_bytes')
    runs = [r for v in variants for r in v['runs']]
    planned = len(data['inputs']) * len(variants)
    return {
        'id': item_id or data['benchmark_id'],
        'display': display or data['benchmark_id'].replace('_', ' '),
        'program': data['benchmark_id'], 'group': group['key'], 'group_label': group['label'],
        'experiment_id': data['experiment_id'], 'is_mock': data['is_mock'],
        'corpus_version': data['corpus_version'], 'baseline_version': data['baseline_version'],
        'baseline_config_sha256': data['baseline_config_sha256'],
        'created_at': data['created_at'], 'profiles': [v['optimization'] for v in variants],
        'statuses': {v['optimization']: v['status'] for v in variants},
        'selection': optimization, 'text_section_bytes': size,
        'kernel_code_bytes': metrics.get('kernel_code_bytes'),
        'instruction_count': metrics.get('kernel_static_instruction_count'),
        'compressed_instruction_count': metrics.get('kernel_compressed_instruction_count'),
        'cases_total': planned, 'cases_executed': len(runs),
        'cases_passed': sum(r['status'] == 'passed' for r in runs),
        'configurations_total': len(variants),
        'configurations_passed': sum(v['status'] == 'passed' for v in variants),
        'compare_delta': size - o2_text if type(size) is int and type(o2_text) is int else None,
        'attribution_count': len(list((path.parent / 'attribution').glob('*/attribution.json'))) if path else 0,
        'result_path': str(path) if path else '', 'ui_path': '',
        'portable': path is None, 'snapshot': path is None,
    }


class _Payload(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.active = False
        self.parts = []
        self.count = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'script' and attrs.get('id') == 'view-data':
            self.count += 1
            self.active = True

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, value):
        if self.active:
            self.parts.append(value)


def view_payload(html: str) -> dict:
    parser = _Payload()
    parser.feed(html)
    if parser.count != 1:
        raise ReportInputError('HTML必须包含唯一的OptiPilot结果数据')
    data = json.loads(''.join(parser.parts))
    if not isinstance(data, dict):
        raise ReportInputError('HTML结果数据必须是对象')
    validate_result(data.get('experiment'))
    return data


def snapshot(path: Path) -> dict:
    """Re-render data using trusted assets; never execute a supplied HTML script."""
    from jsonschema import Draft202012Validator, FormatChecker
    # Only schema/binding validation is possible without original raw evidence.
    # In particular, do not call load_attribution or assert evidence_rechecked.
    data = view_payload(read_text(path))
    experiment = data['experiment']
    pairs = data.get('attributions')
    if not isinstance(pairs, list) or len(pairs) > 3:
        raise ReportInputError('快照归因清单无效')
    schema = json.loads((Path(__file__).resolve().parents[1] / 'contracts/attribution.schema.json').read_bytes())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    seen = set()
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ReportInputError('快照归因项必须是对象')
        doc = pair.get('document')
        errors = list(validator.iter_errors(doc))
        if errors:
            raise ReportInputError('快照归因不符合Schema: ' + errors[0].message)
        key = (doc['reference_profile'], doc['candidate_profile'])
        if (key in seen or doc['experiment_id'] != experiment['experiment_id']
                or doc['is_mock'] != experiment['is_mock']
                or doc['experiment_json_sha256'] != data.get('result_sha256')):
            raise ReportInputError('快照归因绑定不一致')
        seen.add(key)
        pair['verification'] = 'snapshot_unverified'
    data['scope'] = SNAPSHOT_SCOPE
    data['record_validation'] = 'snapshot_schema_outputs_and_selection_only'
    data['desktop_snapshot'] = True
    data['desktop_snapshot_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    return data
