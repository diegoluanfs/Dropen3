"""Test the actual Tk text-buffer semantics, not a StringVar mirror."""
from types import SimpleNamespace
import tkinter as tk
from PIL import ImageDraw
import numpy as np
import pytest
from dropen3.workflows.panel_frame_selection import (
    TargetTimesControl, build_selection, read_selection_controls, selection_log, TIME_MODE)
from dropen3.workflows.wls_masked_panel import make_panel
from dropen3.workflows.impact_masked_panel import compose_panel

DEFAULT='0, 1.53333333333, 3.06666666667, 4.6, 6.13333333333, 7.66666666667'
EDIT='0, 1.5, 3, 4.6, 6, 7'

@pytest.fixture
def root():
    try:
        window=tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f'Tk display unavailable: {exc}')
    window.withdraw()
    try:
        yield window
    finally:
        window.destroy()

@pytest.mark.parametrize('minimum',[0,1])
def test_actual_tk_buffer_to_png(root,minimum,tmp_path,monkeypatch):
    text=tk.Text(root,undo=True)
    targets=TargetTimesControl(text,None,None,DEFAULT)
    controls={k:tk.StringVar(master=root,value=v) for k,v in dict(mode=TIME_MODE,initial=str(minimum),interval='46',rows='2',columns='3',reference=str(minimum),fps='30',unit='s').items()}
    controls['targets']=targets
    assert build_selection(**read_selection_controls(controls),minimum=minimum,total=240).indices==[minimum+i for i in (0,46,92,138,184,230)]
    seen=[]; targets.trace_add('write',lambda:seen.append(targets.get()))
    text.delete('1.0','end'); text.insert('1.0',EDIT)
    # No root.update(): the Generate callback must use text even before event delivery.
    plan=build_selection(**read_selection_controls(controls),minimum=minimum,total=240)
    ids=[minimum+i for i in (0,45,90,138,180,210)]
    assert plan.indices==ids
    assert targets.get()==EDIT
    assert 'Target: 1.5 s' in selection_log(plan)
    assert 'Target: 1.53333333333 s' not in selection_log(plan)
    root.update()
    assert seen[-1]==EDIT
    shape=(180,480); roi=(0,180,0,480)
    calls=[]; original=ImageDraw.ImageDraw.text
    def spy(self,xy,value,*a,**k):
        calls.append(value)
        return original(self,xy,value,*a,**k)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    def raw(i): return np.full((*shape,3),i,np.uint8)
    if minimum:
        cache=SimpleNamespace(shape=shape,records={i:dict(fps=30,left_angle=40,right_angle=50) for i in ids},read=lambda i,*a:raw(i))
        panel=make_panel(cache,ids,roi,(),rows=2,columns=3,selection=plan)
    else:
        panel=compose_panel(ids,((i,raw(i)) for i in ids),roi,shape,240,2,3,plan.reference,30,selection=plan)
    assert [x for x in calls if x.startswith('Target:')]==[f'Target: {x} s' for x in EDIT.split(', ')]
    assert [x for x in calls if x.startswith('Frame:')]==[f'Frame: {i}' for i in ids]
    path=tmp_path/'panel.png'; panel.save(path)
    from PIL import Image
    with Image.open(path) as saved:
        pixels=np.asarray(saved)
        for pos,i in enumerate(ids):
            assert np.all(pixels[pos//3*188+170,pos%3*488+470]==i)
    # Explicit reset returns the same mode and restores the actual text widget.
    targets.set(DEFAULT)
    assert targets.get()==DEFAULT and controls['mode'].get()==TIME_MODE


def test_selection_log_uses_user_times_and_distinguishes_actual():
    plan=build_selection(mode=TIME_MODE,initial=1,interval=46,targets='1.52',rows=1,columns=1,reference=1,fps=30,unit='s',minimum=1,total=240)
    assert selection_log(plan)=='[Dropen3 masked panel] By Target Times | Target: 1.52 s / Actual: 1.53333333333 s / Frame: 47'
