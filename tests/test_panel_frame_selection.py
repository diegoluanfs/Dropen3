"""Time selection regression checks, using real panel composers."""
from fractions import Fraction
from types import SimpleNamespace
import numpy as np
import pytest
from PIL import ImageDraw
from dropen3.workflows.panel_frame_selection import (
    build_selection, FRAME_MODE, TIME_MODE, add_selection_controls, confirm_duplicate_frames)
from dropen3.workflows.wls_panel_cache import PanelError
from dropen3.workflows.wls_masked_panel import make_panel
from dropen3.workflows.impact_masked_panel import compose_panel


def plan(**kw):
    args = dict(mode=TIME_MODE, initial='26', interval='10', targets='0,0.2,0.5,1,2,4,7,10,15',
                rows='3', columns='3', reference='9', fps='10000', unit='ms', minimum=0, total=200)
    args.update(kw)
    return build_selection(**args)


def test_legacy_example():
    p = plan()
    assert p.indices == [9,11,14,19,29,49,79,109,159]
    assert all(f.requested == f.actual for f in p.frames)
    assert p.frames[1].labels() == ['Target: 0.2 ms', 'Frame: 11']


def test_seconds_equivalent_to_milliseconds():
    a = plan(targets='0,.2,.5',rows=3,columns=1)
    b = plan(targets='0,.0002,.0005',rows=3,columns=1,unit='s')
    assert a.indices == b.indices
    assert b.frames[1].labels() == ['Target: 0.0002 s', 'Frame: 11']


def test_rounding_and_duplicates():
    p = plan(targets='2.4,2.1,2.5,3.5',fps=1000,rows=2,columns=2)
    assert p.indices == [11,11,11,13]
    assert p.duplicates
    assert p.frames[0].actual == Fraction(2)
    assert p.frames[0].labels() == ['Target: 2.4 ms','Actual: 2 ms','Frame: 11']
    assert 'same frame' in p.summary()
    assert '4 target(s)' in p.summary()


def test_negative_and_nonmonotonic_targets_preserved():
    p = plan(targets='1,-0.2,0',rows=2,columns=2)
    assert p.indices == [19,7,9]
    assert '1 unused' in p.summary()


def test_existing_interval_and_wls_numbering():
    p = plan(mode=FRAME_MODE,rows=3,columns=1,minimum=1,reference=0,fps=30,unit='s')
    assert p.indices == [26,36,46]
    assert p.frames[0].actual == Fraction(26,30)
    assert p.frames[1].labels() == ['Target: 1.2 s','Frame: 36']
    assert plan(targets='0,1',reference=1,minimum=1,fps=30,unit='s').indices == [1,31]


@pytest.mark.parametrize('kwargs',[
    dict(targets=''),dict(targets='0,,1'),dict(targets='0,nan'),dict(targets='inf'),dict(targets='0,1',rows=1,columns=1),
    dict(fps=0),dict(fps='NaN'),dict(fps='inf'),dict(fps=-10),dict(fps='1e1000000'),dict(targets='1e1000000'),
    dict(targets='-1',reference=0),dict(reference=200),dict(targets='20'),dict(rows=0),dict(columns=7),dict(rows=11,columns=6),
    dict(reference=0,minimum=1,targets='0'),dict(mode=FRAME_MODE,interval=0),dict(unit='us'),dict(mode='wrong'),
])
def test_invalid_inputs(kwargs):
    with pytest.raises(PanelError): plan(**kwargs)


def test_confirm_duplicate_frames():
    calls=[]
    mb=SimpleNamespace(askyesno=lambda *a,**kw: calls.append(kw) or False)
    assert confirm_duplicate_frames(plan(),mb,None)
    assert not calls
    assert not confirm_duplicate_frames(plan(targets='0,.01'),mb,None)
    assert len(calls)==1


@pytest.mark.parametrize('workflow', ['WCA_WLS_DINAMICO','WCA_WLS_PRIMEIRO_FRAME','envelope','interfacial','spray'])
def test_composition_actual_label_and_blank_cell(workflow,monkeypatch):
    minimum=int(workflow.startswith('WCA'))
    p=plan(targets='2.4,2.1,4',fps=1000,rows=2,columns=2,minimum=minimum)
    ids=p.indices; roi=(0,180,0,360); shape=(180,360)
    calls=[]; original=ImageDraw.ImageDraw.text
    def spy(self,xy,text,*args,**kwargs):
        calls.append(text); return original(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    def raw(index): return np.full((180,360,3),index,np.uint8)
    if minimum:
        cache=SimpleNamespace(shape=shape,records={i:dict(fps=1000,left_angle=60,right_angle=70) for i in ids},read=lambda i,*args:raw(i))
        panel=make_panel(cache,ids,roi,(),rows=p.rows,columns=p.columns,selection=p)
    else:
        panel=compose_panel(ids,((i,raw(i)) for i in ids),roi,shape,200,p.rows,p.columns,p.reference,float(p.fps),selection=p)
    assert panel.size==(728,368)
    assert calls==[label for f in p.frames for label in f.labels()]
    pixels=np.array(panel)
    assert np.all(pixels[188:,368:]==255)
    assert np.all(pixels[140:180,:360]==ids[0])
    assert np.all(pixels[140:180,368:]==ids[1])
    assert np.all(pixels[328:368,:360]==ids[2])


class FakeWidget:
    def __init__(self, *args, **kw): self.visible=False; self.kw=kw
    def grid(self, **kw): self.visible=True
    def grid_remove(self): self.visible=False
    def configure(self, **kw): self.kw.update(kw)


class FakeVar:
    def __init__(self, master=None, value=''): self.value=value; self.traces=[]
    def get(self): return self.value
    def set(self,value):
        self.value=value
        for cb in self.traces: cb()
    def trace_add(self, mode, cb): self.traces.append(cb)


def test_shared_form_mode_switch_units_and_fit():
    buttons=[]
    def field(parent,label,default,*args):
        v=FakeVar(value=str(default)); v._panel_cell=FakeWidget(); v._panel_cell.grid(); v._panel_label=FakeWidget(text=label); return v
    def button(*args,**kw):
        b=FakeWidget(**kw); buttons.append(b); return b
    controls=add_selection_controls(win=None,section=lambda title:FakeWidget(),field=field,
        tk=SimpleNamespace(StringVar=FakeVar),ctk=SimpleNamespace(CTkOptionMenu=FakeWidget),ui_label=FakeWidget,ui_button=button,
        first=9,reference=9,fps=10000,unit='ms',file_fps=30,minimum=0)
    assert controls['initial']._panel_cell.visible and not controls['targets']._panel_cell.visible
    controls['mode'].set(TIME_MODE)
    assert not controls['initial']._panel_cell.visible and controls['targets']._panel_cell.visible
    controls['unit'].set('s')
    assert '(s,' in controls['targets']._panel_label.kw['text']
    controls['columns'].set('3'); buttons[0].kw['command']()
    assert controls['rows'].get()=='3'
    controls['unit'].set('ms')
    assert build_selection(**{k:v.get() for k,v in controls.items()}).indices==[9,11,14,19,29,49,79,109,159]
    controls['mode'].set(FRAME_MODE)
    assert controls['interval']._panel_cell.visible and not buttons[0].visible
