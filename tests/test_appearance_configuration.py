"""Appearance tokens are centralized, editable and strictly presentation-only."""
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from dropen3.ui import appearance as theme

ROOT = Path(__file__).resolve().parents[1]


def test_canonical_appearance_file_has_all_configured_roles():
    data = theme.appearance()
    assert (ROOT / "dropen3/assets/appearance.json").is_file()
    assert data["schema_version"] == 1
    assert theme.font("body") == (data["interface"]["family"], data["interface"]["body"])
    assert theme.font("section_title", bold=True)[-1] == "bold"
    assert theme.figure_size() == (data["charts"]["figure_width"], data["charts"]["figure_height"])
    assert theme.figure_size(3)[1] == 3 * data["charts"]["stack_panel_height"]


def test_user_override_is_read_from_single_json(monkeypatch, tmp_path):
    edited = copy.deepcopy(theme.appearance())
    edited["interface"]["body"] = 18
    edited["charts"]["title"] = 21
    edited["video"]["toolbar_scale"] = 0.6
    external = tmp_path / 'appearance.json'
    external.write_text(json.dumps(edited), encoding='utf8')
    monkeypatch.setenv('DROPEN3_APPEARANCE_FILE', str(external))
    assert theme.reload_appearance()["interface"]["body"] == 18
    assert theme.font("body")[1] == 18
    assert theme.value("charts", "title") == 21
    assert theme.value("video", "toolbar_scale") == 0.6
    monkeypatch.delenv('DROPEN3_APPEARANCE_FILE')
    theme.reload_appearance()


def test_invalid_values_fail_closed_instead_of_corrupting_styles(monkeypatch, tmp_path):
    invalid = copy.deepcopy(theme.appearance())
    invalid["charts"]["title"] = -2
    path = tmp_path / 'appearance.json'
    path.write_text(json.dumps(invalid), encoding='utf8')
    monkeypatch.setenv('DROPEN3_APPEARANCE_FILE', str(path))
    with pytest.raises(ValueError, match="charts.title"):
        theme.reload_appearance()
    monkeypatch.delenv('DROPEN3_APPEARANCE_FILE')
    theme.reload_appearance()


def test_tk_widget_factories_use_role_defaults_without_changing_widget_behavior(monkeypatch):
    created = []
    def make(kind):
        def construct(*args, **kwargs):
            created.append((kind, args, kwargs))
            return SimpleNamespace(kind=kind, kwargs=kwargs)
        return construct
    mock = SimpleNamespace(CTkLabel=make('label'), CTkButton=make('button'),
                           CTkEntry=make('entry'), CTkCheckBox=make('checkbox'),
                           CTkSegmentedButton=make('segmented'))
    monkeypatch.setitem(sys.modules, 'customtkinter', mock)
    assert theme.ui_label('parent',text='Example').kwargs['font'] == theme.font('body')
    assert theme.ui_label('parent',font=('Arial', 99)).kwargs['font'] == ('Arial', 99)
    assert theme.ui_button('parent').kwargs['font'] == theme.font('button')
    assert theme.ui_entry('parent').kwargs['font'] == theme.font('entry')
    assert theme.ui_checkbox('parent').kwargs['font'] == theme.font('body')
    assert theme.ui_segmented('parent').kwargs['font'] == theme.font('body')
    assert all(record[1] == ('parent',) for record in created)


def test_every_chart_group_reuses_same_tokens_and_never_changes_data():
    import matplotlib
    matplotlib.use('Agg', force=True)
    import matplotlib.pyplot as plt
    from dropen3.ui.analysis_plots import style_analysis_plots
    charts = theme.appearance()['charts']
    for group in ('HIS_ANG_DIA', 'DROP_DIA', 'SECONDARY_TRACKS', 'WCA_EVO'):
        before = set(plt.get_fignums())
        fig, ax = plt.subplots(figsize=(3, 2))
        line, = ax.plot([0, 1, 2], [4, 3, 2], label='Measurements')
        ax.set_xlabel('Time')
        ax.set_ylabel('Angle')
        ax.set_title('Results')
        ax.text(1, 3, 'Annotation', fontsize=6)
        ax.legend()
        style_analysis_plots(plt, group, before)
        assert tuple(fig.get_size_inches()) == theme.figure_size()
        assert ax.title.get_fontsize() == charts['title']
        assert ax.xaxis.label.get_fontsize() == charts['axis_label']
        assert ax.yaxis.label.get_fontsize() == charts['axis_label']
        assert ax.get_legend().get_texts()[0].get_fontsize() == charts['legend']
        assert ax.texts[0].get_fontsize() == charts['annotation']
        assert list(line.get_xdata()) == [0, 1, 2]
        assert list(line.get_ydata()) == [4, 3, 2]
        plt.close(fig)


def test_built_distribution_must_include_appearance_file():
    import tomllib
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
    assert 'assets/appearance.json' in project['tool']['setuptools']['package-data']['dropen3']
    build = (ROOT / 'packaging/windows/build_windows.ps1').read_text(encoding='utf8')
    assert '--add-data', 'appearance.json' in build
    release = (ROOT / 'packaging/windows/create_release.py').read_text(encoding='utf8')
    assert 'appearance_paths' in release


def test_no_scattered_explicit_roboto_sizes_in_migrated_user_interface():
    for name in ('dropen3/ui/layout.py', 'dropen3/ui/settings.py',
                 'dropen3/workflows/segmentation.py', 'dropen3/workflows/impact.py'):
        content = (ROOT / name).read_text(encoding='utf8')
        # Historic comments may mention old values, but active font declarations must
        # pull from the single editable configuration file.
        import ast
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == 'font':
                if isinstance(node.value, ast.Tuple):
                    pytest.fail(f'Hard-coded font tuple in {name}:{node.lineno}')
