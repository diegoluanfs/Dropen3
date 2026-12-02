"""Regression coverage for the Authors & Contact Guidelines tab."""
from __future__ import annotations

import ast
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from dropen3.ui.author_contacts import AUTHOR_CONTACTS, open_author_profile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_NAMES = (
    "Lucas Luís Bergonzi Barcellos",
    "Diego Luan Ferreira da Silva",
    "Daniel Eduardo Weibel",
    "Carlo Antonini",
    "Marcos José Leite Santos",
)
EXPECTED_IDS = (
    "OMF-hA4AAAAJ", "z2PY9TkAAAAJ", "y08irZwAAAAJ",
    "2CKjmrcAAAAJ", "Z51c0i0AAAAJ",
)

def test_five_profiles_keep_original_scholar_identifiers_and_https_urls():
    assert tuple(author["scholar_id"] for author in AUTHOR_CONTACTS) == EXPECTED_IDS
    assert tuple(author["name"] for author in AUTHOR_CONTACTS) == EXPECTED_NAMES
    assert len({author["url"] for author in AUTHOR_CONTACTS}) == 5
    for author in AUTHOR_CONTACTS:
        url = urlparse(author["url"])
        assert url.scheme == "https"
        assert url.netloc in ("scholar.google.com", "scholar.google.com.br")
        assert url.path == "/citations"
        assert parse_qs(url.query)["user"] == [author["scholar_id"]]
        assert parse_qs(url.query)["hl"] == ["pt-BR"]
        assert author["name"]


def test_each_button_opens_exact_profile_in_external_browser():
    visited = []
    for author in AUTHOR_CONTACTS:
        assert open_author_profile(author["url"], opener=lambda url: visited.append(url) or True)
    assert visited == [author["url"] for author in AUTHOR_CONTACTS]


def test_unknown_profile_is_rejected():
    with pytest.raises(ValueError):
        open_author_profile("https://example.org/invalid", opener=lambda _: True)


def test_guideline_window_creates_four_tabs_and_links_but_keeps_old_guides():
    source = (ROOT / "dropen3/ui/layout.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    layout = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "LayoutMixin")
    method = next(node for node in layout.body if isinstance(node, ast.FunctionDef) and node.name == "show_important_info")
    calls = [node for node in ast.walk(method) if isinstance(node, ast.Call)]
    tabs = [call.args[0].value for call in calls if isinstance(call.func, ast.Attribute)
            and call.func.attr == "add" and len(call.args) == 1
            and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)]
    assert tabs == ["Overview & Best Practices", "Analysis Methods", "Adjustment Menus", "Authors & Contact"]
    assert any(isinstance(call.func, ast.Name) and call.func.id == "open_author_profile" for call in calls)
    assert any(isinstance(call.func, ast.Attribute) and call.func.attr == "grab_set" for call in calls)


def test_existing_guidelines_and_scientific_methods_remain_unchanged():
    source = (ROOT / "dropen3/ui/layout.py").read_text(encoding="utf-8")
    for fragment in ("About the Software", "General Best Practices", "Static Contact Angle (WCA)",
                     "Hysteresis (HIS)", "Drop Impact Dynamics", "Hysteresis Adjustment Panel"):
        assert fragment in source
