"""Audit a newly executed formal batch and, optionally, frozen historical reviews."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.execution.engine import atomic_json
from backend.app.reporting.viewer import ASSETS, write_view
from scripts.evidence_hashes import sha256_file as sha
from scripts.evaluate_attribution import evaluate
from scripts.prepare_review_copy import relocate
from scripts.render_evaluation_report import render
from scripts.validate_reviews import _corpus_ids, _validate_batch


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def expected_counts(corpus: dict, baseline: dict, policy: dict) -> dict:
    entries = corpus['entries']
    profiles = set(baseline['profiles'])
    reference = baseline['comparison_reference']
    candidates, rules = policy['candidate_profiles'], policy['required_rules']
    # The evaluator still supports only this fixed protocol. More cases are allowed;
    # adding profiles/rules requires changing the evaluation protocol, not relaxing this gate.
    require(profiles == {'O0', 'O2', 'Os'} and reference == policy['reference_profile'] == 'O2'
            and set(candidates) == profiles - {reference} and len(candidates) == 2
            and set(rules) == {'R001', 'R002'} and len(rules) == 2,
            'Unsupported config/baseline.json or config/attribution-policy.json protocol')
    require(bool(entries) and all(entry.get('cases') for entry in entries),
            'evaluation/corpus.json must register cases for every program')
    count = len(entries)
    comparisons = count * len(candidates)
    return {
        'program_count': count, 'attempted_variants': count * len(profiles),
        'passed_variants': count * len(profiles),
        'executed_cases': sum(len(entry['cases']) for entry in entries) * len(profiles),
        'failed_cases': 0, 'comparison_count': comparisons,
        'independent_byte_error_denominator': comparisons,
        'byte_error_exact_rate': 1.0, 'claimed_verified_rules': comparisons * len(rules),
        'independently_correct_verified_rules': comparisons * len(rules),
    }


def check_summary(summary: dict, corpus: dict, baseline: dict, policy: dict) -> dict:
    metrics = summary['metrics']
    expected = expected_counts(corpus, baseline, policy)
    for key, value in expected.items():
        require(metrics.get(key) == value, f'Unexpected {key}: observed={metrics.get(key)!r}, expected={value!r}'
                ' from evaluation/corpus.json cases and config/baseline.json / attribution-policy.json')
    require(summary.get('automated_checks_passed') is True, 'Independent GNU checks failed')
    require(summary.get('formal_ineligible_programs') == [], 'Batch is not formally eligible')
    require(summary.get('missing_programs') == [], 'Missing registered programs')
    require(summary.get('acceptance_ready') is False, 'Unexpected final acceptance claim')
    require(summary.get('independent_human_review') == 'not_assessed',
            'Old annotations must not be reassigned to a new batch')
    return expected


def compare_batches(old_path: Path, new_path: Path) -> list[dict]:
    """Record differences, without requiring cross-toolchain ELF hashes to match."""
    def results(path):
        batch = json.loads(path.read_bytes())
        return {row['program_id']: (Path(row['result_path']), json.loads(Path(row['result_path']).read_bytes()))
                for row in batch['programs']}
    old, new = results(old_path), results(new_path)
    require(old.keys() == new.keys(), 'Historical/current corpus IDs differ')
    comparison = []
    for program in sorted(old):
        old_result, before = old[program]
        new_result, after = new[program]
        require(before['source_sha256'] == after['source_sha256'], f'{program}: source changed')
        require(before['inputs'] == after['inputs'], f'{program}: input snapshot changed')
        previous = {v['optimization']: v for v in before['variants']}
        current = {v['optimization']: v for v in after['variants']}
        require(previous.keys() == current.keys() == {'O0', 'O2', 'Os'}, 'Profile mismatch')
        for profile in ('O0', 'O2', 'Os'):
            a, b = previous[profile], current[profile]
            # Paths belong to different experiments; only hashes/measurements are comparable.
            comparison.append({'program_id': program, 'optimization': profile,
                               'old_elf_sha256': sha(old_result.parent / profile / 'program.elf'),
                               'new_elf_sha256': sha(new_result.parent / profile / 'program.elf'),
                               'elf_equal': sha(old_result.parent / profile / 'program.elf')
                                            == sha(new_result.parent / profile / 'program.elf'),
                               'old_metrics': a['metrics'], 'new_metrics': b['metrics'],
                               'metrics_equal': a['metrics'] == b['metrics']})
    return comparison


def audit(output: Path, historical_root: Path | None = None) -> dict:
    require(sys.platform == 'linux', 'Real reproduction review requires Linux/WSL2')
    output = output.resolve(strict=True)
    corpus = ROOT / 'evaluation/corpus.json'
    paths = list(output.glob('evaluation-*/batch.json'))
    require(len(paths) == 1, 'Expected exactly one new formal batch')
    batch_path = paths[0]
    destinations = ['evaluation-summary.json', 'evaluation-report.md', 'reproduction.json',
                    'ui', 'historical-review', 'historical-comparison.json', 'bundle-sha256.json']
    require(not any((output / name).exists() for name in destinations),
            'Audit outputs already exist; choose a fresh run directory')
    batch_sha = sha(batch_path)
    ids = _corpus_ids(corpus)
    batch, rows = _validate_batch(corpus, batch_path, ids)
    require(batch.get('all_passed') is True and batch.get('completed') is True,
            'Formal execution did not complete successfully')
    require(batch.get('acceptance_ready') is False, 'Unexpected batch acceptance claim')
    implementation = json.loads((batch_path.parent / 'implementation.json').read_bytes())
    require(implementation['modified_files'] == [], 'Runtime implementation has uncommitted edits')
    frozen = json.loads((batch_path.parent / 'corpus.json').read_bytes())
    if 'license_file' in frozen:
        notice = batch_path.parent / 'registry-repository/LICENSE'
        require(sha(notice) == frozen['license_sha256'], 'License binding mismatch')
        require((batch_path.parent / 'implementation/evaluation/LICENSE').read_bytes()
                == notice.read_bytes(), 'Implementation license snapshot mismatch')
    summary = evaluate(corpus, batch_path.parent / 'experiments')
    baseline = json.loads((ROOT / 'config/baseline.json').read_bytes())
    policy = json.loads((ROOT / 'config/attribution-policy.json').read_bytes())
    expected = check_summary(summary, frozen, baseline, policy)
    atomic_json(output / 'evaluation-summary.json', summary)
    (output / 'evaluation-report.md').write_text(render(summary), encoding='utf-8')
    ui = {}
    for program, row in sorted(rows.items()):
        page = write_view(Path(row['result_path']), output / 'ui' / f'{program}.html')
        ui[program] = {'path': page.relative_to(output).as_posix(), 'sha256': sha(page)}
    assets = {p.relative_to(ROOT).as_posix(): sha(p)
              for p in sorted(ASSETS.rglob('*')) if p.is_file()}
    for relative, digest in assets.items():
        require(sha(batch_path.parent / 'implementation' / relative) == digest,
                'Rendered UI assets differ from the frozen implementation')
    require(len(ui) == len(ids), 'UI does not cover the registered corpus')
    require(assets, 'Missing UI asset binding')
    record = {
        'implementation_commit': implementation['git_commit'],
        'github_repository': os.environ.get('GITHUB_REPOSITORY'),
        'github_run_id': os.environ.get('GITHUB_RUN_ID'),
        'event_sha': os.environ.get('GITHUB_SHA'),
        'batch_id': batch['batch_id'], 'batch_sha256': batch_sha,
        'corpus_sha256': batch['corpus_sha256'], 'metrics': summary['metrics'],
        'expected_metrics': expected,
        'expectation_sources_sha256': {name: sha(ROOT / name) for name in
            ('evaluation/corpus.json', 'config/baseline.json', 'config/attribution-policy.json')},
        'verified_manifest_files': len(batch['artifact_sha256']),
        'ui': ui, 'ui_source_sha256': assets, 'automated_checks_passed': True,
        'historical_review': {'status': 'not_run'},
        'new_batch_human_review': 'not_assessed', 'human_identity_verified': False,
        'official_upload_verified': False, 'acceptance_ready': False,
    }
    if historical_root is not None:
        derived = output / 'historical-review'
        require(relocate(historical_root, derived, validate=True) == 0,
                'Historical review failed; see relocation.json')
        relocation = json.loads((derived / 'relocation.json').read_bytes())
        require(relocation['full_gnu_review_validated'] is True, 'GNU review was not executed')
        differences = compare_batches(derived / 'batch/batch.json', batch_path)
        atomic_json(output / 'historical-comparison.json', differences)
        record['historical_review'] = {
            'status': 'passed', 'batch_id': relocation['batch_id'],
            'original_documents_sha256': relocation['original_documents_sha256'],
            'result': relocation['full_validation_result'],
            'metrics_equal_profiles': sum(row['metrics_equal'] for row in differences),
            'elf_equal_profiles': sum(row['elf_equal'] for row in differences),
            'compared_profiles': len(differences),
            'scope': 'Original annotations checked only against original ELF bytes; not new human review.',
        }
    require(sha(batch_path) == batch_sha, 'Audit modified the new batch document')
    atomic_json(output / 'reproduction.json', record)
    # Original/derived evidence remains external to Git; this inventory travels with the CI artifact.
    inventory = {p.relative_to(output).as_posix(): sha(p) for p in sorted(output.rglob('*'))
                 if p.is_file() and not any(x.startswith('.') for x in p.relative_to(output).parts)}
    atomic_json(output / 'bundle-sha256.json', inventory)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--historical-root', type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.output, args.historical_root)
    except Exception as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 1
    print(json.dumps({k: v for k, v in result.items() if k != 'ui'}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
