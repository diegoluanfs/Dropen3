"""Portable tests for the build manifest and frozen application packaging."""
from pathlib import Path
import importlib.util
import hashlib
import zipfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dropen3_release_builder', ROOT / 'packaging/windows/create_release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.fixture
def payload(tmp_path):
    app = tmp_path / 'app'
    internal = app / '_internal'
    internal.mkdir(parents=True)
    for path, content in {'Dropen3App.exe': b'exe', '_internal/python312.dll': b'python', '_internal/base_library.zip': b'base', '_internal/numpy/core.pyd': b'library', '_internal/dropen3/assets/logo.png': b'logo', '_internal/dropen3/assets/dropen3.ico': b'ico', '_internal/dropen3/assets/appearance.json': b'{}'}.items():
        p = app / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    redist = tmp_path / 'vc_redist.x64.exe'
    redist.write_bytes(b'test fixture - not an executable')
    return app, redist


def test_manifest_fast_scope_and_complete_repair_archive(payload, tmp_path):
    app, redist = payload
    manifest, archive, info = (tmp_path / n for n in ('manifest.tsv','repair.zip','BuildInfo.cs'))
    release.create_release(app, manifest, archive, info, redist)
    rows = {r[0]: r for r in release.records(app)}
    assert len(rows) == 7
    assert {name for name, _, _, fast in rows.values() if fast} == {'Dropen3App.exe','_internal/python312.dll','_internal/base_library.zip','_internal/dropen3/assets/logo.png', '_internal/dropen3/assets/dropen3.ico','_internal/dropen3/assets/appearance.json'}
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == set(rows)
        for name, size, sha, _ in rows.values():
            assert len(z.read(name)) == size
            assert hashlib.sha256(z.read(name)).hexdigest() == sha
    for p in (manifest, archive, redist):
        assert release.digest(p) in info.read_text()


def test_changed_bytes_change_manifest_even_when_size_is_equal(payload):
    app, _ = payload
    before = release.records(app)
    (app / 'Dropen3App.exe').write_bytes(b'bad')
    assert release.records(app) != before


@pytest.mark.parametrize('missing',['Dropen3App.exe','_internal/python312.dll','_internal/base_library.zip','_internal/dropen3/assets/logo.png','_internal/dropen3/assets/dropen3.ico','_internal/dropen3/assets/appearance.json'])
def test_required_frozen_components_cannot_be_omitted(payload, missing):
    app, _ = payload
    (app / missing).unlink()
    with pytest.raises(ValueError):
        release.records(app)


def test_linked_payload_is_rejected(payload):
    app, _ = payload
    try:
        (app / 'link').symlink_to(app / 'Dropen3App.exe')
    except OSError:
        pytest.skip('Symlink permission unavailable')
    with pytest.raises(ValueError, match='Linked'):
        release.records(app)


def test_case_collisions_rejected_on_case_sensitive_filesystem(payload):
    app, _ = payload
    other = app / '_internal/dropen3/assets/LOGO.PNG'
    if other.exists():
        pytest.skip('Case-insensitive filesystem')
    other.write_bytes(b'different')
    with pytest.raises(ValueError, match='duplicate'):
        release.records(app)
