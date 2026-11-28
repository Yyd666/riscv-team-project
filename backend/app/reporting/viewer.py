"""Offline results UI. Validation happens in Python before anything is rendered."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile

from .markdown import ReportInputError, load_attribution, validate_result

ASSETS = Path(__file__).with_name('viewer_assets')
MAX_JSON_BYTES = 16 * 1024 * 1024


def _read(path: Path) -> bytes:
    with path.open('rb') as stream:
        content = stream.read(MAX_JSON_BYTES + 1)
    if len(content) > MAX_JSON_BYTES:
        raise ReportInputError('Viewer JSON exceeds the 16 MiB input limit')
    return content


def _resolve_existing_file(path: Path, label: str) -> Path:
    try:
        resolved = path.resolve(strict=True)
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as error:
        raise ReportInputError(f'{label} does not exist or is not a file: {path}') from error
    if not resolved.is_file():
        raise ReportInputError(f'{label} does not exist or is not a file: {path}')
    return resolved


def _read_preview_and_sha256(path: Path, limit: int = 65536) -> tuple[bytes, bool, str]:
    preview = bytearray()
    digest = hashlib.sha256()
    total = 0
    with path.open('rb') as stream:
        while chunk := stream.read(65536):
            digest.update(chunk)
            if len(preview) < limit:
                preview.extend(chunk[:limit - len(preview)])
            total += len(chunk)
    return bytes(preview), total > limit, digest.hexdigest()


def build_view_data(source: Path, attribution_paths: list[Path] | None = None) -> dict:
    """Use the existing schema, selection and real attribution evidence gates."""
    source = _resolve_existing_file(source, 'Experiment')
    raw = _read(source)
    try:
        result = validate_result(json.loads(raw))
    except (ValueError, UnicodeError) as error:
        raise ReportInputError(f'Invalid experiment JSON: {error}') from error
    # Prevent mismatched parsing/binding if an input changed during reading.
    if _read(source) != raw:
        raise ReportInputError('Experiment JSON changed while building the viewer')
    paths = attribution_paths
    if paths is None:
        paths = sorted((source.parent / 'attribution').glob('*/attribution.json'))
    if len(paths) > 3:
        raise ReportInputError('At most three attribution sidecars may be displayed')
    pairs = []
    seen = set()
    inputs = {source: raw}
    for path in paths:
        path = _resolve_existing_file(path, 'Attribution')
        if not path.is_relative_to(source.parent):
            raise ReportInputError('Attribution must stay inside its experiment directory')
        sidecar_raw = _read(path)
        attribution = load_attribution(path, result, raw, workspace=source.parent)
        key = (attribution['reference_profile'], attribution['candidate_profile'])
        if key in seen:
            raise ReportInputError('Duplicate attribution comparison')
        seen.add(key)
        inputs[path] = sidecar_raw
        previews = {}
        if not result['is_mock']:
            for row in attribution['evidence']:
                if row['kind'] not in {'disassembly', 'symbol_table', 'section_table'}:
                    continue
                artifact = (source.parent / row['artifact_path']).resolve()
                if not artifact.is_relative_to(source.parent):
                    raise ReportInputError('Evidence preview escapes experiment directory')
                content, truncated, digest = _read_preview_and_sha256(
                    _resolve_existing_file(artifact, 'Evidence artifact')
                )
                if digest != row['artifact_sha256']:
                    raise ReportInputError('Evidence changed while capturing its preview')
                previews[row['id']] = {
                    'text': content[:65536].decode('utf-8', errors='replace'),
                    'truncated': truncated,
                }
        pairs.append({
            'document': attribution,
            'verification': 'synthetic' if result['is_mock'] else 'evidence_rechecked',
            'source': str(path.relative_to(source.parent)).replace('\\', '/'),
            'sha256': hashlib.sha256(sidecar_raw).hexdigest(),
            'previews': previews,
        })
    for path, content in inputs.items():
        if _read(path) != content:
            raise ReportInputError('Input changed while verifying the viewer')
    return {
        'viewer_version': '0.1.0',
        'experiment': result,
        'result_sha256': hashlib.sha256(raw).hexdigest(),
        'result_filename': source.name,
        'record_validation': 'schema_outputs_and_selection',
        'attributions': pairs,
        'scope': 'Saved-record validation and, where supplied, existing attribution evidence recheck. No new compilation, QEMU execution or independent GNU review was performed by this viewer.',
    }


def render_view(data: dict) -> str:
    template = (ASSETS / 'index.html').read_text(encoding='utf-8')
    css = (ASSETS / 'viewer.css').read_text(encoding='utf-8')
    script = (ASSETS / 'viewer.js').read_text(encoding='utf-8')
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    # JSON is inert data; an untrusted diagnostic may never close its script tag.
    payload = payload.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    payload = payload.replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    def csp_hash(text: str) -> str:
        return base64.b64encode(hashlib.sha256(text.encode('utf-8')).digest()).decode('ascii')
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"script-src 'sha256-{csp_hash(script)}'; style-src 'sha256-{csp_hash(css)}'")
    values = {'__CSP__': policy, '__CSS__': css, '__PAYLOAD__': payload, '__SCRIPT__': script}
    # A single replacement pass avoids interpreting placeholder-looking input data.
    import re
    return re.sub('|'.join(re.escape(key) for key in values), lambda match: values[match[0]], template)


def write_view(source: Path, output: Path, *, attribution_paths: list[Path] | None = None) -> Path:
    source = _resolve_existing_file(source, 'Experiment')
    output = output.resolve()
    if output.suffix.lower() != '.html':
        raise ReportInputError('Viewer output must use the .html extension')
    if output.is_relative_to(source.parent):
        raise ReportInputError('Viewer output must be outside the experiment evidence directory')
    if output.exists():
        raise ReportInputError('Viewer output already exists; choose a new filename')
    data = build_view_data(source, attribution_paths)
    html = render_view(data)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.optipilot-view-', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            stream.write(html)
            stream.flush()
            os.fsync(stream.fileno())
        # Atomic publication with no replacement, even if another writer races us.
        try:
            if os.name == 'nt':
                # Windows rename refuses an existing destination; POSIX rename does not.
                os.rename(temporary, output)
            else:
                os.link(temporary, output)
        except FileExistsError as error:
            raise ReportInputError('Viewer output already exists; choose a new filename') from error
    finally:
        Path(temporary).unlink(missing_ok=True)
    return output
