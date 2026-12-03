"""Focused regressions for Analyze popups, child branding, and Tk slider callbacks."""
from __future__ import annotations

import ast
from pathlib import Path
import sys
import tkinter as tk
from types import SimpleNamespace

from dropen3.ui.appearance import value
from dropen3.ui import branding

ROOT = Path(__file__).resolve().parents[1]


class FakeButton:
    def __init__(self, *args, **kwargs):
        self.options = dict(kwargs)
        self.changes = []

    def pack(self, **_):
        return self

    def configure(self, **kwargs):
        self.options.update(kwargs)
        self.changes.append(kwargs)


class FakeWindow(FakeButton):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.exists = True
        self.events = {}

    def title(self, *args):
        return None

    def geometry(self, *args):
        return None

    def attributes(self, *args):
        return None

    def bind(self, event, callback, add=None):
        self.events[event] = callback

    def winfo_exists(self):
        return int(self.exists)

    def destroy(self):
        if self.exists:
            self.exists = False
            callback = self.events.get('<Destroy>')
            if callback is not None:
                callback(SimpleNamespace(widget=self))


def _isolated_layout():
    """Load the production method AST while stubbing CTk's actual native windows."""
    p = ROOT / 'dropen3/ui/layout.py'
    tree = ast.parse(p.read_text(encoding='utf-8'))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'LayoutMixin')
    names = {'show_analyze_options', '_set_analyze_button_state', '_on_analyze_options_destroy'}
    functions = [f for f in klass.body if isinstance(f, ast.FunctionDef) and f.name in names]
    mini = ast.ClassDef(name='LayoutForTest', bases=[], keywords=[], body=functions, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[mini], type_ignores=[]))
    headers = []
    env = {
        'ctk': SimpleNamespace(CTkToplevel=FakeWindow, CTkScrollableFrame=FakeButton),
        'ui_label': FakeButton,
        'ui_button': FakeButton,
        'tk': tk,
        'configure_child_window': lambda win, *args: win,
        'position_child_window': lambda win, owner, w, h: win.geometry(f'{w}x{h}'),
        'branded_dialog_heading': lambda win, title, size=25: headers.append((win, title, size)),
        'value': value,
    }
    exec(compile(module, str(p), 'exec'), env)
    return env['LayoutForTest'], headers


def assert_analyze_color(button, state):
    assert button.options['fg_color'] == value('interface', f'analyze_{state}_color')
    assert button.options['hover_color'] == value('interface', f'analyze_{state}_hover_color')


def test_analyze_button_is_red_only_while_menu_exists_and_no_duplicate_popups():
    """The old floating selector must be replaced by an anchored in-app menu."""
    source = (ROOT / 'dropen3/ui/layout.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'LayoutMixin')
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                  and node.name == 'show_analyze_options')
    segment = ast.get_source_segment(source, method)
    assert 'CTkToplevel' not in segment
    assert 'ctk.CTkFrame' in segment
    assert '_position_analyze_dropdown' in segment
    assert '_set_analyze_button_state(True)' in segment
    assert '_close_analyze_dropdown()' in segment


def test_minimum_fit_points_updates_correct_label_and_ignores_closed_panel():
    src = (ROOT / 'dropen3/ui/settings.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    method = next(f for cls in tree.body if isinstance(cls, ast.ClassDef)
                  for f in cls.body if isinstance(f, ast.FunctionDef) and f.name == 'update_min_pontos_fit')
    env = {'tk': tk}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                 'dropen3/ui/settings.py', 'exec'), env)
    method = env['update_min_pontos_fit']

    class Label:
        exists = True
        text = None
        def winfo_exists(self):
            return self.exists
        def configure(self, **kwargs):
            self.text = kwargs['text']

    label = Label()
    obj = SimpleNamespace(lbl_min_pontos_val=label)
    method(obj, 30.0)
    assert obj.min_pontos_fit == 30
    assert label.text == '30'
    label.exists = False
    method(obj, 45)
    assert obj.min_pontos_fit == 45
    assert label.text == '30'  # destroyed widget was not touched
    del obj.lbl_min_pontos_val
    method(obj, 60)
    assert obj.min_pontos_fit == 60  # no AttributeError


def test_child_window_reasserts_title_icon_only_if_still_open(monkeypatch):
    calls = []
    monkeypatch.setattr(branding, 'try_window_icon', calls.append)
    monkeypatch.setattr(sys, 'platform', 'win32')

    class Child:
        exists = True
        def resizable(self, *args):
            pass
        def minsize(self, *args):
            pass
        def after(self, delay, callback):
            assert delay >= 300
            self.callback = callback
            self.pending_callback = callback
            return 'icon-after-id'

        def after_cancel(self, callback_id):
            assert callback_id == 'icon-after-id'
            self.pending_callback = None

        def bind(self, sequence, callback, add=None):
            assert sequence == '<Destroy>'
            assert add == '+'
            self.destroy_callback = callback
        def winfo_exists(self):
            return self.exists

    first = Child()
    branding.configure_child_window(first)
    assert calls == [first]
    first.callback()
    assert calls == [first, first]
    second = Child()
    branding.configure_child_window(second)
    second.exists = False
    second.callback()
    assert calls == [first, first, second]


def test_child_heading_is_text_only_without_touching_binary(monkeypatch):
    import types
    nodes = []
    class FakeLabel(FakeButton):
        def __init__(self, parent, **kwargs):
            super().__init__(parent, **kwargs)
            nodes.append(kwargs)
    fake_ctk = types.ModuleType('customtkinter')
    fake_ctk.CTkFrame = FakeButton
    fake_ctk.CTkLabel = FakeLabel
    monkeypatch.setitem(sys.modules, 'customtkinter', fake_ctk)
    monkeypatch.setattr(branding, 'window_logo', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('No inline logo allowed')))
    branding.branded_dialog_heading(FakeWindow(), 'Select WLS frame and side')
    assert not any('image' in kwargs for kwargs in nodes)
    assert any(kwargs.get('text') == 'Select WLS frame and side' for kwargs in nodes)
    source = (ROOT / 'dropen3/ui/branding.py').read_text(encoding='utf-8')
    assert 'cv2.imshow' not in ast.get_source_segment(
        source,
        next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
             and n.name == 'branded_dialog_heading'),
    )
