"""Regression coverage for the Analyze window policy."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from dropen3.ui import analyze_modeless as modeless

ROOT = Path(__file__).resolve().parents[1]


def find_method(relative, name):
    tree = ast.parse((ROOT / relative).read_text(encoding='utf-8-sig'))
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)


@pytest.mark.parametrize('file,name', [
    ('dropen3/workflows/segmentation.py', 'gerar_imagens_do_video_test'),
    ('dropen3/workflows/segmentation.py', 'gerar_imagens_do_video_com_mascara'),
    ('dropen3/ui/wls_diagnostics.py', 'open_wls_diagnostic'),
    ('dropen3/ui/actions.py', 'plot_graph'),
])
def test_analyze_actions_do_not_acquire_modal_grab_or_block_plot(file, name):
    node = find_method(file, name)
    for n in ast.walk(node):
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
            continue
        assert n.func.attr not in ('grab_set', 'grab_set_global', 'wait_window', 'mainloop')
        if n.func.attr == 'show' and isinstance(n.func.value, ast.Name) and n.func.value.id == 'plt':
            assert any(k.arg == 'block' and isinstance(k.value, ast.Constant) and k.value.value is False for k in n.keywords)


def test_session_guard_ignores_home_navigation_but_rejects_reset(monkeypatch):
    warnings = []
    monkeypatch.setattr(modeless.messagebox, 'showwarning', lambda *a, **k: warnings.append(k))
    app = SimpleNamespace(video_path='clip.mp4', ultimo_metodo_selecionado='DROP_QUARTO', _active_media_view='analysis')
    session = modeless.capture_session(app)
    app._active_media_view = 'original'
    app._original_frame_idx = 140
    assert modeless.require_current_session(app, session, None)
    app._analyze_session_epoch = 1
    assert not modeless.require_current_session(app, session, None)
    assert len(warnings) == 1


@pytest.mark.parametrize('name', ['gerar_imagens_do_video_test', 'gerar_imagens_do_video_com_mascara'])
def test_real_export_form_leaves_main_window_interactive(name, tmp_path):
    import tkinter as tk
    import customtkinter as ctk
    from dropen3.workflows.segmentation import SegmentationMixin

    class Host(SegmentationMixin, ctk.CTk):
        pass

    try:
        root = Host()
    except tk.TclError as exc:
        pytest.skip(f'GUI unavailable: {exc}')
    try:
        path = tmp_path / 'clip.mp4'
        path.touch()  # Only the parameter dialog opens; no decoding occurs.
        root.video_path = str(path)
        root.ultimo_metodo_selecionado = 'DROP_QUARTO'
        root.geometry('900x700')
        calls = []
        btn = ctk.CTkButton(root, text='Home', command=lambda: calls.append('home'))
        btn.pack()
        root.update()
        getattr(root, name)()
        root.update()
        forms = [w for w in root.winfo_children() if isinstance(w, ctk.CTkToplevel)]
        assert len(forms) == 1
        form = forms[0]
        assert root.grab_current() is None
        assert not int(form.attributes('-topmost'))
        entries = []
        def collect(w):
            if isinstance(w, ctk.CTkEntry):
                entries.append(w)
            for child in w.winfo_children():
                collect(child)
        collect(form)
        assert entries
        entry = entries[0]
        entry.delete(0, 'end')
        entry.insert(0, '123')
        btn.invoke()
        root.update()
        assert calls == ['home']
        assert form.winfo_exists() and entry.get() == '123'
        form.destroy()
        root.update()
        assert root.grab_current() is None
    finally:
        root.destroy()
