"""Compare a previously sealed SJS review with the unchanged peer record."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.review_external_elf import inside, policy_terms, require, save, sha, verify_inputs


def peer_rows(text):
    profiles, comparisons = {}, {}
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        cells = [cell.strip().strip('`') for cell in line.strip('|').split('|')]
        if cells[0] not in {'base58', 'crc32', 'siphash'}:
            continue
        if len(cells) == 9:
            key = (cells[0], cells[1])
            require(key not in profiles, 'Duplicate peer profile')
            bounds = re.fullmatch(r'0x([0-9a-f]+)\.\.0x([0-9a-f]+)', cells[5])
            counts = re.fullmatch(r'(\d+)/(\d+)', cells[6])
            require(bounds is not None and counts is not None, 'Unsupported peer count/boundary format')
            profiles[key] = {
                'elf_sha256': cells[2], 'text_section_bytes': int(cells[3]),
                'kernel_code_bytes': int(cells[4]), 'kernel_start': int(bounds[1], 16),
                'kernel_end': int(bounds[2], 16), 'displayed_first_count': int(counts[1]),
                'displayed_second_count': int(counts[2]),
                'kernel_compressed_instruction_count': int(cells[7]), 'binding': cells[8],
            }
        elif len(cells) == 6:
            require(cells[1] in {'O2→O0', 'O2→Os'}, 'Unsupported peer comparison')
            key = (cells[0], cells[1].split('→')[1])
            require(key not in comparisons, 'Duplicate peer comparison')
            comparisons[key] = dict(status=cells[2], byte_error=int(cells[3]),
                                    r001=cells[4], r002=cells[5])
        else:
            raise ValueError('Unexpected peer table shape')
    expected = {(p, o) for p in ('base58', 'crc32', 'siphash') for o in ('O0', 'O2', 'Os')}
    require(set(profiles) == expected, 'Peer profile coverage incomplete')
    require(set(comparisons) == {(p, o) for p, o in expected if o != 'O2'},
            'Peer comparison coverage incomplete')
    return profiles, comparisons


def compare(original, sealed, target, peer, output):
    require(not output.exists(), 'Comparison output must be new; do not rewrite a review')
    original, sealed = original.resolve(strict=True), sealed.resolve(strict=True)
    require(not output.resolve().is_relative_to(original) and not output.resolve().is_relative_to(sealed),
            'Comparison output must stay outside the original and sealed evidence')
    require(sha(sealed / 'sjs-review.json') == target['sjs_review_sha256'], 'Pinned SJS record changed')
    require(sha(sealed / 'seal.json') == target['sjs_seal_sha256'], 'Pinned SJS seal changed')
    seal = json.loads((sealed / 'seal.json').read_bytes())
    require(seal['review_sha256'] == target['sjs_review_sha256'] and seal['peer_values_read'] is False,
            'SJS result was not sealed before peer comparison')
    hashes = json.loads((sealed / 'bundle-sha256.json').read_bytes())
    for name, digest in hashes.items():
        require(sha(inside(sealed, name)) == digest, 'Sealed tool evidence changed: ' + name)
    require({p.relative_to(sealed).as_posix() for p in sealed.rglob('*') if p.is_file()}
            == set(hashes) | {'bundle-sha256.json'}, 'Sealed evidence membership changed')
    batch_root = verify_inputs(original, target)
    require(sha(peer) == target['peer_record_sha256'], 'Signed peer record changed')
    opened = datetime.now(timezone.utc).isoformat()
    require(datetime.fromisoformat(seal['sealed_at']) < datetime.fromisoformat(opened),
            'Peer comparison must follow sealing')
    peer_text = peer.read_text(encoding='utf-8')
    peers, peer_comparisons = peer_rows(peer_text)
    require('| 32/16 指令 |' in peer_text, 'Peer header changed; review its semantics explicitly')
    sjs = json.loads((sealed / 'sjs-review.json').read_bytes())
    require(sjs['batch_id'] == target['batch_id'] and len(sjs['profiles']) == 9
            and len(sjs['comparisons']) == 6 and sjs['rerun_cases'] == 27, 'Incomplete SJS review')
    batch = json.loads((batch_root / 'batch.json').read_bytes())
    workspaces = {row['program_id']: inside(batch_root, row['result_path'].split(
        '/' + target['batch_id'] + '/', 1)[1]).parent for row in batch['programs']}
    disagreements, profiles, comparisons, convention_differences = [], [], [], []
    supplements = []

    def check(key, field, observed, expected):
        if observed != expected:
            disagreements.append({'item': list(key), 'field': field,
                                  'observed': observed, 'expected_from_sealed_sjs': expected})

    for row in sjs['profiles']:
        key = row['program_id'], row['optimization']
        other = peers[key]
        workspace = workspaces[key[0]]
        result_path = workspace / 'result.json'
        result = json.loads(result_path.read_bytes())
        variant = next(v for v in result['variants'] if v['optimization'] == key[1])
        require(row['kernel_code_bytes'] == 2 * row['instructions_16'] + 4 * row['instructions_32']
                and row['unclassified_bytes'] == 0, 'Invalid sealed byte decomposition')
        for field in ('elf_sha256', 'text_section_bytes', 'kernel_code_bytes', 'kernel_start',
                      'kernel_end', 'kernel_compressed_instruction_count'):
            check(key, 'peer.' + field, other[field], row[field])
        check(key, 'peer.count_first_is_total', other['displayed_first_count'],
              row['kernel_static_instruction_count'])
        check(key, 'peer.count_second_is_16bit', other['displayed_second_count'], row['instructions_16'])
        check(key, 'peer.binding', other['binding'], '一致')
        check(key, 'producer.correctness', variant['status'], 'passed')
        for field in ('elf_file_bytes', 'text_section_bytes', 'kernel_code_bytes',
                      'kernel_static_instruction_count', 'kernel_compressed_instruction_count'):
            check(key, 'producer.' + field, variant['metrics'][field], row[field])
        elf = workspace / key[1] / 'program.elf'
        check(key, 'original.elf_sha256', sha(elf), row['elf_sha256'])
        original_files = {}
        for name in ('readelf-header.txt', 'readelf-sections.txt', 'readelf-symbols.txt',
                     'objdump-kernel.txt', 'size.txt', 'record.json'):
            path = workspace / key[1] / 'analysis' / name
            original_files[name] = {'path': path.relative_to(original).as_posix(), 'sha256': sha(path)}
        profiles.append({'program_id': key[0], 'profile': key[1],
                         'total_instructions': row['kernel_static_instruction_count'],
                         'instructions_16': row['instructions_16'], 'instructions_32': row['instructions_32'],
                         'unclassified_bytes': row['unclassified_bytes'], 'numeric_comparison': 'see_disagreements'})
        supplements.append({'program_id': key[0], 'profile': key[1],
                            'elf_path': elf.relative_to(original).as_posix(), 'elf_sha256': row['elf_sha256'],
                            'original_producer_outputs': original_files,
                            'fresh_sjs_outputs': row['commands'],
                            'unclassified_bytes_from_sealed_sjs': row['unclassified_bytes'],
                            'not_a_reconstruction_of_yyd_private_script': True})
    for row in sjs['comparisons']:
        key = row['program_id'], row['candidate_profile']
        measured = {p['optimization']: p for p in sjs['profiles'] if p['program_id'] == key[0]}
        quantity, width = policy_terms(measured['O2'], measured[key[1]])
        require(quantity + width == row['delta_kernel_bytes'], 'Published R001 formula does not reconcile')
        corrected = dict(row, quantity_component_bytes=quantity, width_component_bytes=width)
        for field in ('quantity_component_bytes', 'width_component_bytes'):
            if row[field] != corrected[field]:
                convention_differences.append({'item': list(key), 'field': field,
                    'original_sealed_value': row[field], 'published_policy_value': corrected[field]})
        path = workspaces[key[0]] / 'attribution' / ('O2-' + key[1]) / 'attribution.json'
        attr = json.loads(path.read_bytes())
        other = peer_comparisons[key]
        for field, value in {'status': 'complete', 'byte_error': 0, 'r001': 'verified', 'r002': 'verified'}.items():
            check(key, 'peer.' + field, other[field], value)
        check(key, 'producer.status', attr['status'], 'complete')
        require(attr['experiment_json_sha256'] == sha(workspaces[key[0]] / 'result.json'),
                'Original attribution/result binding changed')
        deltas = {'kernel_delta_bytes': 'delta_kernel_bytes',
                  'instruction_count_term_bytes': 'quantity_component_bytes',
                  'encoding_width_term_bytes': 'width_component_bytes',
                  'text_delta_bytes': 'delta_text_bytes', 'outside_kernel_delta_bytes': 'outside_kernel_delta_bytes'}
        for field, measured in deltas.items():
            check(key, 'producer.' + field, attr['deltas'][field], corrected[measured])
        check(key, 'producer.unclassified_term_bytes', attr['deltas']['unclassified_term_bytes'], 0)
        for rule in ('R001', 'R002'):
            item = next(r for r in attr['rules'] if r['rule_id'] == rule)
            check(key, 'producer.' + rule, item['status'], row[rule.lower()])
        comparisons.append({'program_id': key[0], 'candidate_profile': key[1], **other,
                            'original_attribution': path.relative_to(original).as_posix(),
                            'original_attribution_sha256': sha(path), 'policy_deltas_from_sealed_counts': corrected})
    report = {
        'schema_version': '0.1.0', 'batch_id': target['batch_id'], 'peer_read_started_at': opened,
        'sjs_review_sha256': target['sjs_review_sha256'], 'sjs_seal_sha256': target['sjs_seal_sha256'],
        'peer_record_sha256': target['peer_record_sha256'], 'sjs_sealed_at': seal['sealed_at'],
        'numeric_disagreements': disagreements, 'profiles': profiles, 'comparisons': comparisons,
        'sealed_convention_differences': convention_differences,
        'policy_reconciliation': {'formula': 'delta_C = 4*delta_N - 2*delta_N16 + delta_U',
            'source': 'docs/ATTRIBUTION_DESIGN.md:18-28 at pre-peer commit d48f830',
            'note': 'The initial seal used the equivalent 2*delta_N+2*delta_N32 identity. '
                    'Its counts and bytes are unchanged; its named R001 components are not the published convention. '
                    'This post-seal supplement derives the published terms from sealed counts; it does not rewrite the seal.'},
        'documentation_issues': [{'id': 'D001', 'affected_profiles': 9,
            'original_header': '32/16 指令', 'observed_semantics': 'total instructions / 16-bit instructions',
            'supplement': '16-bit and 32-bit counts are listed separately; original signed record is unchanged',
            'peer_acknowledgement': 'pending'},
            {'id': 'D002', 'affected_comparisons': 6,
             'issue': 'Initial SJS sealed components used a different byte-accounting convention',
             'resolution': 'Published 4*delta_N/-2*delta_N16 terms derived transparently from unchanged sealed counts',
             'original_seal_preserved': True}],
        'technical_review': 'completed', 'human_signoff_sjs': 'not_asserted',
        'external_human_review': 'not_assessed', 'human_identity_verified': False,
        'official_upload_verified': False, 'acceptance_ready': False,
    }
    output.mkdir(parents=True)
    save(output / 'comparison.json', report)
    save(output / 'evidence-supplement.json', {
        'schema_version': '0.1.0', 'batch_id': target['batch_id'],
        'original_input_manifest_sha256': target['bundle_manifest_sha256'],
        'sjs_review_sha256': target['sjs_review_sha256'], 'profiles': supplements,
        'provenance_note': 'Original producer outputs and fresh SJS measurements are distinct. '
                           'No new yyd signature or private-script output is asserted.'})
    print(f"Compared 9 profiles and 6 comparisons; numerical disagreements={len(disagreements)}; D001 pending peer acknowledgement")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', required=True, type=Path)
    parser.add_argument('--sealed', required=True, type=Path)
    parser.add_argument('--target', required=True, type=Path)
    parser.add_argument('--peer', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--check-record', type=Path,
                        help='Check the committed comparison, except the time of this replay')
    parser.add_argument('--check-supplement', type=Path)
    args = parser.parse_args()
    try:
        report = compare(args.original, args.sealed, json.loads(args.target.read_bytes()), args.peer, args.output)
        if args.check_record:
            expected = json.loads(args.check_record.read_bytes())
            actual = dict(report)
            expected.pop('peer_read_started_at', None)
            actual.pop('peer_read_started_at', None)
            require(expected == actual, 'Committed comparison differs from the pinned evidence replay')
        if args.check_supplement:
            expected = json.loads(args.check_supplement.read_bytes())
            actual = json.loads((args.output / 'evidence-supplement.json').read_bytes())
            require(expected == actual, 'Committed supplement differs from the pinned evidence replay')
        return 1 if report['numeric_disagreements'] else 0
    except (ValueError, OSError, KeyError, StopIteration) as error:
        print('FAIL: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
