"""Regression: impact parameter confirmation stays visible when a window shrinks."""
from __future__ import annotations

import ast
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

import pytest

from dropen3.ui.appearance import tk_button, tk_entry, tk_label
from dropen3.ui.branding import configure_child_window, position_child_window

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'dropen3/workflows/impact.py'


def _isolated_impact_parameters():
    """Execute the actual migrated method without importing CustomTkinter."""
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    klass = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == 'ImpactMixin')
    method = next(node for node in klass.body if isinstance(node, ast.FunctionDef)
                  and node.name == 'configurar_parametros_velocidade')
    isolated = ast.ClassDef(name='ImpactForTest', bases=[], keywords=[],
                            body=[method], decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[isolated], type_ignores=[]))
    environment = {'tk': tk, 'tk_label': tk_label, 'tk_entry': tk_entry,
                   'tk_button': tk_button, 'configure_child_window': configure_child_window,
                   'position_child_window': position_child_window,
                   'messagebox': messagebox}
    exec(compile(module, str(SOURCE), 'exec'), environment)
    return environment['ImpactForTest'].configurar_parametros_velocidade


def _descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from _descendants(child)


def test_parameter_dialog_has_fixed_footer_and_scrollable_form():
    source = SOURCE.read_text(encoding='utf-8')
    tree = ast.parse(source)
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ImpactMixin')
    method = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == 'configurar_parametros_velocidade')
    snippet = '\n'.join(source.splitlines()[method.lineno - 1:method.end_lineno])
    assert 'side="bottom"' in snippet
    assert 'tk.Scrollbar(' in snippet
    assert 'dialog.minsize(min_w, min_h)' in snippet
    assert 'form.winfo_reqheight()' in snippet
    assert 'Confirm and Continue' in snippet
    assert 'self.wait_window(dialog)' in snippet


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
def test_resize_cannot_hide_confirm_and_continue(scale):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical desktop unavailable; run under xvfb-run')
    root.tk.call("tk", "scaling", scale)
    root.geometry("500x300+30+30")
    root.update()
    result = {}
    errors = []

    def probe():
        try:
            windows = [win for win in root.winfo_children()
                       if isinstance(win, tk.Toplevel) and win.winfo_exists()]
            assert len(windows) == 1
            dialog = windows[0]
            assert dialog.title() == 'Analysis Parameters Configuration'
            confirm = next(widget for widget in _descendants(dialog)
                           if isinstance(widget, tk.Button)
                           and widget.cget('text') == 'Confirm and Continue')
            entries = [widget for widget in _descendants(dialog)
                       if isinstance(widget, tk.Entry)]
            assert len(entries) == 11
            canvas = next(child for child in _descendants(dialog) if isinstance(child, tk.Canvas))
            assert any(isinstance(child, tk.Scrollbar) for child in _descendants(dialog))
            min_w, min_h = dialog.minsize()
            assert min_w >= 320 and min_h >= 300
            assert dialog.winfo_height() >= min_h

            for geometry in ('200x160', '250x200', f'{min_w}x{min_h}'):
                dialog.geometry(geometry)
                dialog.update_idletasks()
                dialog.update()
                assert dialog.winfo_width() >= min_w
                assert dialog.winfo_height() >= min_h
                assert confirm.winfo_ismapped()
                # Confirm stays inside the client's visible content, not
                # below the window when the user drags the lower border.
                assert confirm.winfo_rooty() + confirm.winfo_height() <= (dialog.winfo_rooty() + dialog.winfo_height())

            # The last row remains reachable even with the dialog minimized.
            canvas.yview_moveto(1.0)
            dialog.update()
            assert entries[-1].winfo_rooty() + entries[-1].winfo_height() <= (canvas.winfo_rooty() + canvas.winfo_height())

            entries[0].delete(0, 'end')
            entries[0].insert(0, '2500.0')
            confirm.invoke()
        except BaseException as exc:
            errors.append(exc)
            for window in root.winfo_children():
                if isinstance(window, tk.Toplevel):
                    window.destroy()

    try:
        root.after(100, probe)
        result = _isolated_impact_parameters()(root)
        if errors:
            raise errors[0]
        assert result['fps_real'] == 2500.0
        assert result['escala'] == 0.01
    finally:
        root.destroy()


def test_closing_parameters_without_confirmation_keeps_original_defaults():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Graphical desktop unavailable; run under xvfb-run')
    root.withdraw()
    try:
        root.after(80, lambda: next(win for win in root.winfo_children()
                                    if isinstance(win, tk.Toplevel)).destroy())
        result = _isolated_impact_parameters()(root)
        assert result['fps_real'] == 10000.0
        assert result['frames_antes'] == 3
        assert result['tensao'] == 0.072
    finally:
        root.destroy()
