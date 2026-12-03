"""Prevent disappearing WLS selection popups behind the Analyze topmost menu."""
from __future__ import annotations

import sys
from types import SimpleNamespace, ModuleType

from dropen3.ui import wls_diagnostics
from dropen3.ui import branding


class DummyControl:
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs
        self.value = ''
        self.commands = {}
        self.bindings = {}

    def pack(self, **kwargs):
        return self

    def insert(self, index, text):
        self.value = str(text)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value

    def focus_set(self):
        self.focused = True

    def bind(self, event, callback, add=None):
        self.bindings[event] = callback


class DummyPopup(DummyControl):
    instances = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_open = True
        self.lifted = False
        self.focused = False
        self.grabbed = False
        self.timings = []
        self.events = {}
        DummyPopup.instances.append(self)

    def winfo_exists(self):
        return self.is_open

    def destroy(self):
        self.is_open = False
        cb = self.events.get('<Destroy>')
        if cb is not None:
            cb(SimpleNamespace(widget=self))

    def title(self, *_):
        pass

    def geometry(self, *_):
        pass

    def resizable(self, *_):
        pass

    def transient(self, *_):
        pass

    def protocol(self, name, func):
        self.events[name] = func

    def after(self, delay, callback):
        self.timings.append((delay, callback))

    def deiconify(self):
        self.shown = True

    def lift(self):
        self.lifted = True

    def focus_force(self):
        self.focused = True

    def grab_set(self):
        self.grabbed = True

    def bind(self, event, callback, add=None):
        self.events[event] = callback


class Host:
    def __init__(self, with_history=True):
        self.video_path = 'active_video.avi'
        self.wls_historico = [
            {'video_path': self.video_path, 'frame': 5, 'lado': 'dir'},
            {'video_path': self.video_path, 'frame': 5, 'lado': 'esq'},
        ] if with_history else []
        self.wls_last_frame = 5
        self.option_win = DummyPopup()
        self.analyze_states = []

    def _set_analyze_button_state(self, active):
        self.analyze_states.append(active)


def setup_fake_widgets(monkeypatch):
    DummyPopup.instances.clear()
    dummy_ctk = ModuleType('customtkinter')
    dummy_ctk.CTkToplevel = DummyPopup
    dummy_ctk.CTkSegmentedButton = DummyControl
    dummy_ctk.CTkFrame = DummyControl
    monkeypatch.setitem(sys.modules, 'customtkinter', dummy_ctk)
    monkeypatch.setattr(wls_diagnostics, 'ui_label', DummyControl)
    monkeypatch.setattr(wls_diagnostics, 'ui_entry', DummyControl)
    monkeypatch.setattr(wls_diagnostics, 'ui_button', DummyControl)
    monkeypatch.setattr(branding, 'configure_child_window', lambda win, *args: win)
    monkeypatch.setattr(branding, 'branded_dialog_heading', lambda win, *args, **kwargs: None)


def test_selector_closes_topmost_analyze_and_stays_alive(monkeypatch):
    setup_fake_widgets(monkeypatch)
    host = Host()
    topmost_menu = host.option_win
    selector = wls_diagnostics.open_wls_diagnostic(host)
    assert not topmost_menu.is_open
    assert host.option_win is None
    assert host.analyze_states == [False]
    assert selector.is_open
    assert host._wls_diagnostic_selection is selector
    assert selector.timings and selector.timings[-1][0] == 50
    selector.timings[-1][1]()
    assert selector.shown and selector.lifted and not selector.grabbed
    assert selector.is_open

    # A second invocation must raise the existing selector, not hide it.
    count = len(DummyPopup.instances)
    assert wls_diagnostics.open_wls_diagnostic(host) is selector
    assert len(DummyPopup.instances) == count
    assert selector.is_open

    # Closing via the window-manager X releases the owned reference.
    selector.events['WM_DELETE_WINDOW']()
    assert not selector.is_open
    assert host._wls_diagnostic_selection is None


def test_empty_history_raises_visible_warning_after_closing_analyze(monkeypatch):
    setup_fake_widgets(monkeypatch)
    host = Host(with_history=False)
    warnings = []
    from tkinter import messagebox
    monkeypatch.setattr(messagebox, 'showwarning', lambda *args, **kwargs: warnings.append((args, kwargs)))
    assert wls_diagnostics.open_wls_diagnostic(host) is None
    assert not host.option_win
    assert warnings and warnings[0][1]['parent'] is host
    assert host.analyze_states == [False]
