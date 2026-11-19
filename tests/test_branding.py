"""Regression tests for the official sidebar logo and its packaging."""
import hashlib
from pathlib import Path
import tomllib

from PIL import Image

from dropen3.ui.branding import load_logo

ROOT = Path(__file__).resolve().parents[1]


def test_logo_preserves_official_image_and_transparency(tmp_path, monkeypatch):
    asset = ROOT / "dropen3/assets/logo.png"
    assert hashlib.sha256(asset.read_bytes()).hexdigest() == "7bea2de84ae51c26155147f1ebd1ffb0b13e31355cbf0a5416cf689ecf511e42"
    monkeypatch.chdir(tmp_path)
    image, size = load_logo()
    assert image.mode == "RGBA"
    assert image.size == (485, 515)
    assert size == (94, 100)
    assert image.getchannel("A").getextrema() == (0, 255)
    with Image.open(asset) as original:
        assert image.tobytes() == original.convert("RGBA").tobytes()


def test_logo_is_packaged_in_wheel_and_windows_build():
    spec = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "assets/logo.png" in spec["tool"]["setuptools"]["package-data"]["dropen3"]
    build = (ROOT / "packaging/windows/build_windows.ps1").read_text(encoding="utf-8")
    assert "dropen3/assets/logo.png" in build
    assert '${logoPath};dropen3/assets' in build and "'--add-data'" in build
