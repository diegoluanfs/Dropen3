"""Regression tests for absolute/relative timing and clearer panel diagnostics."""
from fractions import Fraction
from types import SimpleNamespace
import pytest
from dropen3.workflows.panel_frame_selection import (
    ABSOLUTE, RELATIVE, FRAME_MODE, TIME_MODE, build_selection,
    video_information, measured_information, missing_measurements, add_selection_controls)
from dropen3.workflows.wls_panel_cache import PanelError


def select(**kwargs):
    args=dict(mode=TIME_MODE,initial=26,interval=10,targets='0,5,7',rows=1,columns=3,
              reference=138,fps=30,unit='s',minimum=1,total=240,origin=RELATIVE)
    args.update(kwargs)
    return build_selection(**args)


def info(**kwargs):
    args=dict(total=240,file_fps=30,minimum=1,reference=138,fps=30,unit='s',origin=RELATIVE)
    args.update(kwargs)
    return video_information(**args)


def test_user_example_reports_each_invalid_target():
    with pytest.raises(PanelError) as e: select()
    text=str(e.value)
    assert '5 s → frame 288' in text and '7 s → frame 348' in text
    assert 'Valid frames: 1–240' in text and 'Maximum target time: 3.4 s' in text
    assert '0 s → frame 138' not in text


@pytest.mark.parametrize('minimum', [0,1])
def test_absolute_starts_at_first_physical_frame(minimum):
    p=select(minimum=minimum,origin=ABSOLUTE,reference='ignored')
    assert p.indices==[minimum,minimum+150,minimum+210]
    assert p.reference==minimum and p.origin==ABSOLUTE
    assert all(f.actual==f.requested for f in p.frames)


def test_relative_valid_user_example():
    assert select(targets='0,1,3').indices==[138,168,228]
    assert select(reference=1).indices==[1,151,211]


def test_frame_interval_with_both_origins():
    a=select(mode=FRAME_MODE,origin=ABSOLUTE)
    r=select(mode=FRAME_MODE,origin=RELATIVE)
    assert a.indices==r.indices==[26,36,46]
    assert a.frames[0].actual==Fraction(25,30)
    assert r.frames[0].actual==Fraction(-112,30)


def test_wls_virtual_origin_backward_compatible():
    p=select(mode=FRAME_MODE,reference=0)
    assert p.frames[0].actual==Fraction(26,30)
    assert 'virtual WLS' in info(reference=0)
    with pytest.raises(PanelError,match='frame 0'): select(reference=0,targets='0')


def test_metadata_remains_informative_even_with_invalid_reference_or_fps():
    assert 'Video frames: 1–240 (240 total)' in info(reference=300)
    assert 'Reference frame 300 is outside' in info(reference=300)
    assert 'Recording FPS must be positive' in info(fps=0)
    text=info()
    assert 'Playback duration: 8 s' in text and 'Maximum target time: 3.4 s' in text
    assert 'Minimum target time: -4.56666666667 s' in text
    assert 'Maximum target time: 7.96666666667 s' in info(origin=ABSOLUTE)


def test_acquisition_is_not_playback_duration():
    text=info(minimum=0,reference=9,fps=10000,unit='ms')
    assert 'Playback duration: 8 s' in text
    assert 'Acquisition duration: 24 ms' in text
    assert 'Maximum target time: 23 ms' in text


def test_unknown_metadata():
    text=info(total=0,file_fps=None)
    assert 'upper bound unknown' in text and 'Maximum: unknown' in text


def test_missing_measurement_is_not_outside_video_and_no_substitution():
    p=select(reference=1)
    msg=missing_measurements(p,{151,211}.__contains__)
    assert '0 s → frame 1' in msg and 'Data Table' in msg
    assert '151' not in msg and '211' not in msg
    assert p.indices==[1,151,211]
    assert missing_measurements(p,{1,151,211}.__contains__)==''
    assert 'annotated spray' in missing_measurements(p,lambda i:False,kind='annotated spray')


def test_measured_limits_and_gaps():
    text=measured_information({138:None,151:None,211:None},reference=1,fps=30,unit='s',minimum=1,total=240)
    assert '138–211 (3 measured; gaps possible)' in text
    assert 'First measured target: 4.56666666667 s' in text
    assert 'Last measured target: 7 s' in text
    assert measured_information({},reference=1,fps=30,unit='s',minimum=1)=='No measured frames.'


class Widget:
    def __init__(self,*args,**kw): self.kw=kw; self.visible=False; self.location={}
    def grid(self,**kw): self.visible=True; self.location.update(kw)
    def grid_remove(self): self.visible=False
    def configure(self,**kw): self.kw.update(kw)


class Var:
    def __init__(self,master=None,value=''): self.value=value; self.callbacks=[]
    def get(self): return self.value
    def set(self,value):
        self.value=value
        for cb in self.callbacks: cb()
    def trace_add(self,mode,cb): self.callbacks.append(cb)


@pytest.mark.parametrize('minimum', [0,1])
def test_switch_controls_repeatedly(minimum):
    def field(parent,label,default,*args):
        v=Var(value=str(default)); v._panel_cell=Widget(); v._panel_cell.grid(); v._panel_label=Widget(text=label); return v
    c=add_selection_controls(win=None,section=lambda title:Widget(),field=field,tk=SimpleNamespace(StringVar=Var),ctk=SimpleNamespace(CTkOptionMenu=Widget),ui_label=Widget,ui_button=Widget,first=26,reference=138,fps=30,unit='s',file_fps=30,minimum=minimum)
    c['interval'].set('12'); c['initial'].set('42')
    for _ in range(3):
        c['mode'].set(TIME_MODE)
        assert not c['interval']._panel_cell.visible and not c['initial']._panel_cell.visible
        assert c['reference']._panel_cell.visible and c['reference']._panel_label.kw['text']=='Initial frame (t = 0)'
        assert c['targets']._panel_cell.visible
        c['origin'].set(ABSOLUTE)
        assert not c['reference']._panel_cell.visible
        c['origin'].set(RELATIVE)
        assert c['reference']._panel_cell.visible and c['reference'].get()=='138'
        c['mode'].set(FRAME_MODE)
        assert c['interval']._panel_cell.visible and c['interval']._panel_cell.location['column']==1
        assert c['initial']._panel_cell.visible and c['initial']._panel_cell.location['column']==0
        assert not c['targets']._panel_cell.visible
        assert c['interval'].get()=='12' and c['initial'].get()=='42'
