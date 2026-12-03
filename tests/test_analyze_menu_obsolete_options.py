"""Menu-only deprecation: retain calculations for historical compatibility."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _method(path: Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return next(member for node in tree.body if isinstance(node, ast.ClassDef)
                for member in node.body if isinstance(member, ast.FunctionDef)
                and member.name == name)


def test_hysteresis_analyze_does_not_offer_obsolete_charts():
    """Chart availability is controlled by the Analyze menu catalog."""
    import importlib.util
    module_path = ROOT / "dropen3/ui/analyze_dropdown.py"
    spec = importlib.util.spec_from_file_location("dropen3_analyze_catalog", module_path)
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    modes = [item.code for item in catalog.items_for_mode("HIS") if item.kind == "plot"]
    assert "HIS_ANG_AREA" not in modes
    assert "HIS_DIA_CA_FIT" not in modes
    for expected in ("HIS_DIA_CA", "HIS_ANG_DIA_FIT", "HIS_ANG_DIA_FIT_FILTER", "HIS_WLS_PAINEL_COMPLETO"):
        assert expected in modes, expected


def test_legacy_chart_algorithms_remain_available():
    source = (ROOT / "dropen3/ui/actions.py").read_text(encoding="utf-8")
    for mode in ('HIS_ANG_AREA', 'HIS_DIA_CA_FIT'):
        assert f'elif type == "{mode}"' in source
