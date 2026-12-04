"""Regression checks for the anchored, searchable Analyze menu (no CTkToplevel)."""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
import tkinter as tk
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def _load_menu_catalog():
    import importlib.util
    file = ROOT / 'dropen3/ui/analyze_dropdown.py'
    spec = importlib.util.spec_from_file_location('dropen3_analyze_menu_test', file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_menu_retains_all_scientific_actions_and_hides_retired_charts():
    catalog = _load_menu_catalog()
    counts = {'WCA': 3, 'HIS': 13, 'DROP': 10, 'SPRAY_IMPACT': 17}
    for mode, count in counts.items():
        rows = catalog.items_for_mode(mode)
        assert len(rows) == count
        assert len(set((r.kind, r.code) for r in rows)) == count
        assert all(r.section and r.label for r in rows)
    assert [r.code for r in catalog.items_for_mode('HIS') if r.kind == 'plot'].count('HIS_WLS_PAINEL_COMPLETO') == 1
    assert not {'HIS_ANG_AREA', 'HIS_ANG_DIA_FIT_OLD'} & {r.code for r in catalog.items_for_mode('HIS')}
    assert catalog.items_for_mode('missing') == ()
    assert len(catalog.items_for_mode('SPRAY_IMPACT', 'secondary droplet')) >= 4
    assert len(catalog.items_for_mode('HIS', 'fits multiple')) == 2  # both terms required
    assert catalog.items_for_mode('HIS', 'WLS diagnostic')[0].code == 'HIS_WLS_PAINEL_COMPLETO'


class Widget:
    """Small CTk-compatible test double for interaction without a display."""
    root_seq = 0

    def __init__(self, master=None, **config):
        self.master = master
        self.config = dict(config)
        self.children = []
        self.destroyed = False
        self.events = {}
        self.placements = []
        self.bindings = {}
        self.called = []
        self._value = ''
        self.focused = False
        self.x, self.y, self.width, self.height = 100, 85, 760, 560
        if isinstance(master, Widget):
            master.children.append(self)

    def pack(self, **kwargs):
        self.called.append(('pack', kwargs))

    def place(self, **kwargs):
        # CustomTkinter geometry compatibility
        if 'width' in kwargs or 'height' in kwargs:
            raise ValueError('Dimensions must be set using configure()')
        kwargs = dict(kwargs)
        kwargs.setdefault('width', self.width)
        kwargs.setdefault('height', self.height)
        self.placements.append(kwargs)

    def lift(self):
        self.called.append(('lift', {}))

    def winfo_exists(self):
        return int(not self.destroyed)

    def winfo_children(self):
        return [child for child in self.children if not child.destroyed]

    def destroy(self):
        if self.destroyed:
            return
        for child in list(self.children):
            child.destroy()
        self.destroyed = True
        callback = self.events.get('<Destroy>')
        if callback:
            callback(SimpleNamespace(widget=self))

    def bind(self, sequence, callback, add=None):
        self.events[sequence] = callback
        Widget.root_seq += 1
        code = f'test-{Widget.root_seq}'
        self.bindings[sequence] = code
        return code

    def unbind(self, sequence, binding_id=None):
        self.bindings.pop(sequence, None)
        self.events.pop(sequence, None)

    def configure(self, **kwargs):
        # CustomTkinter geometry compatibility
        for dimension in ('width', 'height'):
            if dimension in kwargs:
                setattr(self, dimension, kwargs[dimension])
        self.config.update(kwargs)

    def winfo_rootx(self): return self.x
    def winfo_rooty(self): return self.y
    def winfo_width(self): return self.width
    def winfo_height(self): return self.height
    def update_idletasks(self): pass
    def focus_set(self): self.focused = True
    def get(self): return self._value
    def set(self, value): self._value = value


def _ui_host():
    src = (ROOT / 'dropen3/ui/layout.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'LayoutMixin')
    methods = {
        '_close_analyze_dropdown', '_position_analyze_dropdown',
        '_analyze_dropdown_on_configure', '_analyze_dropdown_outside_click',
        '_run_analyze_dropdown_action', '_populate_analyze_dropdown',
        'show_analyze_options', '_on_analyze_options_destroy',
        '_set_analyze_button_state',
    }
    copied = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in methods]
    assert set(n.name for n in copied) == methods
    mini = ast.ClassDef(name='MenuOnly', bases=[ast.Name(id='Widget', ctx=ast.Load())], keywords=[],
                        body=copied, decorator_list=[])
    ns = {'__builtins__': __builtins__, 'Widget': Widget,
          'tk': tk,
          'ctk': SimpleNamespace(CTkFrame=Widget, CTkEntry=Widget,
                                 CTkScrollableFrame=Widget),
          'font': lambda role, bold=False: ('Roboto', 12, 'bold' if bold else 'normal'),
          'ui_label': Widget, 'ui_button': Widget,
          'value': lambda *keys: {'media_action_disabled_color':'#656B73',
                                  'analyze_on_color':'#C62828','analyze_on_hover_color':'#A51D23',
                                  'analyze_off_color':'#1F538D','analyze_off_hover_color':'#17416e'}.get(keys[-1],'#4e5966')}
    # Relative imports are eliminated only in the AST-isolated test copy.
    for node in copied:
        node.body = [statement for statement in node.body
                     if not isinstance(statement, ast.ImportFrom) or statement.level == 0]
    exec(compile(ast.fix_missing_locations(ast.Module(body=[mini], type_ignores=[])),
                 'dropen3/ui/layout.py', 'exec'), ns)
    ns['items_for_mode'] = _load_menu_catalog().items_for_mode
    ns['MenuOnly']._ui_workflow_stage = lambda self: 2
    return ns['MenuOnly']


def test_dropdown_opens_below_button_without_new_window_and_toggles():
    Host = _ui_host()
    host = Host()
    host.view_container = Widget(host)
    host.top_toolbar = Widget(host)
    host.btn_analyze = Widget(host)
    host.btn_analyze.x, host.btn_analyze.y = 380, 122
    host.btn_analyze.width, host.btn_analyze.height = 90, 35
    host.current_mode = 'WCA'
    host._has_loaded_media = lambda: True
    host._analysis_has_started = True
    host.plot_graph = lambda code: host.called.append(('plot', code))
    host.show_analyze_options()
    panel = host.option_win
    assert panel.master is host.view_container
    assert panel.placements
    assert panel.placements[-1]['y'] >= 35
    assert host.btn_analyze.config['fg_color'] == '#C62828'
    assert host._analyze_dropdown_search is None
    assert len([c for c in host._analyze_dropdown_list.children if c.config.get('command')]) == 6
    host.show_analyze_options()
    assert panel.destroyed and host.option_win is None
    assert host.btn_analyze.config['fg_color'] == '#1F538D'
    assert host.bindings == {}


def test_close_on_escape_and_outside_click_but_not_on_menu_click():
    Host = _ui_host()
    host = Host()
    host.view_container = Widget(host)
    host.top_toolbar = Widget(host)
    host.btn_analyze = Widget(host)
    host.current_mode = 'HIS'
    host._has_loaded_media = lambda: True
    host._analysis_has_started = True
    host.show_analyze_options()
    menu = host.option_win
    assert host._analyze_dropdown_search.focused
    host._analyze_dropdown_outside_click(SimpleNamespace(widget=host._analyze_dropdown_list))
    assert host.option_win is menu
    host._analyze_dropdown_outside_click(SimpleNamespace(widget=Widget(host)))
    assert host.option_win is None
    host.show_analyze_options()
    host.events['<Escape>'](None)
    assert host.option_win is None


def test_selection_closes_before_dispatch_and_search_finds_wls():
    Host = _ui_host()
    host = Host()
    host.view_container = Widget(host)
    host.top_toolbar = Widget(host)
    host.btn_analyze = Widget(host)
    host.current_mode = 'HIS'
    host._has_loaded_media = lambda: True
    host._analysis_has_started = True
    observed = []
    host.plot_graph = lambda code: observed.append((code, host.option_win))
    host.show_analyze_options()
    host._analyze_dropdown_search.set('WLS diagnostic')
    host._populate_analyze_dropdown()
    rows = [w for w in host._analyze_dropdown_list.children if w.config.get('command') and not w.destroyed]
    assert len(rows) == 1
    rows[0].config['command']()
    assert observed == [('HIS_WLS_PAINEL_COMPLETO', None)]
    assert host.btn_analyze.config['fg_color'] == '#1F538D'


def test_menu_clamps_position_to_parent_and_resizes_without_teleporting():
    Host = _ui_host()
    host = Host()
    host.view_container = Widget(host)
    host.top_toolbar = Widget(host)
    host.view_container.width = 365
    host.view_container.height = 325
    host.btn_analyze = Widget(host)
    host.btn_analyze.x = 460
    host.btn_analyze.y = 150
    host.btn_analyze.height = 35
    host.current_mode = 'DROP'
    host._has_loaded_media = lambda: True
    host._analysis_has_started = True
    host.show_analyze_options()
    initial = host.option_win.placements[-1]
    assert 0 <= initial['x']
    assert initial['x'] + initial['width'] <= host.view_container.width
    assert initial['height'] <= 325
    host.view_container.width = 440
    host._analyze_dropdown_on_configure(SimpleNamespace(widget=host.view_container))
    assert len(host.option_win.placements) == 2


def test_export_commands_are_independent_of_scientific_plot_calls():
    Host = _ui_host()
    host = Host()
    host.view_container = Widget(host)
    host.top_toolbar = Widget(host)
    host.btn_analyze = Widget(host)
    host.current_mode = 'SPRAY_IMPACT'
    host._has_loaded_media = lambda: True
    host._analysis_has_started = True
    host.plot_graph = lambda code: (_ for _ in ()).throw(AssertionError('not a plot'))
    commands = []
    host.gerar_imagens_do_video_test = lambda: commands.append('frames')
    host.gerar_imagens_do_video_com_mascara = lambda: commands.append('masked')
    host.show_analyze_options()
    host._run_analyze_dropdown_action('frames', '')
    host.show_analyze_options()
    host._run_analyze_dropdown_action('masked_frames', '')
    assert commands == ['frames', 'masked']
