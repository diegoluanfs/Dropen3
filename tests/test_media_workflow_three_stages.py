"""End-to-end three-state button gating, without running a graphical event loop."""
from __future__ import annotations

import ast
from pathlib import Path

from dropen3.ui.appearance import value
from dropen3.ui.media_home import MediaHomeMixin

ROOT = Path(__file__).resolve().parents[1]
GREY = value('interface','media_action_disabled_color')

class MockWidget:
    def __init__(self, *, slider=False):
        self.attrs = {
            'fg_color':'#123456','hover_color':'#234567',
            'button_color':'#345678','button_hover_color':'#456789','progress_color':'#567890',
        }
        self.slider=slider
    def cget(self, attr):
        return self.attrs[attr]
    def configure(self, **kw):
        self.attrs.update(kw)

class MockTable:
    def __init__(self): self.rows=[]
    def get_children(self): return self.rows

class MockHost(MediaHomeMixin):
    names = (
        'btn_home','btn_edge_detection','btn_save_image','btn_reset_toolbar',
        'btn_analysis_home','btn_analyze','btn_data_table','btn_save_data',
        'btn_prev','btn_play','btn_next','btn_zoom_in','btn_zoom_out',
        'btn_zoom_reset','btn_toggle_zoom','btn_start_an','btn_reset_an',
        'btn_restart_an'
    )
    slider_names = ('video_slider','slider_pan_lateral','slider_pan_inferior')
    def __init__(self):
        self._init_media_homes()
        self.show_edges=False
        self.tree=MockTable()
        self.analysis_active=False
        self.vel_active=False
        for name in self.names: setattr(self,name,MockWidget())
        for name in self.slider_names: setattr(self,name,MockWidget(slider=True))
    def after_cancel(self,*args): pass


def check(host, stage):
    media={'btn_home','btn_edge_detection','btn_save_image','btn_reset_toolbar',
           'btn_prev','btn_play','btn_next','btn_zoom_in','btn_zoom_out',
           'btn_zoom_reset','btn_toggle_zoom','btn_start_an','btn_reset_an'}
    analysis={'btn_analysis_home','btn_analyze','btn_data_table','btn_save_data',
              'btn_restart_an'}
    assert media | analysis == set(host.names)
    for name in host.names:
        widget=getattr(host,name)
        enabled = (stage >= 1 if name in media else stage >= 2)
        if name in ('btn_prev', 'btn_play', 'btn_next'):
            enabled = enabled and host._active_media_view == 'original'
        assert widget.cget('state')==('normal' if enabled else 'disabled'), (stage,name)
        if not enabled:
            assert widget.cget('fg_color')==GREY, (stage,name)
            assert widget.cget('hover_color')==GREY, (stage,name)
        else:
            assert widget.cget('fg_color')!=GREY
    for name in host.slider_names:
        widget=getattr(host,name)
        assert widget.cget('state')==('disabled' if stage==0 else 'normal')
        assert widget.cget('button_color')==(GREY if stage==0 else '#345678')


def test_transitions_media_then_analysis_and_back(tmp_path):
    host=MockHost()
    host._sync_media_action_buttons()
    check(host,0)
    assert not host._mark_analysis_started()
    check(host,0)
    # A method's file selector and Import share the same acceptance boundary.
    img=tmp_path/'original.png';img.write_bytes(b'valid media selected by dialog')
    host._remember_original_media(str(img))
    check(host,1)
    host._activate_analysis_source(str(img))
    check(host,1)
    # Pause and completion must not remove analysis-only controls.
    assert host._mark_analysis_started()
    check(host,2)
    host.analysis_active=False
    host._sync_media_action_buttons()
    check(host,2)
    host.show_edges=True
    host._sync_media_action_buttons()
    assert host.btn_edge_detection.cget('fg_color')==value('interface','edge_detection_on_color')
    # A different imported file returns to the accepted-media-only state.
    img2=tmp_path/'new.png';img2.write_bytes(b'new valid media')
    host._remember_original_media(str(img2))
    check(host,1)
    assert not host.show_edges
    host._reset_media_homes()
    check(host,0)


def test_cancelled_method_does_not_unlock_analysis(tmp_path):
    host=MockHost();path=tmp_path/'video.mp4';path.write_bytes(b'validated elsewhere')
    host._remember_original_media(str(path))
    host._run_selected_method(lambda: None)
    check(host,1)
    host._run_selected_method(lambda: setattr(host,'analysis_active',True))
    check(host,2)


def test_static_method_with_results_unlocks_analysis(tmp_path):
    host=MockHost();path=tmp_path/'image.png';path.write_bytes(b'validated elsewhere')
    host._remember_original_media(str(path))
    host._run_selected_method(lambda: host.tree.rows.append('measurement-1'))
    check(host,2)


def test_layout_method_launchers_all_go_through_state_gate():
    tree=ast.parse((ROOT/'dropen3/ui/layout.py').read_text(encoding='utf-8'))
    layout=next(c for c in tree.body if isinstance(c,ast.ClassDef) and c.name=='LayoutMixin')
    setup=next(m for m in layout.body if isinstance(m,ast.FunctionDef) and m.name=='setup_ui')
    menu=next(m for m in layout.body if isinstance(m,ast.FunctionDef) and m.name=='show_sub_menu')
    setup_src=ast.unparse(setup)
    menu_src=ast.unparse(menu)
    for btn in ('btn_home','btn_save_image','btn_reset_toolbar'):
        assert f'self.{btn} = ui_button' in setup_src
    assert menu_src.count('self._run_selected_method(')>=8
    assert 'self._sync_media_action_buttons()' in setup_src
