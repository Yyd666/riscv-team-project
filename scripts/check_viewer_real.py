"""Generate results UI from new real Linux executions, including refusal states."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.pipeline import load_baseline, run_experiment
from backend.app.reporting.viewer import build_view_data, write_view
from scripts.run_attribution_negatives import run_case


def check(output: Path) -> dict:
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose a new output directory')
    output.mkdir(parents=True)
    _, normal, code = run_experiment(ROOT, output/'success', 'sum_u32', ('O0','O2','Os'),
                                     load_baseline(ROOT), require_attribution=True)
    if code != 0:
        raise ValueError(f'Real success path failed with exit {code}')
    normal_data = build_view_data(normal)
    if len(normal_data['attributions']) != 2 or any(p['document']['status'] != 'complete' for p in normal_data['attributions']):
        raise ValueError('Real success attribution incomplete')
    write_view(normal, output/'success.html')
    _, missing, code = run_experiment(ROOT, output/'missing-o2', 'sum_u32', ('O0',),
                                      load_baseline(ROOT), require_attribution=True)
    if code != 4:
        raise ValueError(f'Expected missing-O2 exit 4, got {code}')
    missing_attributions = build_view_data(missing)['attributions']
    if not missing_attributions or any(p['document']['status'] != 'unavailable' for p in missing_attributions):
        raise ValueError('Missing reference was presented as complete')
    write_view(missing, output/'missing-o2.html')
    negatives = []
    for case, expected in [('unknown_16','partial'), ('missing_symbol','unavailable')]:
        row = run_case(case, output/case)
        if not row['passed'] or row['attribution_status'] != expected:
            raise ValueError(f'Real negative failed: {case}: {row}')
        source = Path(row['result_path'])
        data = build_view_data(source)
        if data['attributions'][0]['document']['status'] != expected:
            raise ValueError('Viewer lost negative status')
        write_view(source, output/(case+'.html'))
        negatives.append({'case': case, 'status': expected, 'passed': True})
    hashes = {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(output.rglob('*')) if p.is_file()}
    result = {'is_mock': False, 'normal_complete': True, 'missing_o2_exit': 4,
              'negative_cases': negatives, 'artifact_sha256': hashes,
              'scope': 'UI integration regression, not additional independent evaluation samples.'}
    (output/'ui-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = check(args.output)
        print(json.dumps({'is_mock': result['is_mock'], 'normal_complete': True,
                          'missing_o2_exit': 4, 'negative_cases': result['negative_cases']}))
    except Exception as error:
        print('FAIL: '+str(error), file=sys.stderr)
        raise SystemExit(1)
