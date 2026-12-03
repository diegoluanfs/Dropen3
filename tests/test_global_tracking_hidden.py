"""Global spray tracking stays enabled internally but is not exposed in the UI."""

import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "dropen3/ui/settings.py"
IMPACT = ROOT / "dropen3/workflows/impact.py"
MANIFEST = ROOT / "docs/interaction_changes.json"


def _method_source(path, method):
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    funcs = (
        node
        for cls in tree.body if isinstance(cls, ast.ClassDef)
        for node in cls.body if isinstance(node, ast.FunctionDef)
    )
    node = next(node for node in funcs if node.name == method)
    segment = "".join(text.splitlines(keepends=True)[node.lineno - 1:node.end_lineno]).rstrip("\r\n")
    return segment


def test_spray_tracking_is_not_shown_as_parameter_option():
    method = _method_source(SETTINGS, "mostrar_ajustes_impact")
    assert "Global Droplet Tracking (Hungarian)" not in method
    assert "spray_global_matching" in method
    assert "ctk.BooleanVar(value=True)" in method
    assert "SPRAY_IMPACT" in method


def test_spray_tracking_algorithm_remains_connected():
    source = IMPACT.read_text(encoding="utf-8")
    assert "from .spray_tracking import associate_global_droplets" in source
    assert "associate_global_droplets(" in source
    assert "getattr(self, 'spray_global_matching', None)" in source
    assert "if use_global is None or use_global.get():" in source


def test_interaction_manifest_covers_presentation_only_change():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    method = _method_source(SETTINGS, "mostrar_ajustes_impact")
    sha = hashlib.sha256(method.encode("utf-8")).hexdigest()
    entry = data["changes"]["mostrar_ajustes_impact"]
    assert entry["target_source_sha256"] == sha
    assert entry["scope"] == "SPRAY-TRACKING-INTERNAL-ONLY-1.3"
