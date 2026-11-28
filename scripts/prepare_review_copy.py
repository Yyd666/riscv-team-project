"""Create an explicitly derived review copy without changing frozen evidence."""
from pathlib import Path, PurePosixPath
import argparse
import copy
import json
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.evidence_hashes import sha256_file as sha


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def relative_name(name):
    if not isinstance(name, str) or not name:
        raise ValueError('Empty evidence path')
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
        raise ValueError('Invalid relative evidence path: ' + name)
    return path.as_posix()


def local_file(root, relative):
    path = (root / relative_name(relative)).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('Evidence escapes its directory: ' + relative)
    return path


def strip_batch_prefix(location, batch_id):
    if location.startswith('/'):
        marker = '/' + batch_id + '/'
        if location.count(marker) != 1:
            raise ValueError('Unrecognized original absolute path: ' + location)
        location = location.split(marker, 1)[1]
    return relative_name(location)


def relocate(package_root, output, validate=False):
    package_root = package_root.resolve(strict=True)
    output = output.resolve()
    if output.is_relative_to(package_root):
        raise ValueError('Derived output must be outside the original input directory')
    if output.exists():
        raise ValueError('Output must not exist; choose a new directory: ' + str(output))
    if validate and sys.platform == 'linux':
        # Check optional GNU-validator dependencies before creating a derived copy.
        try:
            from scripts.validate_reviews import validate_reviews, ReviewError
        except ImportError as error:
            print('FAIL: GNU review dependency unavailable: ' + str(error), file=sys.stderr)
            return 5
    original_root = package_root / 'evidence/original-batch'
    batch = load(original_root / 'batch.json')
    batch_id = batch['batch_id']
    manifest = batch['artifact_sha256']
    if 'batch.json' in manifest:
        raise ValueError('Cannot relocate a self-listed batch document')
    source_files = {}
    for name, expected in manifest.items():
        path = local_file(original_root, name)
        if sha(path) != expected:
            raise ValueError('Original artifact hash mismatch: ' + name)
        source_files[name] = path

    derived = copy.deepcopy(batch)
    mappings = []
    workspaces = {}
    for row in derived['programs']:
        original_path = row['result_path']
        relative = strip_batch_prefix(original_path, batch_id)
        if relative not in manifest or PurePosixPath(relative).name != 'result.json':
            raise ValueError('Result not in frozen artifact manifest: ' + relative)
        if row['program_id'] in workspaces:
            raise ValueError('Duplicate program ID')
        workspaces[row['program_id']] = PurePosixPath(relative).parent
        row['result_path'] = str((output / 'batch' / relative).resolve())
        mappings.append({'document': 'batch.json', 'program_id': row['program_id'],
                         'field': 'result_path', 'original': original_path, 'derived': row['result_path']})

    reviews = {}
    reference_count = 0
    for filename in ('reviewer-a.json', 'reviewer-b.json'):
        original_review = load(package_root / 'reviews' / filename)
        review = copy.deepcopy(original_review)
        if review['batch_id'] != batch_id:
            raise ValueError('Review targets a different batch')
        for program in review['programs']:
            workspace = workspaces[program['program_id']]
            for profile, annotation in program['profiles'].items():
                if profile not in ('O0', 'O2', 'Os'):
                    raise ValueError('Unexpected profile')
                prefix = (workspace / profile).as_posix() + '/'
                elf_relative = prefix + 'program.elf'
                if annotation['elf_sha256'] != manifest.get(elf_relative):
                    raise ValueError('Annotation ELF does not match frozen evidence')
                seen = set()
                for index, reference in enumerate(annotation['evidence']):
                    # Preserve descriptions while relocating only the file location.
                    location = reference.split('#', 1)[0].split(': ', 1)[0]
                    suffix = reference[len(location):]
                    relative = strip_batch_prefix(location, batch_id)
                    if not relative.startswith(prefix) or relative not in manifest:
                        raise ValueError('Reference outside its reviewed profile: ' + reference)
                    seen.add(relative)
                    relocated = relative + suffix
                    annotation['evidence'][index] = relocated
                    reference_count += 1
                    if relocated != reference:
                        mappings.append({'document': filename, 'program_id': program['program_id'],
                                         'profile': profile, 'index': index,
                                         'original': reference, 'derived': relocated})
                required = {prefix + x for x in ('program.elf', 'analysis/readelf-symbols.txt',
                                                'analysis/readelf-sections.txt', 'analysis/objdump-kernel.txt')}
                if not required <= seen:
                    raise ValueError('Missing required profile evidence')
        # Reject any accidental edit to a label, identity, date, signoff or metric.
        untouched = copy.deepcopy(review)
        for program, old_program in zip(untouched['programs'], original_review['programs']):
            for profile in program['profiles']:
                program['profiles'][profile]['evidence'] = old_program['profiles'][profile]['evidence']
        if untouched != original_review:
            raise ValueError('Non-path review content changed')
        reviews[filename] = review

    adjudication = local_file(package_root / 'reviews', 'adjudication.json')
    adjudication_sha = sha(adjudication)
    output.mkdir(parents=True)
    batch_dir = output / 'batch'
    batch_dir.mkdir()
    for name, source in source_files.items():
        target = batch_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if sha(target) != manifest[name]:
            raise ValueError('Copied artifact hash mismatch: ' + name)
    save(batch_dir / 'batch.json', derived)
    review_dir = output / 'reviews'
    review_dir.mkdir()
    for name, review in reviews.items():
        save(review_dir / name, review)
    shutil.copyfile(adjudication, review_dir / 'adjudication.json')
    if sha(review_dir / 'adjudication.json') != adjudication_sha:
        raise ValueError('Adjudication changed')

    command = [sys.executable, str(ROOT / 'scripts/validate_reviews.py'),
               '--corpus', str(batch_dir / 'corpus.json'), '--batch', str(batch_dir / 'batch.json'),
               '--review-a', str(review_dir / 'reviewer-a.json'),
               '--review-b', str(review_dir / 'reviewer-b.json'),
               '--adjudication', str(review_dir / 'adjudication.json')]
    record = {
        'derived_copy_only': True, 'relocation_checked': True,
        'batch_id': batch_id, 'copied_artifacts': len(manifest),
        'review_evidence_references_checked': reference_count,
        'relocated_result_paths': len(workspaces),
        'relocated_annotation_paths': sum(x['document'].startswith('reviewer-') for x in mappings),
        'original_documents_sha256': {
            'batch.json': sha(original_root / 'batch.json'),
            **{name: sha(package_root / 'reviews' / name)
               for name in ('reviewer-a.json', 'reviewer-b.json', 'adjudication.json')},
        },
        'derived_batch_sha256': sha(batch_dir / 'batch.json'),
        'mappings': mappings, 'full_gnu_review_validated': False,
        'human_identity_verified': False, 'acceptance_ready': False,
        'validation_command': command,
        'scope': 'Path relocation and stored-byte checks only unless full_gnu_review_validated is true. Derived reviews are not new annotations or new signatures. Regenerate after moving this directory or changing operating system.',
    }
    code = 0
    if validate:
        if sys.platform != 'linux':
            record['validation_error'] = 'Full review requires Linux/WSL2, jsonschema and preinstalled RISC-V GNU binutils; no Windows or mock substitute was used.'
            code = 5
        else:
            try:
                result_data = validate_reviews(
                    batch_dir / 'corpus.json', batch_dir / 'batch.json',
                    review_dir / 'reviewer-a.json', review_dir / 'reviewer-b.json',
                    review_dir / 'adjudication.json')
                if (result_data.get('human_identity_verified') is not False
                        or result_data.get('acceptance_ready') is not False
                        or result_data.get('machine_evidence_checked') is not True):
                    raise ValueError('Unexpected acceptance claim or incomplete GNU check')
                record['full_gnu_review_validated'] = True
                record['full_validation_result'] = result_data
                record['full_validation_exit_code'] = 0
                save(output / 'full-validation.json', result_data)
            except (OSError, ValueError, ReviewError) as error:
                record['validation_error'] = str(error)
                record['full_validation_exit_code'] = code = 3
    save(output / 'relocation.json', record)
    print(json.dumps({k: v for k, v in record.items() if k not in ('mappings', 'validation_command')}, ensure_ascii=False))
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True, help='Original evidence/reviews input directory')
    parser.add_argument('--output', type=Path, required=True, help='New directory for a derived review copy')
    parser.add_argument('--validate', action='store_true', help='Also run the unchanged GNU review validator on Linux/WSL2')
    args = parser.parse_args()
    try:
        return relocate(args.package_root, args.output, args.validate)
    except (OSError, ValueError, KeyError) as error:
        print('FAIL: ' + str(error), file=sys.stderr)
        return 3


if __name__ == '__main__':
    raise SystemExit(main())
