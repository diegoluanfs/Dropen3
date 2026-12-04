"""Reset and live target regression tests for the two export dialogs."""
from fractions import Fraction
from types import SimpleNamespace, ModuleType
from pathlib import Path
import sys
import numpy as np
import pytest
from dropen3.workflows import wls_masked_panel as wls, impact_masked_panel as impact, video_frames_panel as video_panel
from dropen3.workflows.panel_defaults import suggest_defaults, apply_defaults
from dropen3.workflows.panel_frame_selection import (FRAME_MODE, TIME_MODE,
    build_selection, read_selection_controls)


class Var:
    def __init__(self, master=None, value=''):
        self.value=value; self.callbacks=[]
    def get(self): return self.value
    def set(self,value):
        self.value=value
        for cb in self.callbacks: cb('var','','write')
    def trace_add(self,mode,cb): self.callbacks.append(cb)


def defaults(mode, **kwargs):
    args=dict(minimum=1,total=240,available=range(1,232),reference=1,
              analysis_fps=30,file_fps=30,unit='s',shape=(180,480),preferred_mode=mode)
    args.update(kwargs)
    return suggest_defaults(**args)[0]


@pytest.mark.parametrize('mode',[FRAME_MODE,TIME_MODE])
@pytest.mark.parametrize('available',[range(1,232),[1,5,10,14,24,53,65],[1]])
def test_mode_specific_defaults(mode,available):
    v=defaults(mode,available=available)
    assert v['mode']==mode
    plan=build_selection(**v,minimum=1,total=240)
    assert set(plan.indices)<=set(available)
    assert len(plan.indices)<=6
    if mode==FRAME_MODE:
        assert len(set(b-a for a,b in zip(plan.indices,plan.indices[1:])))<=1
    assert all(len(x.strip())<=18 for x in v['targets'].split(','))


def test_reset_never_writes_mode_even_if_suggestion_differs():
    v=defaults(FRAME_MODE)
    c={k:Var(value=val) for k,val in v.items()}
    c['mode'].set(TIME_MODE)
    c['mode'].trace_add('write',lambda *_:pytest.fail('Reset changed selection mode'))
    apply_defaults(c,v,Var(),(180,480),{},preserve_mode=True)
    assert c['mode'].get()==TIME_MODE


def test_exact_requested_vs_acquired_time():
    v=defaults(TIME_MODE)
    v.update(targets='1.5, 1.52, 1.500000000000123',rows='1',columns='3')
    plan=build_selection(**v,minimum=1,total=240)
    assert plan.indices==[46,47,46]
    assert plan.frames[0].labels()==['Target: 1.5 s','Frame: 46']
    assert plan.frames[1].labels()==['Target: 1.52 s','Actual: 1.53333333333 s','Frame: 47']
    assert plan.frames[2].requested==Fraction('1.500000000000123')
    assert plan.frames[2].labels()[0]=='Target: 1.500000000000123 s'
    assert '1.52 s → frame 47' in plan.summary()


def test_live_widget_read_is_not_a_default_snapshot():
    v=defaults(TIME_MODE); c={k:Var(value=val) for k,val in v.items()}
    c['targets']._panel_entry=SimpleNamespace(get=lambda:'1.5')
    c['rows'].set('1'); c['columns'].set('1')
    plan=build_selection(**read_selection_controls(c),minimum=1,total=240)
    assert plan.indices==[46]
    assert c['targets'].get()!= '1.5'


@pytest.mark.parametrize('method',['WCA_WLS_DINAMICO','WCA_WLS_PRIMEIRO_FRAME','envelope','interfacial','spray','video'])
def test_actual_dialog_callbacks_reset_and_manual_export(method,monkeypatch,tmp_path):
    # Drive the real callback wiring using lightweight GUI doubles, so the
    # regression runs without a display and without changing scientific code.
    import tkinter as tk
    from tkinter import filedialog,messagebox
    widgets=[]
    class Widget:
        def __init__(self,*args,**kw):
            self.kw=kw; self.visible=False; self.override=None; self.content=""; self.modified=False; self.bindings={}; widgets.append(self)
        def pack(self,**kw): self.visible=True
        def grid(self,**kw): self.visible=True
        def grid_remove(self): self.visible=False
        def pack_forget(self): self.visible=False
        def winfo_manager(self): return 'pack' if self.visible else ''
        def configure(self,**kw): self.kw.update(kw)
        def grid_columnconfigure(self,*a,**kw): pass
        def title(self,*a): pass
        def geometry(self,*a): pass
        def get(self,*args):
            if args: return self.content
            return self.override if self.override is not None else self.kw['textvariable'].get()
        def delete(self,*args): self.content=''; self.modified=True
        def insert(self,index,value): self.content+=value; self.modified=True
        def edit_modified(self,value=None):
            if value is None: return self.modified
            self.modified=value
        def bind(self,event,callback,add=None): self.bindings[event]=callback
    ctk=ModuleType('customtkinter')
    for name in ('CTkToplevel','CTkScrollableFrame','CTkFrame','CTkOptionMenu','CTkTextbox'): setattr(ctk,name,Widget)
    appearance=ModuleType('dropen3.ui.appearance')
    for name in ('ui_label','ui_entry','ui_button','ui_checkbox'): setattr(appearance,name,Widget)
    appearance.font=lambda role: ('Arial',12)
    branding=ModuleType('dropen3.ui.branding'); branding.configure_child_window=lambda *a,**k:None
    for module in (ctk,appearance,branding): monkeypatch.setitem(sys.modules,module.__name__,module)
    monkeypatch.setattr(tk,'StringVar',Var); monkeypatch.setattr(tk,'BooleanVar',Var)
    monkeypatch.setattr(filedialog,'asksaveasfilename',lambda **k:str(tmp_path/'panel.png'))
    monkeypatch.setattr(messagebox,'showinfo',lambda *a,**k:None)
    confirmation = {'answer': True, 'calls': []}
    def ask(*args, **kwargs):
        if args[0] == 'Reset defaults':
            confirmation['calls'].append((args, kwargs))
            return confirmation['answer']
        return True
    monkeypatch.setattr(messagebox,'askyesno',ask)
    monkeypatch.setattr(messagebox,'showwarning',lambda *a,**k:pytest.fail(str(a)))
    is_wls=method.startswith('WCA'); module=wls if is_wls else (video_panel if method=='video' else impact)
    minimum=int(is_wls); shape=(180,480); total=231
    video=tmp_path/'video.mp4'; video.touch()
    app=SimpleNamespace(video_path=str(video),ultimo_metodo_selecionado=method,
        current_mode='HIS' if is_wls else ('SPRAY_IMPACT' if method=='spray' else 'DROP'),
        params={'dt':1/30},frame_contato_inicial=0)
    def raw(index): return np.full((*shape,3),index%256,np.uint8)
    records={i:dict(fps=30,left_angle=50,right_angle=60) for i in range(minimum,total+minimum)}
    cache=SimpleNamespace(session=('HIS',method,str(video),0),shape=shape,records=records,
        require=lambda *a:None,read=lambda i,*a:raw(i),file=lambda i:video)
    metadata_calls=[]
    def metadata(p):
        metadata_calls.append(p)
        return shape,total,30
    monkeypatch.setattr(module,'video_metadata',metadata)
    if is_wls: monkeypatch.setattr(module,'current_cache',lambda a:cache)
    elif method=='spray':
        monkeypatch.setattr(module,'current_spray_panel_cache',lambda a:cache)
        monkeypatch.setattr(module,'spray_indices',lambda c:list(records))
        monkeypatch.setattr(module,'read_spray_layers',lambda c,i,*a:raw(i))
    original=module.add_selection_controls; captured={}
    def capture(**kwargs):
        captured.update(original(**kwargs)); return captured
    monkeypatch.setattr(module,'add_selection_controls',capture)
    badges=[]; draw=module.draw_info_badge
    def collect(image,labels):
        badges.append(labels.copy()); return draw(image,labels)
    monkeypatch.setattr(module,'draw_info_badge',collect)
    saved=[]; monkeypatch.setattr(module,'save_panel',lambda panel,path:saved.append((panel.size,path)))
    if is_wls: module.open_wls_masked_panel(app)
    elif method=='video': module.open_video_frames_panel(app)
    else: module.open_impact_masked_panel(app,lambda ids,*a:((i,raw(i)) for i in ids))
    def click(name):
        next(w for w in widgets if w.kw.get('text')==name).kw['command']()
    # Opening must not request confirmation. Cancelling must not change any
    # field, including uncommitted textbox contents, ROI, flags or visibility.
    assert confirmation['calls']==[]
    show_frame=next(w.kw['variable'] for w in widgets if w.kw.get('text')=='Show frame number')
    for mode in (FRAME_MODE,TIME_MODE):
        captured['mode'].set(mode)
        captured['rows'].set('1'); captured['columns'].set('2')
        captured['initial'].set(str(minimum+3)); captured['interval'].set('7')
        captured['fps'].set('42'); captured['reference'].set(str(minimum+2))
        captured['targets'].set('0, 1.5')
        editor=captured['targets']._textbox
        editor.delete('1.0','end'); editor.insert('1.0','0, 1.25')
        show_frame.set(False)
        if any(w.kw.get('text')=='Advanced settings ▸' for w in widgets):
            click('Advanced settings ▸')
        roi_heading=next(w for w in widgets if w.kw.get('text')=='Crop ROI (ymin, ymax, xmin, xmax)')
        roi_var=next(w.kw['textvariable'] for w in widgets[widgets.index(roi_heading)+1:] if 'textvariable' in w.kw)
        roi_var.set('0, 100, 0, 100')
        flags=[w.kw['variable'] for w in widgets if 'variable' in w.kw and w.kw.get('text') not in (None,'Show frame number')]
        for flag in flags: flag.set(False)
        before=read_selection_controls(captured).copy()
        visibility=[w.visible for w in widgets]
        calls_before=len(metadata_calls)
        confirmation['answer']=False
        click('Reset defaults')
        args, kwargs=confirmation['calls'][-1]
        assert 'custom values will be lost' in args[1]
        assert kwargs['default']=='no' and kwargs['icon']=='warning'
        assert kwargs['parent'] is widgets[0]
        assert read_selection_controls(captured)==before
        assert editor.get('1.0','end-1c')=='0, 1.25'
        assert roi_var.get()=='0, 100, 0, 100' and not show_frame.get()
        assert all(not flag.get() for flag in flags)
        assert [w.visible for w in widgets]==visibility
        assert len(metadata_calls)==calls_before
        confirmation['answer']=True
        click('Reset defaults')
        assert captured['mode'].get()==mode and show_frame.get()
        assert roi_var.get()==f'0, {shape[0]}, 0, {shape[1]}'
        assert all(flag.get() for flag in flags)
        assert len(metadata_calls)==calls_before+1
        assert any(w.kw.get('text')=='Advanced settings ▸' for w in widgets)
    assert len(confirmation['calls'])==4
    if method=='video':
        return
    captured['mode'].set(TIME_MODE); click('Reset defaults')
    assert captured['mode'].get()==TIME_MODE
    # Defaults contain the 46-frame target, then edit to 45 frames at 30 FPS.
    captured['rows'].set('1'); captured['columns'].set('1')
    captured['unit'].set('s'); captured['reference'].set(str(minimum))
    captured['fps'].set('30'); captured['targets'].set('1.5')
    click('Generate Masked Frames Panel')
    assert saved[-1][0]==(480,180)
    assert badges[-1][:2]==['Target: 1.5 s',f'Frame: {minimum+45}']
    # Edit the actual target text control instead of setting a model variable.
    # The new text must drive both the summary and the badge.
    captured['targets'].set('1.53333333333')
    editor=captured['targets']._textbox
    editor.delete('1.0','end'); editor.insert('1.0','1.52')
    editor.bindings['<<Modified>>'](None)
    assert any('1.52 s → frame '+str(minimum+46) in w.kw.get('text','') for w in widgets)
    click('Generate Masked Frames Panel')
    assert badges[-1][:3]==['Target: 1.52 s','Actual: 1.53333333333 s',f'Frame: {minimum+46}']
    assert not any(w.kw.get('text')=='Refresh selection information' for w in widgets)
    assert sum(w.kw.get('text')=='Reset defaults' for w in widgets)==1
    # Exact six-target report: modify the visible text, then click Generate
    # immediately, without dispatching a Modified/FocusOut event.
    captured['rows'].set('2'); captured['columns'].set('3')
    captured['targets'].set('0, 1.53333333333, 3.06666666667, 4.6, 6.13333333333, 7.66666666667')
    editor.delete('1.0','end'); editor.insert('1.0','0, 1.5, 3, 4.6, 6, 7')
    click('Generate Masked Frames Panel')
    assert [b[0] for b in badges[-6:]]==['Target: '+t+' s' for t in ['0','1.5','3','4.6','6','7']]
    assert [next(x for x in b if x.startswith('Frame:')) for b in badges[-6:]]==[f'Frame: {minimum+i}' for i in [0,45,90,138,180,210]]
    assert editor.get('1.0','end-1c')=='0, 1.5, 3, 4.6, 6, 7'
    # Hide only the frame number, preserving manual targets and actual time.
    show_frame = next(w.kw['variable'] for w in widgets if w.kw.get('text')=='Show frame number')
    assert show_frame.get()
    show_frame.set(False)
    click('Generate Masked Frames Panel')
    assert [b[0] for b in badges[-6:]]==['Target: '+t+' s' for t in ['0','1.5','3','4.6','6','7']]
    assert all(not any(x.startswith('Frame:') for x in b) for b in badges[-6:])
    captured['rows'].set('1'); captured['columns'].set('1')
    captured['targets'].set('1.52')
    click('Generate Masked Frames Panel')
    assert badges[-1][:2]==['Target: 1.52 s','Actual: 1.53333333333 s']
    assert not show_frame.get()
    click('Reset defaults')
    assert show_frame.get() and captured['mode'].get()==TIME_MODE
    captured['mode'].set(FRAME_MODE); click('Reset defaults')
    assert captured['mode'].get()==FRAME_MODE
    assert captured['interval']._panel_cell.visible
