"""Embed a complete, already validated Windows distribution in a release launcher."""
from pathlib import Path
import hashlib
import re
import sys
import zipfile

CORE = ('Dropen3.exe', 'release-manifest.tsv', 'prerequisites/vc_redist.x64.exe', 'repair.zip')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def create_payload(root, archive, info):
    root, archive, info = map(Path, (root, archive, info))
    if archive.exists() or info.exists():
        raise FileExistsError('Payload output already exists')
    rows = {}
    seen = set()
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or getattr(p, 'is_junction', lambda: False)():
            raise ValueError(f'Linked path: {p}')
        if not p.is_file():
            continue
        name = p.relative_to(root).as_posix()
        if any(not part or part.endswith((' ', '.')) or re.search(r'[\\:\t\r\n<>"|?*]', part) for part in name.split('/')) or name.casefold() in seen:
            raise ValueError(f'Invalid or duplicate path: {name}')
        seen.add(name.casefold())
        rows[name] = p
    if not set(CORE + ('app/Dropen3App.exe',)).issubset(rows):
        raise ValueError('Incomplete Windows release')
    try:
        with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=5, allowZip64=True) as z:
            for name, p in rows.items():
                z.write(p, name, compress_type=zipfile.ZIP_STORED if name == 'repair.zip' else zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:
                raise ValueError('Payload CRC verification failed')
        text = 'internal static class StandaloneInfo {\n'
        text += f'    internal const string PayloadSha256 = "{digest(archive)}";\n'
        text += '    internal static readonly string[,] Core = {\n'
        for name in CORE:
            text += f'        {{ "{name}", "{digest(rows[name])}" }},\n'
        text += '    };\n}\n'
        info.write_text(text, encoding='ascii')
    except Exception:
        archive.unlink(missing_ok=True)
        info.unlink(missing_ok=True)
        raise


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('Usage: create_standalone_payload.py RELEASE_DIR PAYLOAD_ZIP INFO_CS')
    create_payload(*sys.argv[1:])
