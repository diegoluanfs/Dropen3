from types import SimpleNamespace
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw
import pytest
from dropen3.workflows.panel_frame_selection import build_selection, TIME_MODE, FRAME_MODE, read_selection_controls, TargetTimesControl
from dropen3.workflows.video_frames_panel import video_defaults, render_video_panel, validate_export, PanelError, save_panel
from dropen3.workflows.wls_panel_cache import key

@pytest.fixture
def video(tmp_path):
    path = tmp_path/'test.avi'
    writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),30,(320,180))
    if not writer.isOpened(): pytest.skip('MJPG encoder unavailable')
    try:
        for i in range(12): writer.write(np.full((180,320,3),(i*15,30,200-i*10),np.uint8))
    finally: writer.release()
    return path

@pytest.mark.parametrize('mode,minimum,unit',[('HIS',1,'s'),('DROP',0,'ms'),('SPRAY_IMPACT',0,'ms')])
def test_defaults(mode,minimum,unit):
    app=SimpleNamespace(current_mode=mode)
    defaults,source,base=video_defaults(app,(180,320),240,30)
    assert base==minimum and defaults['unit']==unit and source=='file'
    plan=build_selection(**defaults,minimum=base,total=240)
    assert len(plan.frames)==6 and plan.indices[0]==minimum and plan.indices[-1]<240+minimum
    for selected in (TIME_MODE,FRAME_MODE):
        values,_,_=video_defaults(app,(180,320),240,30,selected)
        assert values['mode']==selected
        assert build_selection(**values,minimum=base,total=240).indices==plan.indices


def test_acquisition_fps_and_wls_reference():
    app=SimpleNamespace(current_mode='HIS',video_path='a',ultimo_metodo_selecionado='WCA_WLS_DINAMICO')
    app._wls_panel_cache=SimpleNamespace(session=key(app),failed=False,records={138:{'fps':60}})
    values,source,minimum=video_defaults(app,(180,320),240,30)
    assert (source,minimum,values['reference'],values['fps'])==('analysis',1,'138','60')
    assert build_selection(**values,minimum=1,total=240).indices[0]==1
    app.current_mode='DROP'; app.params={'dt':.0001}; app.frame_contato_inicial=9
    values,source,minimum=video_defaults(app,(180,320),240,30)
    assert source=='analysis' and float(values['fps'])==10000 and values['reference']=='9'

@pytest.mark.parametrize('minimum',[0,1])
def test_video_pixels_and_exact_manual_labels(video,minimum,monkeypatch,tmp_path):
    values=dict(mode=TIME_MODE,initial=minimum,interval=2,targets='0, 0.05, 0.2',rows=1,columns=3,reference=minimum,fps=30,unit='s')
    plan=build_selection(**values,minimum=minimum,total=12)
    assert plan.indices==[minimum,minimum+2,minimum+6]
    seen=[]; original=ImageDraw.ImageDraw.text
    def spy(self,xy,text,*args,**kwargs):
        seen.append(text); return original(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    roi=(0,180,0,320)
    panel=render_video_panel(video,plan,roi,(180,320),12,minimum)
    assert panel.size==(976,180)
    assert [x for x in seen if x.startswith('Target:')]==['Target: 0 s','Target: 0.05 s','Target: 0.2 s']
    assert [x for x in seen if x.startswith('Frame:')]==[f'Frame: {i}' for i in plan.indices]
    assert any(x.startswith('Actual:') for x in seen)
    dest=tmp_path/'result.png'; save_panel(panel,dest)
    cap=cv2.VideoCapture(str(video))
    try:
        with Image.open(dest) as saved:
            for pos,i in enumerate(plan.indices):
                cap.set(cv2.CAP_PROP_POS_FRAMES,i-minimum); ok,frame=cap.read(); assert ok
                assert saved.getpixel((pos*328+300,160))==tuple(int(x) for x in frame[160,300,::-1])
    finally: cap.release()


def test_invalid_roi_and_no_partial_panel(video):
    plan=build_selection(mode=FRAME_MODE,initial=0,interval=20,targets='',rows=1,columns=2,reference=0,fps=30,unit='s',minimum=0,total=100)
    with pytest.raises(PanelError): validate_export(plan,(0,180,0,320),(180,320),12,0)
    with pytest.raises(PanelError): validate_export(plan,(0,181,0,320),(180,320),100,0)
    with pytest.raises(PanelError,match='frame 20'):
        render_video_panel(video,plan,(0,180,0,320),(180,320),100,0)


def test_live_target_edit_without_event_delivery():
    import tkinter as tk
    try: root=tk.Tk()
    except tk.TclError as exc: pytest.skip(str(exc))
    try:
        root.withdraw(); widget=tk.Text(root)
        target=TargetTimesControl(widget,None,None,'0, 1.53333333333, 3.06666666667, 4.6, 6.13333333333, 7.66666666667')
        values=dict(mode=TIME_MODE,initial=0,interval=46,rows=2,columns=3,reference=0,fps=30,unit='s')
        controls={k:tk.StringVar(root,value=v) for k,v in values.items()}; controls['targets']=target
        widget.delete('1.0','end'); widget.insert('1.0','0, 1.5, 3, 4.6, 6, 7')
        plan=build_selection(**read_selection_controls(controls),minimum=0,total=240)
        assert plan.indices==[0,45,90,138,180,210]
        assert [f.target_text for f in plan.frames]==['0','1.5','3','4.6','6','7']
    finally: root.destroy()


def test_real_window_reset_and_export(video, tmp_path, monkeypatch):
    import tkinter as tk
    from tkinter import filedialog, messagebox
    ctk = pytest.importorskip('customtkinter')
    from dropen3.workflows.video_frames_panel import open_video_frames_panel
    try: root = ctk.CTk()
    except tk.TclError as exc: pytest.skip(str(exc))
    dest = tmp_path/'manual.png'
    warnings=[]
    labels=[]
    original=ImageDraw.ImageDraw.text
    def spy(self,xy,text,*args,**kwargs):
        labels.append(text); return original(self,xy,text,*args,**kwargs)
    monkeypatch.setattr(ImageDraw.ImageDraw,'text',spy)
    monkeypatch.setattr(messagebox,'showwarning',lambda *a,**kw:warnings.append(a))
    monkeypatch.setattr(messagebox,'showinfo',lambda *a,**kw:None)
    monkeypatch.setattr(messagebox,'askyesno',lambda *a,**kw:True)
    monkeypatch.setattr(filedialog,'asksaveasfilename',lambda **kw:str(dest))
    try:
        root.video_path=str(video); root.current_mode='HIS'
        win=open_video_frames_panel(root); root.update()
        def all_widgets(w):
            yield w
            for child in w.winfo_children(): yield from all_widgets(child)
        widgets=list(all_widgets(win))
        buttons={w.cget('text'):w for w in widgets if isinstance(w,ctk.CTkButton)}
        assert 'Reset defaults' in buttons and 'Refresh selection information' not in buttons
        mode=next(w for w in widgets if isinstance(w,ctk.CTkOptionMenu) and TIME_MODE in w.cget('values'))
        # Set through the control's variable just as the menu callback does.
        mode._variable.set(TIME_MODE)
        textbox=next(w for w in widgets if isinstance(w,ctk.CTkTextbox))
        textbox.delete('1.0','end'); textbox.insert('1.0','0, 0.1, 0.2')
        buttons['Generate Frames Panel'].invoke()
        assert dest.exists() and not warnings
        assert textbox.get('1.0','end-1c')=='0, 0.1, 0.2'
        checkbox=next(w for w in widgets if isinstance(w,ctk.CTkCheckBox) and w.cget('text')=='Show frame number')
        assert checkbox.get()
        checkbox.deselect()
        labels.clear()
        buttons['Generate Frames Panel'].invoke()
        assert not warnings and not checkbox.get()
        assert [x for x in labels if x.startswith('Target:')]==['Target: 0 s','Target: 0.1 s','Target: 0.2 s']
        assert not any(x.startswith('Frame:') for x in labels)
        calls=[]
        def reject_reset(*args, **kwargs):
            calls.append((args, kwargs))
            return False
        monkeypatch.setattr(messagebox,'askyesno',reject_reset)
        buttons['Reset defaults'].invoke()
        assert len(calls)==1 and calls[0][1]['default']=='no'
        assert calls[0][1]['parent'] is win
        assert not checkbox.get() and mode.get()==TIME_MODE
        assert textbox.get('1.0','end-1c')=='0, 0.1, 0.2'
        monkeypatch.setattr(messagebox,'askyesno',lambda *a,**kw:True)
        buttons['Reset defaults'].invoke()
        assert checkbox.get()
        assert mode.get()==TIME_MODE and textbox.get('1.0','end-1c')!='0, 0.1, 0.2'
        assert root.grab_current() is None
        assert open_video_frames_panel(root) is win
        root._analyze_session_epoch=1
        buttons['Generate Frames Panel'].invoke()
        assert 'session changed' in warnings[-1][1]
    finally: root.destroy()
