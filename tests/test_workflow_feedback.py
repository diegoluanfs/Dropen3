"""Regression coverage for user-facing guidance and destructive UI actions."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from dropen3.ui.workflow_feedback import (
    ACCENT, GROUPS, METHODS, cancel_method_hint, confirm_reset, pulse_analysis_methods,
)

ROOT = Path(__file__).resolve().parents[1]


class Button:
    def __init__(self, label, state='normal', mapped=True):
        self.options = dict(text=label, state=state, fg_color='blue', hover_color='navy',
                            border_color=('gray20', 'gray80'), border_width=0)
        self.original = self.options.copy()
        self.exists = True
        self.mapped = mapped
        self.changes = []
    def cget(self, name): return self.options[name]
    def winfo_exists(self): return self.exists
    def winfo_ismapped(self): return self.mapped
    def configure(self, **kwargs):
        assert self.exists
        self.options.update(kwargs)
        self.changes.append(kwargs)


class Menu:
    def __init__(self, buttons):
        self.buttons = buttons
        self.pending = {}
        self.counter = 0
    def winfo_exists(self): return True
    def winfo_children(self): return self.buttons
    def after(self, ms, callback):
        assert ms == 450
        self.counter += 1
        self.pending[self.counter] = callback
        return self.counter
    def after_cancel(self, key): self.pending.pop(key, None)
    def step(self):
        key = next(iter(self.pending))
        self.pending.pop(key)()
    def drain(self):
        for _ in range(20):
            if not self.pending: return
            self.step()
        pytest.fail('Animation did not terminate')


def host(labels=GROUPS):
    buttons = [Button(label) for label in sorted(labels)]
    return SimpleNamespace(menu_container=Menu(buttons)), buttons


def test_three_pulses_restore_original_appearance():
    owner, buttons = host()
    info = Button('INFORMATIONS & GUIDELINES')
    owner.menu_container.buttons.append(info)
    pulse_analysis_methods(owner)
    assert all(b.cget('border_color') == ACCENT for b in buttons[:-1])
    owner.menu_container.drain()
    for b in buttons[:-1]:
        assert b.options == b.original
        assert sum(c.get('border_color') == ACCENT for c in b.changes) == 3
        assert all('fg_color' not in c and 'hover_color' not in c for c in b.changes)
    assert not info.changes
    assert owner._method_hint_session is None


@pytest.mark.parametrize('labels',[{'Tangent method','Polynomial Fit','Three points'},
    {'Weighted Least Squares','WLS (Pre-deposited Drop)'},
    {'Envelope-Diameter Method','Interfacial Baseline Method','Spray & Secondary Droplets'}])
def test_submenu_uses_visible_methods_without_navigation(labels):
    owner, buttons = host(labels)
    back = Button('← Return')
    owner.menu_container.buttons.append(back)
    pulse_analysis_methods(owner)
    assert all(b.cget('border_color') == ACCENT for b in buttons[:-1])
    assert not back.changes
    owner.menu_container.drain()
    assert all(b.options == b.original for b in buttons)


def test_disabled_and_unmapped_buttons_are_not_highlighted():
    owner, buttons = host()
    buttons[0].options['state'] = 'disabled'
    buttons[1].mapped = False
    pulse_analysis_methods(owner)
    assert not buttons[0].changes and not buttons[1].changes
    assert buttons[2].cget('border_color') == ACCENT
    owner.menu_container.drain()


def test_repeated_warning_does_not_stack_timers():
    owner, buttons = host()
    pulse_analysis_methods(owner)
    first = next(iter(owner.menu_container.pending.values()))
    pulse_analysis_methods(owner)
    assert len(owner.menu_container.pending) == 1
    first()  # Even a stale callback cannot modify the new session.
    assert len(owner.menu_container.pending) == 1
    owner.menu_container.drain()
    assert all(b.options == b.original for b in buttons)


def test_navigation_during_pulse_is_safe():
    owner, buttons = host()
    pulse_analysis_methods(owner)
    for b in buttons: b.exists = False
    new = Button('Tangent method')
    owner.menu_container.buttons = [new]
    owner.menu_container.drain()
    assert not new.changes
    assert owner._method_hint_session is None


def test_cancel_restores_and_cancels_pending_callback():
    owner, buttons = host()
    pulse_analysis_methods(owner)
    cancel_method_hint(owner)
    assert not owner.menu_container.pending
    assert all(b.options == b.original for b in buttons)


@pytest.mark.parametrize('action_name',['reset_all','reset_analysis'])
@pytest.mark.parametrize('answer',[False,None,True])
def test_reset_requires_explicit_yes(action_name, answer):
    owner, _ = host()
    action = Mock()
    setattr(owner, action_name, action)
    dialogs = SimpleNamespace(askyesno=Mock(return_value=answer))
    assert confirm_reset(owner, dialogs, getattr(owner, action_name)) is (answer is True)
    assert action.call_count == int(answer is True)
    assert dialogs.askyesno.call_args.kwargs['default'] == 'no'
    assert dialogs.askyesno.call_args.kwargs['parent'] is owner
    assert not owner._workspace_reset_prompt_open


def test_dialog_failure_does_not_reset():
    owner, _ = host()
    action = Mock()
    dialogs = SimpleNamespace(askyesno=Mock(side_effect=RuntimeError('dialog failed')))
    with pytest.raises(RuntimeError): confirm_reset(owner, dialogs, action)
    action.assert_not_called()
    assert not owner._workspace_reset_prompt_open


def test_reentrant_reset_is_blocked():
    owner, _ = host()
    action = Mock()
    dialogs = SimpleNamespace()
    def ask(*a, **k):
        assert confirm_reset(owner, dialogs, action) is False
        return True
    dialogs.askyesno = ask
    assert confirm_reset(owner, dialogs, action)
    action.assert_called_once()


def test_no_method_branch_and_reset_buttons_are_wired():
    actions = ast.parse((ROOT/'dropen3/ui/actions.py').read_text(encoding='utf-8'))
    start = next(n for n in ast.walk(actions) if isinstance(n,ast.FunctionDef) and n.name=='start_analysis')
    branch = next(n for n in ast.walk(start) if isinstance(n,ast.If) and ast.unparse(n.test)=='not tem_metodo')
    assert ast.unparse(branch.body[-2]) == 'pulse_analysis_methods(self)'
    assert isinstance(branch.body[-1],ast.Return)
    assert any('No analysis method selected!' in ast.unparse(n) for n in branch.body)
    layout = ast.parse((ROOT/'dropen3/ui/layout.py').read_text(encoding='utf-8'))
    setup = next(n for n in ast.walk(layout) if isinstance(n,ast.FunctionDef) and n.name=='setup_ui')
    for name, action in [('btn_reset_an','reset_all'),('btn_reset_toolbar','reset_analysis')]:
        assign = next(n for n in ast.walk(setup) if isinstance(n,ast.Assign) and any(ast.unparse(t)=='self.'+name for t in n.targets))
        command = ast.unparse(next(k.value for k in assign.value.keywords if k.arg=='command'))
        accepted = {f'lambda: confirm_reset(self, messagebox, self.{action})'}
        if name=='btn_reset_toolbar': accepted.add('lambda: confirm_workspace_reset(self, messagebox)')
        assert command in accepted
