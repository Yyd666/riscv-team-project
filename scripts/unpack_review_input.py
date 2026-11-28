"""Extract a hash-pinned historical data archive; never execute its contents."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile


def unpack(archive: Path, manifest: dict, output: Path) -> None:
    if output.exists():
        raise ValueError('Extraction output must not exist')
    if archive.stat().st_size != manifest['size_bytes'] or archive.stat().st_size > 4 * 1024 * 1024:
        raise ValueError('Archive size mismatch')
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != manifest['sha256']:
            raise ValueError('Archive SHA-256 mismatch')
    with tarfile.open(archive, 'r:xz') as bundle:
        entries = []
        names, total = set(), 0
        for member in bundle:
            name = PurePosixPath(member.name)
            if (not (member.isfile() or member.isdir()) or name.is_absolute() or '..' in name.parts
                    or '\\' in member.name or ':' in member.name or name.as_posix() in names
                    or not name.parts or name.parts[0] not in
                    {'evidence', 'reviews', 'SHA256SUMS.json', 'source-manifest.json'}):
                raise ValueError('Unsafe or duplicate archive entry: ' + member.name)
            names.add(name.as_posix())
            total += member.size
            if len(names) > 5000 or total > 256 * 1024 * 1024:
                raise ValueError('Archive extraction limit exceeded')
            if member.isfile():
                entries.append(member)
        # All members checked before the first write. No extractall, symlinks or path traversal.
        output.mkdir(parents=True)
        for member in entries:
            target = output.joinpath(*PurePosixPath(member.name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.extractfile(member) as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination, 65536)
    original = output / 'evidence/original-batch/batch.json'
    if hashlib.sha256(original.read_bytes()).hexdigest() != manifest['original_batch_sha256']:
        raise ValueError('Original batch binding mismatch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    unpack(args.archive, json.loads(args.manifest.read_bytes()), args.output)
