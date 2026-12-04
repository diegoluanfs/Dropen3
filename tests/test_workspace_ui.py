"""Workspace behavior: no scientific methods are mocked or changed in production."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import ast
import importlib.util
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'dropen3/ui' / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ui = load('workspace_ui')
catalog = load('analyze_dropdown')


@pytest.mark.parametrize('answer', [False, None, True])
def test_reset_requires_explicit_confirmation(answer):
    owner = SimpleNamespace(reset_analysis=Mock(), measurements=[1, 2, 3])
    dialogs = SimpleNamespace(askyesno=Mock(return_value=answer))
    assert ui.confirm_workspace_reset(owner, dialogs) is (answer is True)
    assert owner.reset_analysis.call_count == int(answer is True)
    assert dialogs.askyesno.call_args.kwargs['default'] == 'no'
    assert dialogs.askyesno.call_args.kwargs['parent'] is owner
    assert not owner._workspace_reset_prompt_open
    assert owner.measurements == [1, 2, 3]


def test_reset_prompt_failure_never_resets():
    owner = SimpleNamespace(reset_analysis=Mock())
    dialogs = SimpleNamespace(askyesno=Mock(side_effect=RuntimeError('dialog failed')))
    with pytest.raises(RuntimeError):
        ui.confirm_workspace_reset(owner, dialogs)
    owner.reset_analysis.assert_not_called()
    assert not owner._workspace_reset_prompt_open


def test_reentrant_reset_is_ignored():
    owner = SimpleNamespace(reset_analysis=Mock(), _workspace_reset_prompt_open=True)
    dialogs = SimpleNamespace(askyesno=Mock(return_value=True))
    assert not ui.confirm_workspace_reset(owner, dialogs)
    dialogs.askyesno.assert_not_called()
    owner.reset_analysis.assert_not_called()


@pytest.mark.parametrize('mode', [None, 'WCA', 'HIS', 'DROP', 'SPRAY_IMPACT'])
def test_preanalysis_results(mode):
    assert not catalog.items_for_mode(mode, stage=0)
    assert [i.kind for i in catalog.items_for_mode(mode, stage=1)] == ['save_image']
    assert not catalog.items_for_mode(mode, 'Data Table', stage=1)


@pytest.mark.parametrize('mode', ['WCA', 'HIS', 'DROP', 'SPRAY_IMPACT'])
def test_preserve_scientific_catalog(mode):
    old = catalog.items_for_mode(mode)
    items = catalog.items_for_mode(mode, stage=2)
    assert [(x.kind, x.code, x.label) for x in items if x.kind not in {'data_table','save_data','save_image'}] == [(x.kind, x.code, x.label) for x in old]
    assert [i.kind for i in items if i.kind in {'data_table','save_data','save_image'}] == ['data_table','save_data','save_image']
    assert all(i.section == 'Frame panels' for i in items if i.kind in {'frames','masked_frames','binary_frames'})
    assert [i.kind for i in catalog.items_for_mode(mode, 'export current', stage=2)] == ['save_image']


@pytest.mark.parametrize('stage,view,edges', [(0,'original',False),(1,'original',False),(1,'original',True),(2,'analysis',True),(2,'original',False)])
def test_edge_uses_existing_theme_and_media_gate(stage, view, edges):
    tree = ast.parse((ROOT/'dropen3/ui/media_home.py').read_text(encoding='utf-8'))
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_sync_media_action_buttons')
    ns = {'value': lambda group, key: key}
    exec(compile(ast.Module(body=[fn],type_ignores=[]), 'media-extract', 'exec'), ns)
    class Button:
        def __init__(self): self.options = {'fg_color':'original','hover_color':'original-hover'}
        def cget(self,key): return self.options[key]
        def configure(self,**kw): self.options.update(kw)
    edge=Button()
    owner=SimpleNamespace(_ui_workflow_stage=lambda:stage, _active_media_view=view, show_edges=edges,
                          btn_edge_detection=edge, _sync_analysis_play_button=lambda:None)
    ns['_sync_media_action_buttons'](owner)
    assert edge.options['state'] == ('normal' if stage else 'disabled')
    assert edge.options['fg_color'] == ('media_action_disabled_color' if not stage else 'edge_detection_'+('on' if edges else 'off')+'_color')
    assert edge.options['hover_color'] == ('media_action_disabled_color' if not stage else 'edge_detection_'+('on' if edges else 'off')+'_hover_color')



def layout_method(name):
    tree = ast.parse((ROOT/'dropen3/ui/layout.py').read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'LayoutMixin')
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {}
    exec(compile(ast.Module(body=[fn],type_ignores=[]), 'layout-extract', 'exec'), ns)
    return ns[name]


@pytest.mark.parametrize('stage,kind,action', [(0,'save_image',None),(1,'save_image','save_current_image'),(1,'data_table',None),(1,'save_data',None),(1,'plot',None),(2,'data_table','show_data_table'),(2,'save_data','save_data_table'),(2,'save_image','save_current_image'),(2,'plot','plot_graph')])
def test_dispatch_and_stage_guard(stage,kind,action):
    owner = SimpleNamespace(_ui_workflow_stage=lambda:stage, _close_analyze_dropdown=Mock(), show_data_table=Mock(), save_data_table=Mock(), save_current_image=Mock(), plot_graph=Mock())
    layout_method('_run_analyze_dropdown_action')(owner, kind, 'WCA_EVO')
    owner._close_analyze_dropdown.assert_called_once()
    for name in ('show_data_table','save_data_table','save_current_image','plot_graph'):
        assert getattr(owner,name).call_count == int(name == action)


def test_toolbar_buttons_not_packed_and_guard_is_wired():
    src=(ROOT/'dropen3/ui/layout.py').read_text(encoding='utf-8')
    tree=ast.parse(src)
    fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='setup_ui')
    calls=[ast.unparse(n.func) for n in ast.walk(fn) if isinstance(n,ast.Call)]
    for name in ('btn_data_table','btn_save_data','btn_save_image'):
        assert f'self.{name}.pack' not in calls
        assert f'self.{name}.grid' not in calls
    assert 'confirm_workspace_reset' in calls
    assert 'self.btn_edge_detection.pack' in calls


def test_original_sidebar_and_single_toolbar_are_preserved():
    src=(ROOT/'dropen3/ui/layout.py').read_text(encoding='utf-8')
    tree=ast.parse(src)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='LayoutMixin')
    methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    sidebar=methods['create_main_menu']
    labels={k.value.value for n in ast.walk(sidebar) if isinstance(n,ast.Call) for k in n.keywords if k.arg=='text' and isinstance(k.value,ast.Constant)}
    assert {'Static Angle','Hysteresis','Drop Impact','INFORMATIONS & GUIDELINES'} <= labels
    assert 'About Dropen3' not in labels
    assert 'show_about_dropen3' not in methods
    assert 'media_context_toolbar' not in ast.unparse(methods['setup_ui'])
    assert 'lbl_media_context' not in ast.unparse(methods['setup_ui'])
    assert 'sync_workspace_navigation' not in (ROOT/'dropen3/ui/media_home.py').read_text(encoding='utf-8')
