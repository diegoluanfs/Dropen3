"""Regression tests: Tangent Points must survive Restart and change fresh WLS data.

A WLS Full Diagnostic must NEVER silently choose the prior run's points for the
same frame. All tests avoid Tk/HighGUI and real video devices.
"""
from __future__ import annotations

import ast
import math
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt
import pytest

from dropen3.ui import wls_diagnostics as diagnostic
from dropen3.workflows import wls_runtime
from dropen3.workflows.media_types import media_kind

ROOT = Path(__file__).resolve().parents[1]


def _load_method(path, name, namespace):
    """Execute only the actual AST of a method, without importing CTk."""
    source = (ROOT / path).read_text(encoding='utf-8')
    functions = [item for item in ast.parse(source).body if isinstance(item, ast.FunctionDef)]
    functions += [item for cls in ast.parse(source).body if isinstance(cls, ast.ClassDef)
                  for item in cls.body if isinstance(item, ast.FunctionDef)]
    func = next(item for item in functions if item.name == name)
    exec(compile(ast.Module(body=[func], type_ignores=[]), path, 'exec'), namespace)
    return namespace[name]


def test_tangent_points_can_change_real_scientific_results_on_fixed_contour():
    calc = _load_method('dropen3/science/legacy_methods.py', 'angulo_interno_base_wls',
                        {'np': np, 'math': math})
    # Same deterministic contour at the same baseline; only n changes.
    x = np.arange(20, 180)
    y = (140 - 0.003*(x - 20)*(180 - x)).astype(int)
    contour = np.array([[[int(xi), int(yi)]] for xi, yi in zip(x, y)], dtype=np.int32)
    few = calc(contour, 140, n_pontos_tangente=5)
    many = calc(contour, 140, n_pontos_tangente=60)
    assert len(few[4]) == 5 and len(few[5]) == 5
    assert len(many[4]) == 60 and len(many[5]) == 60
    assert not np.isclose(few[0], many[0], atol=0.5)
    assert not np.isclose(few[1], many[1], atol=0.5)


def _record(app, requested, frame=12):
    x = np.linspace(45, 76, requested)
    y = 80 + .025*(x - 45)**2
    binary = np.zeros((120, 220), np.uint8)
    diagnostic.record_wls_frame(
        app, frame_idx=frame, fps=200, binary=binary,
        left_points=np.column_stack((x, y)), right_points=None,
        left_contact=(45, 80), right_contact=None,
        left_angle=86, right_angle=float('nan'),
        tangent_points_requested=requested,
    )


def test_recording_same_frame_replaces_previous_run_observation_and_count():
    app = SimpleNamespace(video_path='experiment.avi')
    diagnostic.clear_wls_history(app)
    _record(app, 5)
    assert len(app.wls_historico) == 1
    _record(app, 60)
    assert len(app.wls_historico) == 1
    record = diagnostic._choose_record(app.wls_historico, 12, 'esq')
    assert record['tangent_points_requested'] == 60
    assert record['tangent_points_used'] == 60
    assert len(record['x_pts']) == 60


def test_wls_diagnostic_displays_real_parameter_from_that_record():
    app = SimpleNamespace(video_path='experiment.avi')
    diagnostic.clear_wls_history(app)
    _record(app, 60)
    record = app.wls_historico[0]
    fig = diagnostic.make_wls_figure(record, raw_frame=np.zeros((120, 220, 3), np.uint8))
    try:
        texts = [t.get_text() for t in fig.texts]
        assert any('Tangent Points requested: 60' in t and 'Points used (LEFT): 60' in t for t in texts)
    finally:
        plt.close(fig)


@pytest.mark.parametrize('method,loop_name', [
    ('WCA_WLS_DINAMICO', 'processar_proximo_frame_wls'),
    ('WCA_WLS_PRIMEIRO_FRAME', 'processar_proximo_frame_wls_novo'),
])
def test_restart_preserves_tangent_setting_but_invalidates_earlier_diagnostics_and_loop(method, loop_name):
    restart = _load_method('dropen3/ui/actions.py', 'restart_video', {
        'media_kind': media_kind, 'cv2': cv2,
        'cancel_wls_scheduled_frame': wls_runtime.cancel_wls_scheduled_frame,
        'clear_wls_history': diagnostic.clear_wls_history,
    })

    class FakeTree:
        def __init__(self):
            self.rows = ['old row']
        def get_children(self):
            return self.rows[:]
        def delete(self, row):
            self.rows.remove(row)

    class FakeCapture:
        def __init__(self):
            self.positions = []
        def isOpened(self):
            return True
        def set(self, key, value):
            self.positions.append((key, value))

    app = SimpleNamespace(
        current_mode='HIS', ultimo_metodo_selecionado=method,
        video_path='experiment.avi', n_pontos_tangente_val=60,
        cap=None, cap_vel=None, cap_histerese=FakeCapture(),
        tree=FakeTree(), tree_secondary=FakeTree(),
        lbl_status=SimpleNamespace(configure=lambda **kw: None),
        video_slider_var=SimpleNamespace(set=lambda value: None),
        _wls_after_id=17, ultimo_bin_img=np.ones((8, 8), np.uint8),
    )
    cancelled = []
    app.after_cancel = cancelled.append
    diagnostic.clear_wls_history(app)
    _record(app, 5)
    assert app.wls_historico[0]['tangent_points_requested'] == 5
    observed = []

    def process_next():
        observed.append(app.n_pontos_tangente_val)
        _record(app, app.n_pontos_tangente_val)

    setattr(app, loop_name, process_next)
    restart(app)
    assert cancelled == [17]
    assert app._wls_after_id is None
    assert not hasattr(app, 'ultimo_bin_img')
    assert app.n_pontos_tangente_val == 60
    assert observed == [60]
    assert len(app.wls_historico) == 1
    assert app.wls_historico[0]['tangent_points_requested'] == 60
    assert not app.tree.get_children()
    assert (cv2.CAP_PROP_POS_FRAMES, 0) in app.cap_histerese.positions


def test_pending_callback_from_previous_run_is_ignored_even_if_tk_invokes_it():
    tasks = {}
    cancelled = []
    callbacks = []
    app = SimpleNamespace()
    app.after = lambda delay, cb: tasks.setdefault(len(tasks)+1, cb) and len(tasks)
    app.after_cancel = cancelled.append
    wls_runtime.schedule_wls_frame(app, 10, lambda: callbacks.append('old'))
    old_tick = tasks[1]
    wls_runtime.cancel_wls_scheduled_frame(app)
    wls_runtime.schedule_wls_frame(app, 10, lambda: callbacks.append('new'))
    old_tick()  # can occur after cancellation in an overlapping Tk callback
    assert callbacks == []
    tasks[2]()
    assert callbacks == ['new']
    assert cancelled == [1]


def test_both_hysteresis_workflows_use_updated_slider_value_per_processed_frame():
    source = (ROOT / 'dropen3/workflows/hysteresis.py').read_text(encoding='utf-8')
    for method in ('processar_proximo_frame_wls', 'processar_proximo_frame_wls_novo'):
        text = ast.get_source_segment(source, next(
            item for cls in ast.parse(source).body if isinstance(cls, ast.ClassDef)
            for item in cls.body if isinstance(item, ast.FunctionDef) and item.name == method))
        assert "getattr(self, 'n_pontos_tangente_val', 30)" in text
        assert 'n_pontos_tangente=n_tangente' in text
        assert 'tangent_points_requested=n_tangente' in text
    settings = (ROOT / 'dropen3/ui/settings.py').read_text(encoding='utf8')
    assert 'number_of_steps=95' in settings
