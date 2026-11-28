"""Bounded-memory SHA-256 helpers compatible with Python 3.10+."""
import hashlib
from pathlib import Path
from typing import BinaryIO


def sha256_stream(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b''):
        digest.update(chunk)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    with path.open('rb') as stream:
        return sha256_stream(stream)
