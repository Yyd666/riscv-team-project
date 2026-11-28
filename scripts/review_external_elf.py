"""Seal an independent, machine-assisted SJS review before reading peer annotations."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def inside(root, relative):
    require(isinstance(relative, str) and relative and '\\' not in relative and ':' not in relative,
            'Invalid evidence path')
    name = PurePosixPath(relative)
    require(not name.is_absolute() and '..' not in name.parts, 'Evidence path escapes its root')
    path = (root / name).resolve(strict=True)
    require(path.is_relative_to(root.resolve()) and path.is_file(), 'Missing or escaping evidence')
    return path


def verify_inputs(root, target):
    root = root.resolve(strict=True)
    manifest = root / 'bundle-sha256.json'
    require(sha(manifest) == target['bundle_manifest_sha256'], 'Pinned input manifest changed')
    hashes = json.loads(manifest.read_bytes())
    require(len(hashes) == target['bundle_files'], 'Input file count changed')
    for relative, digest in hashes.items():
        require(sha(inside(root, relative)) == digest, 'Original evidence hash changed: ' + relative)
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    require(actual == set(hashes) | {'bundle-sha256.json'}, 'Missing or additional input evidence')
    batch_id = target['batch_id']
    require(re.fullmatch(r'evaluation-[a-f0-9]{32}', batch_id) is not None, 'Invalid batch ID')
    batch_root = root / batch_id
    require(sha(batch_root / 'batch.json') == target['batch_sha256'], 'Pinned batch changed')
    require(sha(batch_root / 'corpus.json') == target['corpus_sha256'], 'Pinned corpus changed')
    return batch_root


def policy_terms(reference, candidate):
    """R001 uses a 4-byte instruction baseline (ATTRIBUTION_DESIGN.md)."""
    return (4 * (candidate['kernel_static_instruction_count'] - reference['kernel_static_instruction_count']),
            -2 * (candidate['instructions_16'] - reference['instructions_16']))


def independent_review(reference, inputs, output, target):
    require(sys.platform == 'linux', 'Independent ELF review requires Linux; no mock substitute')
    reference = reference.resolve(strict=True)
    inputs = inputs.resolve(strict=True)
    output = output.resolve()
    require(not output.exists() and not output.is_relative_to(inputs), 'Choose a fresh review output')
    require(not (reference / 'evaluation/external/reviews/yyd-elf-review.md').exists(),
            'Independent reference checkout must precede the peer annotation')
    batch_root = verify_inputs(inputs, target)
    sys.path.insert(0, str(reference))
    from backend.app.execution import ProcessRunner
    from backend.app.execution_types import ExecutionContext
    from scripts.elf_reference import inspect_elf
    from scripts.seal_external_corpus import seal, render

    require(sha(reference / 'evaluation/external/corpus.json') == target['corpus_sha256'],
            'Reference corpus differs from the original input')
    spec = json.loads((reference / 'evaluation/external/spec.json').read_bytes())
    require(render(seal(spec)) == (batch_root / 'corpus.json').read_bytes(),
            'Independent oracle/source/license checks differ from original corpus')
    corpus = json.loads((batch_root / 'corpus.json').read_bytes())
    batch = json.loads((batch_root / 'batch.json').read_bytes())
    entries = {entry['program_id']: entry for entry in corpus['entries']}
    require(set(entries) == {'base58', 'crc32', 'siphash'}, 'Unexpected original programs')
    rows = {row['program_id']: row for row in batch['programs']}
    require(rows.keys() == entries.keys(), 'Original batch coverage differs')
    registry = batch_root / 'registry-repository'
    baseline = json.loads((registry / 'config/baseline.json').read_bytes())
    require(baseline['target']['isa'] == 'rv64gc' and baseline['target']['abi'] == 'lp64d'
            and set(baseline['profiles']) == {'O0', 'O2', 'Os'}, 'Original baseline differs')
    output.mkdir(parents=True)
    record = {
        'schema_version': '0.1.0', 'reviewer_id': 'sjs',
        'method': 'Codex-assisted independent GNU inspection and archived-ELF execution; no natural-person signature asserted',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'batch_id': target['batch_id'], 'producer_commit': target['producer_commit'],
        'reference_commit': target['pre_peer_review_commit'],
        'review_script_commit': os.environ.get('REVIEW_SCRIPT_COMMIT'),
        'review_script_sha256': sha(Path(__file__)),
        'input_manifest_sha256': target['bundle_manifest_sha256'],
        'github_run_id': os.environ.get('GITHUB_RUN_ID'),
        'blind_to_peer_values': True, 'peer_comparison': 'not_started',
        'human_identity_verified': False, 'acceptance_ready': False,
        'profiles': [], 'comparisons': [], 'rerun_cases': 0,
    }
    for program in sorted(entries):
        entry = entries[program]
        original_path = rows[program]['result_path']
        marker = '/' + target['batch_id'] + '/'
        require(original_path.count(marker) == 1, 'Original result path has an ambiguous batch')
        relative = original_path.split(marker, 1)[1]
        # Only use the producer's path to locate bytes; do not read its metric labels before sealing.
        workspace = inside(batch_root, relative).parent
        for profile in ('O0', 'O2', 'Os'):
            elf = workspace / profile / 'program.elf'
            before = sha(elf)
            metrics, reference_disassembly = inspect_elf(elf, include_boundaries=True)
            destination = output / 'evidence' / program / profile
            destination.mkdir(parents=True)
            executable = destination / 'reviewed-program.elf'
            shutil.copyfile(elf, executable)
            executable.chmod(0o700)
            require(sha(executable) == before, 'Executable copy differs from original ELF')
            context = ExecutionContext(destination, time.monotonic() + 120)
            runner = ProcessRunner(context)
            commands = []
            def run(name, argv, timeout=5, stdin=b''):
                result = runner.run(argv, cwd=destination, timeout_s=timeout,
                                    max_output_bytes=1048576, stdin=stdin)
                out, err = destination / (name + '.stdout'), destination / (name + '.stderr')
                out.write_bytes(result.stdout)
                err.write_bytes(result.stderr)
                commands.append({'name': name, 'argv': list(result.argv), 'status': result.status,
                                 'exit_code': result.exit_code,
                                 'stdout': out.relative_to(output).as_posix(), 'stdout_sha256': sha(out),
                                 'stderr': err.relative_to(output).as_posix(), 'stderr_sha256': sha(err)})
                require(result.status == 'completed' and result.exit_code == 0, 'Fresh command failed: ' + name + ' status=' + result.status + ' exit=' + str(result.exit_code))
                return result
            readelf = shutil.which('riscv64-linux-gnu-readelf', path='/usr/bin:/bin')
            objdump = shutil.which('riscv64-linux-gnu-objdump', path='/usr/bin:/bin')
            qemu = shutil.which('qemu-riscv64', path='/usr/bin:/bin')
            require(all((readelf, objdump, qemu)), 'Independent tools unavailable')
            run('header', [readelf, '-h', '-A', '-lW', str(elf)])
            run('sections', [readelf, '-SW', str(elf)])
            run('symbols', [readelf, '-sW', str(elf)])
            disassembly = run('disassembly', [objdump, '-d', '-M', 'no-aliases,numeric',
                                             '--disassemble=kernel', str(elf)])
            require(disassembly.stdout.decode('utf-8') == reference_disassembly,
                    'Fresh independent disassembly changed between measurements')
            run('binutils-version', [readelf, '--version'])
            run('qemu-version', [qemu, '--version'])
            for case in entry['cases']:
                case_root = registry / 'benchmarks' / program / 'cases'
                stdin = case_root / (case['case_id'] + '.in')
                expected = case_root / (case['case_id'] + '.out')
                require(sha(stdin) == case['stdin_sha256'] and sha(expected) == case['expected_stdout_sha256'],
                        'Original registered case binding differs')
                result = run('case-' + case['case_id'],
                             [qemu, '-cpu', baseline['target']['qemu_cpu'], str(executable)], 3, stdin.read_bytes())
                require(result.stdout == expected.read_bytes() and result.stderr == b'',
                        'Archived ELF output differs from independent oracle')
                record['rerun_cases'] += 1
            require(sha(elf) == before, 'Independent review modified the original ELF')
            n16 = metrics['kernel_compressed_instruction_count']
            n32 = metrics['kernel_static_instruction_count'] - n16
            require(metrics['kernel_code_bytes'] == 2 * n16 + 4 * n32
                    and metrics['unclassified_bytes'] == 0, 'Incomplete independent byte coverage')
            record['profiles'].append({'program_id': program, 'optimization': profile,
                                       'elf_sha256': before, **metrics, 'instructions_16': n16,
                                       'instructions_32': n32, 'commands': commands})
    for program in sorted(entries):
        measured = {p['optimization']: p for p in record['profiles'] if p['program_id'] == program}
        old = measured['O2']
        for profile in ('O0', 'Os'):
            new = measured[profile]
            delta_kernel = new['kernel_code_bytes'] - old['kernel_code_bytes']
            quantity, width = policy_terms(old, new)
            delta_text = new['text_section_bytes'] - old['text_section_bytes']
            outside = delta_text - delta_kernel
            require(delta_kernel == quantity + width, 'Independent R001 identity mismatch')
            record['comparisons'].append({'program_id': program, 'candidate_profile': profile,
                'delta_text_bytes': delta_text, 'delta_kernel_bytes': delta_kernel,
                'quantity_component_bytes': quantity, 'width_component_bytes': width,
                'outside_kernel_delta_bytes': outside, 'r001': 'verified', 'r002': 'verified'})
    require(len(record['profiles']) == 9 and len(record['comparisons']) == 6
            and record['rerun_cases'] == 27, 'Independent review coverage incomplete')
    record['completed_at'] = datetime.now(timezone.utc).isoformat()
    review = output / 'sjs-review.json'
    save(review, record)
    review_sha = sha(review)
    save(output / 'seal.json', {'review_sha256': review_sha, 'sealed_at': record['completed_at'],
         'peer_values_read': False, 'review_script_commit': record['review_script_commit'],
         'input_manifest_sha256': record['input_manifest_sha256'],
         'human_identity_verified': False, 'acceptance_ready': False})
    save(output / 'bundle-sha256.json', {p.relative_to(output).as_posix(): sha(p)
         for p in sorted(output.rglob('*')) if p.is_file()})
    print('SJS_REVIEW_SHA256=' + review_sha, flush=True)
    print('SEALED: 9 ELF profiles, 27 fresh QEMU runs, 6 comparisons; peer values not read', flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-root', required=True, type=Path)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--target', required=True, type=Path)
    args = parser.parse_args()
    try:
        independent_review(args.reference_root, args.input, args.output,
                           json.loads(args.target.read_bytes()))
    except Exception as error:
        print('FAIL: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
