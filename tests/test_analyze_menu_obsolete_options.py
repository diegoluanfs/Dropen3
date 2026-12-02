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
    method = _method(ROOT / "dropen3/ui/layout.py", "show_analyze_options")
    calls = [n for n in ast.walk(method) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr == "plot_graph"]
    modes = [n.args[0].value for n in calls if n.args and isinstance(n.args[0], ast.Constant)]
    assert "HIS_ANG_AREA" not in modes
    assert "HIS_DIA_CA_FIT" not in modes
    for expected in ("HIS_DIA_CA", "HIS_ANG_DIA_FIT", "HIS_ANG_DIA_FIT_FILTER", "HIS_WLS_PAINEL_COMPLETO"):
        assert expected in modes, expected


def test_legacy_chart_algorithms_remain_available():
    source = (ROOT / "dropen3/ui/actions.py").read_text(encoding="utf-8")
    for mode in ('HIS_ANG_AREA', 'HIS_DIA_CA_FIT'):
        assert f'elif type == "{mode}"' in source
