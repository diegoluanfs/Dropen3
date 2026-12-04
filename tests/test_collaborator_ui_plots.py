"""Collaborator-specific UX, alternate plot, and scientific-isolation checks."""
from pathlib import Path
import ast
from types import SimpleNamespace
import numpy as np
import cv2
import pytest

from dropen3.ui import guidance, analysis_plots
from dropen3.ui.frame_picker import FramePicker
from dropen3.ui.branding import show_branded_preview
from dropen3.workflows.spray_tracking import associate_global_droplets

ROOT = Path(__file__).resolve().parents[1]


def test_each_guidance_step_has_different_color():
    steps = [guidance.FRAME_SELECT, guidance.BACKGROUND, guidance.BASE_AUTO,
             guidance.BASE_CONFIRM, guidance.MANUAL_BASE, guidance.ROI,
             guidance.THREE_POINTS, guidance.REVIEW_ROI, guidance.REVIEW_EDGES,
             guidance.REVIEW_POINTS, guidance.REVIEW_FIT]
    backgrounds = [guidance.banner_color(step) for step in steps]
    assert len(set(backgrounds)) == len(steps)
    for step, color in zip(steps, backgrounds):
        pixels = np.zeros((500, 850, 3), np.uint8)
        guidance.draw_guidance(pixels, step)
        assert np.all(pixels[0, 0] == color)
        assert np.any(pixels[:guidance.guidance_height(850, step), :, 1] > 150)


def test_frame_picker_uses_normal_resizable_window_and_no_logo(monkeypatch):
    calls = []
    monkeypatch.setattr(cv2, 'namedWindow', lambda name, flags: calls.append((name, flags)))
    monkeypatch.setattr(cv2, 'resizeWindow', lambda name, w, h: calls.append(('resize',w,h)))
    monkeypatch.setattr(cv2, 'moveWindow', lambda name, x, y: calls.append(('move',x,y)))
    monkeypatch.setattr(cv2, 'setMouseCallback', lambda *a: None)
    monkeypatch.setattr(cv2, 'imshow', lambda *a: None)
    owner=SimpleNamespace(winfo_screenwidth=lambda:1280, winfo_screenheight=lambda:900,
                          winfo_rootx=lambda:0,winfo_rooty=lambda:0,
                          sidebar=SimpleNamespace(winfo_width=lambda:220))
    picker=FramePicker(owner, 'WLS Frame', guidance.FRAME_SELECT)
    assert calls[0] == ('WLS Frame', cv2.WINDOW_NORMAL | cv2.WINDOW_GUI_NORMAL)
    assert any(x[0]=='resize' for x in calls)
    assert any(x[0]=='move' for x in calls)
    assert picker.logo_height==0 and picker.header==picker.guidance_height + picker.toolbar_height


def test_binary_mask_has_no_inserted_logo_or_header(monkeypatch):
    frames=[]
    monkeypatch.setattr(cv2,'imshow',lambda name, pixels:frames.append(pixels.copy()))
    image=np.arange(12,dtype=np.uint8).reshape(3,4)
    show_branded_preview('Binary WLS',image)
    np.testing.assert_array_equal(frames[0],image)


def test_track_series_and_peak_distribution_from_collaborator():
    rows=[(0,0.0,2,5,0.12,10,10),(1,0.1,2,6,0.19,11,10),
          (2,0.2,2,4,0.15,13,10),(0,0.0,7,3,0.08,30,30),
          (0,'n/a',8,3,0.09,12,12),(1,0.3,7,4,-0.1,22,22)]
    tracks=analysis_plots.secondary_tracks(rows)
    assert list(tracks)==[2,7]
    assert tracks[2]==[(0.0,0.12),(0.1,0.19),(0.2,0.15)]
    assert analysis_plots.max_diameter_per_droplet(rows)=={2:0.19,7:0.08}


def test_collaborator_global_matching_improves_assignment_and_is_default():
    # Early greedy matching can consume the only nearby match for droplet 2.
    prev={1:{'pos':(0,0)},2:{'pos':(2,0)}}
    detections=[{'pos':(1,0)},{'pos':(-1,0)}]
    active,next_id=associate_global_droplets(prev,detections,3, max_distance=2.5)
    assert active[1] is detections[1]
    assert active[2] is detections[0]
    assert next_id==3
    # The collaborator's assignment is the default; greedy remains for comparisons.
    source=(ROOT/'dropen3/workflows/impact.py').read_text(encoding='utf8')
    assert 'if use_global is None or use_global.get():' in source
    assert 'Historical greedy association remains available for comparison.' in source
    settings=(ROOT/'dropen3/ui/settings.py').read_text(encoding='utf8')
    assert 'self.spray_global_matching = ctk.BooleanVar(value=True)' in settings


def test_style_hysteresis_graphs_and_impact_readability():
    import matplotlib
    matplotlib.use('Agg',force=True)
    import matplotlib.pyplot as plt
    before=set(plt.get_fignums())
    fig,ax=plt.subplots(figsize=(4,3))
    ax.plot([0,1],[1,2],label='Left')
    ax.set_xlabel('Diameter (px)')
    ax.set_ylabel('Angle (°)')
    ax.set_title('Hysteresis')
    ax.legend()
    analysis_plots.style_analysis_plots(plt,'HIS_ANG_DIA',before)
    assert tuple(round(x,2) for x in fig.get_size_inches())==(9.0,6.5)
    assert ax.xaxis.label.get_fontsize()==analysis_plots.value("charts", "axis_label")
    assert ax.title.get_fontsize()==analysis_plots.value("charts", "title")
    plt.close(fig)
    before=set(plt.get_fignums())
    fig,ax=plt.subplots(figsize=(4,3))
    ax.set_title('Impact')
    analysis_plots.style_analysis_plots(plt,'DROP_DIA',before)
    assert ax.title.get_fontsize()==analysis_plots.value("charts", "title")
    plt.close(fig)


def test_child_windows_no_content_logo():
    # Check the modules responsible for creating child windows.
    filenames = (
        'ui/layout.py',
        'workflows/impact.py',
        'workflows/video_frames_panel.py',
    )

    for filename in filenames:
        source = (ROOT / 'dropen3' / filename).read_text(
            encoding='utf8'
        )
        assert 'window_logo(' not in source

        calls = [
            item for item in ast.walk(ast.parse(source))
            if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name)
            and item.func.id == 'configure_child_window'
        ]
        assert calls, filename

    # The segmentation workflow delegates window creation.
    source = (
        ROOT / 'dropen3/workflows/segmentation.py'
    ).read_text(encoding='utf8')

    assert 'window_logo(' not in source

    method = next(
        item for item in ast.walk(ast.parse(source))
        if isinstance(item, ast.FunctionDef)
        and item.name == 'gerar_imagens_do_video_test'
    )

    assert any(
        isinstance(item, ast.Call)
        and isinstance(item.func, ast.Name)
        and item.func.id == 'open_video_frames_panel'
        for item in ast.walk(method)
    )
