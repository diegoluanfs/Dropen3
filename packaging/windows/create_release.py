"""Create deterministic file identities and an offline repair archive for the frozen app."""
from __future__ import annotations
import argparse
import hashlib
import re
from pathlib import Path
import zipfile


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def records(app: Path):
    seen = set()
    rows = []
    logo_paths = {'dropen3/assets/logo.png', '_internal/dropen3/assets/logo.png'}
    icon_paths = {'dropen3/assets/dropen3.ico', '_internal/dropen3/assets/dropen3.ico'}
    appearance_paths = {'dropen3/assets/appearance.json', '_internal/dropen3/assets/appearance.json'}
    for path in sorted(app.rglob('*')):
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise ValueError(f'Linked path is not supported: {path}')
        if not path.is_file():
            continue
        name = path.relative_to(app).as_posix()
        if any(c in name for c in '\t\r\n:\\') or name.casefold() in seen:
            raise ValueError(f'Unsafe or duplicate path: {name}')
        seen.add(name.casefold())
        low = path.name.lower()
        # Keep normal startup bounded: only executable, Python, base archive,
        # Tcl/Tk, official logo and directly bundled C++ runtime files are checked.
        fast = (name == 'Dropen3App.exe' or name in logo_paths or name in icon_paths or name in appearance_paths or (
            path.parent in (app, app / '_internal') and (
                bool(re.fullmatch(r'python\d+\.dll|(?:tcl|tk)\d+t?\.dll|vcruntime140(?:_1)?\.dll|msvcp140\.dll', low))
                or low == 'base_library.zip')))
        rows.append((name, path.stat().st_size, digest(path), fast))
    if 'dropen3app.exe' not in seen or not any(re.fullmatch(r'python\d+\.dll', Path(r[0]).name.lower()) for r in rows):
        raise ValueError('Expected frozen Windows executable and Python runtime are missing')
    if not any(Path(r[0]).name == 'base_library.zip' for r in rows):
        raise ValueError('Frozen Python standard-library archive is missing')
    if not any(r[0] in logo_paths for r in rows):
        raise ValueError('Official Dropen3 logo is missing from the frozen application')
    if not any(r[0] in icon_paths for r in rows):
        raise ValueError('Official Dropen3 icon is missing from the frozen application')
    if not any(r[0] in appearance_paths for r in rows):
        raise ValueError('Dropen3 appearance configuration is missing from the frozen application')
    return rows


def create_release(app: Path, manifest: Path, archive: Path, info: Path, redist: Path):
    rows = records(app)
    manifest.write_bytes((''.join(f'{sha}\t{size}\t{int(fast)}\t{name}\n' for name, size, sha, fast in rows)).encode('utf-8'))
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=5, allowZip64=True) as z:
        for name, _, _, _ in rows:
            z.write(app / name, name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('Repair archive failed CRC validation')
    info.write_text('internal static class BuildInfo {\n'
                    f'    internal const string ManifestSha256 = "{digest(manifest)}";\n'
                    f'    internal const string RedistSha256 = "{digest(redist)}";\n'
                    f'    internal const string RepairSha256 = "{digest(archive)}";\n'
                    '}\n', encoding='ascii')
    print(f'Created manifest for {len(rows)} files; {sum(r[3] for r in rows)} fast checks.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('app', 'manifest', 'archive', 'info', 'redist'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    create_release(args.app, args.manifest, args.archive, args.info, args.redist)
