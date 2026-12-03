"""Shared WLS-style panel layout for the existing Drop Impact exports.

No scientific segmentation is performed here. The legacy impact renderer and
lossless spray cache supply the annotated RGB images in source-frame order.
"""
import math
import re
from pathlib import Path

from .wls_masked_panel import draw_info_badge, save_panel, MAX_COLUMNS, MAX_FRAMES
from .wls_panel_cache import PanelError, validate_roi
from .spray_panel_cache import current_spray_panel_cache, SprayPanelError
from ..ui.analyze_modeless import capture_session
from .impact_overlay_layers import ALL, overlay_labels, read_spray_layers


def nonnegative(value, name):
    if not re.fullmatch(r'[0-9]+', str(value).strip()):
        raise PanelError(f'{name} must be a non-negative integer.')
    try:
        return int(value)
    except (ValueError, OverflowError) as exc:
        raise PanelError(f'{name} is invalid.') from exc


def frame_sequence(initial, rows, columns, interval):
    start, nr, nc, step = [nonnegative(v,n) for v,n in zip(
        (initial,rows,columns,interval),('Initial frame','Rows','Columns','Frame interval'))]
    if min(nr,nc,step)<1 or nc>MAX_COLUMNS or nr*nc>MAX_FRAMES:
        raise PanelError(f'Use positive rows, columns and interval; at most {MAX_COLUMNS} columns and {MAX_FRAMES} images.')
    last=start+(nr*nc-1)*step
    if last>2_147_483_647:
        raise PanelError('Frame index is outside the supported range.')
    return [start+i*step for i in range(nr*nc)]


def target_ms(index, reference, fps):
    if not math.isfinite(fps) or fps<=0:
        raise PanelError('Enter the positive acquisition (recording) FPS.')
    try:
        result=(index-reference)/fps*1000.0
    except OverflowError as exc:
        raise PanelError('Target time is outside the supported range.') from exc
    if not math.isfinite(result):
        raise PanelError('Target time is outside the supported range.')
    return result


def validate_selection(indices, roi, shape, total, rows, cols, reference, fps):
    if not 1<=cols<=MAX_COLUMNS or rows<1 or rows*cols!=len(indices) or len(indices)>MAX_FRAMES:
        raise PanelError('The number of frames must match rows × columns.')
    if not indices or any(i<0 for i in indices):
        raise PanelError('Frame numbers must be non-negative.')
    if total>0 and (max(indices)>=total or reference>=total):
        raise PanelError(f'Frame outside the video. Valid range: 0–{total-1}.')
    if reference<0:
        raise PanelError('Reference frame must be non-negative.')
    target_ms(indices[-1],reference,fps)
    y0,y1,x0,x1=validate_roi(roi,shape)
    w,h=x1-x0,y1-y0
    width=cols*w+(cols-1)*8; height=rows*h+(rows-1)*8
    if width*height>100_000_000:
        raise PanelError('Panel too large. Use fewer frames or a smaller crop.')
    return w,h,width,height


def compose_panel(indices, tiles, roi, shape, total, rows, cols, reference, fps):
    """tiles yields (source index, cropped RGB array); fail on missing/misaligned frames."""
    from PIL import Image
    w,h,width,height=validate_selection(indices,roi,shape,total,rows,cols,reference,fps)
    panel=Image.new('RGB',(width,height),'white')
    iterator=iter(tiles)
    try:
        for pos,index in enumerate(indices):
            item=next(iterator,None)
            if item is None or item[0]!=index:
                raise PanelError(f'Annotated frame {index} could not be retrieved. No partial panel was saved.')
            tile=Image.fromarray(item[1]).convert('RGB')
            if tile.size!=(w,h):
                raise PanelError(f'Unexpected crop dimensions for frame {index}.')
            labels=[f'Target: {target_ms(index,reference,fps):.9g} ms',f'Frame: {index}']
            panel.paste(draw_info_badge(tile,labels),((pos%cols)*(w+8),(pos//cols)*(h+8)))
        if next(iterator,None) is not None:
            raise PanelError('Renderer returned unexpected additional frames.')
    finally:
        close=getattr(iterator,'close',None)
        if callable(close): close()
    return panel


def spray_tiles(app, cache, indices, roi, selected=None):
    cache.require(app,indices)
    for index in indices:
        yield index,read_spray_layers(cache,index,roi,selected)


def video_metadata(path):
    import cv2
    cap=cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened(): return None,0,None
        def prop(key):
            v=cap.get(key)
            return v if math.isfinite(v) and v>0 else 0
        width=int(prop(cv2.CAP_PROP_FRAME_WIDTH)); height=int(prop(cv2.CAP_PROP_FRAME_HEIGHT))
        total=int(prop(cv2.CAP_PROP_FRAME_COUNT)); fps=prop(cv2.CAP_PROP_FPS) or None
        return ((height,width) if height and width else None),total,fps
    finally:
        cap.release()


def open_impact_masked_panel(app, render_legacy):
    import tkinter as tk
    from tkinter import filedialog,messagebox
    import customtkinter as ctk
    import cv2
    from ..ui.appearance import ui_label,ui_entry,ui_button,ui_checkbox
    from ..ui.branding import configure_child_window
    path=getattr(app,'video_path',None)
    if not path or not Path(path).is_file():
        messagebox.showwarning('Masked Frames Panel','No valid video was loaded.',parent=app)
        return
    mode=getattr(app,'current_mode',None)
    spray=mode=='SPRAY_IMPACT'
    cache=None
    if spray:
        try: cache=current_spray_panel_cache(app)
        except SprayPanelError as exc:
            messagebox.showwarning('Spray Panel',str(exc),parent=app); return
    session=(capture_session(app),mode)
    existing=getattr(app,'_impact_masked_panel_window',None)
    if existing is not None and existing.winfo_exists():
        if getattr(existing,'_impact_session',None)==session and getattr(existing,'_impact_cache',None) is cache:
            existing.lift(); existing.focus_set(); return existing
        existing.destroy()
    shape,total,file_fps=video_metadata(path)
    if spray: shape=cache.shape
    win=ctk.CTkToplevel(app); app._impact_masked_panel_window=win
    win._impact_session=session; win._impact_cache=cache
    win.title('Generate Masked Frames Panel — '+('Spray & Secondary Droplets' if spray else 'Drop Impact'))
    configure_child_window(win,min_width=460,min_height=360)
    win.geometry('580x720')
    body=ctk.CTkScrollableFrame(win); body.pack(fill='both',expand=True,padx=12,pady=10)
    ui_label(body,text='Spray & Secondary Droplets' if spray else 'Drop Impact').pack(anchor='w',pady=(2,4))
    ui_label(body,text='Zero-based video frame numbers. Target time is relative to the reference frame.',wraplength=420,justify='left').pack(anchor='w')
    def section(title):
        ui_label(body,text=title).pack(anchor='w',pady=(12,3))
        group=ctk.CTkFrame(body); group.pack(fill='x',pady=(0,4))
        group.grid_columnconfigure((0,1),weight=1); return group
    def field(parent,label,default,row,column,span=1):
        cell=ctk.CTkFrame(parent,fg_color='transparent'); cell.grid(row=row,column=column,columnspan=span,sticky='nsew',padx=8,pady=6)
        ui_label(cell,text=label).pack(anchor='w')
        var=tk.StringVar(master=win,value=str(default)); ui_entry(cell,textvariable=var).pack(fill='x'); return var
    ref_default=getattr(app,'frame_contato_inicial',0)
    if not isinstance(ref_default,int) or ref_default<0 or (total and ref_default>=total): ref_default=0
    first=ref_default
    if spray and not cache.file(first).is_file():
        candidates=[int(p.stem) for p in Path(cache.directory.name).glob('*.png') if p.stem.isdigit()]
        if candidates: first=min(candidates)
    selection=section('Frame selection')
    initial=field(selection,'Initial frame',first,0,0); interval=field(selection,'Frame interval',10,0,1)
    layout=section('Panel layout')
    rows=field(layout,'Rows',1,0,0); cols=field(layout,'Columns (1–6)',1,0,1)
    timing=section('Time calibration')
    reference=field(timing,'Reference frame (t = 0 ms)',ref_default,0,0)
    recording=field(timing,'Recording FPS',getattr(app,'_impact_panel_recording_fps',''),0,1)
    ui_label(timing,text=('File FPS: '+f'{file_fps:.9g}' if file_fps else 'File FPS unavailable')+' — enter the actual acquisition FPS, not playback speed.',wraplength=420,justify='left').grid(row=1,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    summary=ui_label(body,text='',wraplength=420,justify='left'); summary.pack(anchor='w',fill='x',padx=4,pady=(5,2))
    availability=ui_label(body,text='',wraplength=420,justify='left'); availability.pack(anchor='w',fill='x',padx=4,pady=(0,5))
    def selected(): return frame_sequence(initial.get(),rows.get(),cols.get(),interval.get())
    def refresh(*_):
        try:
            ids=selected(); shown=', '.join(map(str,ids[:12]))+(' …' if len(ids)>12 else '')
            summary.configure(text=f'{len(ids)} images | Last frame: {ids[-1]}\nFrames: {shown}')
            messages=[]
            if total: messages.append(f'Video frames: 0–{total-1}')
            if total and ids[-1]>=total: messages.append('Selection exceeds the video length.')
            if spray:
                missing=[i for i in ids if not cache.file(i).is_file()]
                messages.append('Missing analyzed frames: '+', '.join(map(str,missing[:12])) if missing else 'All selected spray frames are cached.')
            try:
                t0=target_ms(ids[0],nonnegative(reference.get(),'Reference frame'),float(recording.get()))
                t1=target_ms(ids[-1],nonnegative(reference.get(),'Reference frame'),float(recording.get()))
                messages.append(f'Target time: {t0:.9g}–{t1:.9g} ms')
            except (ValueError,OverflowError): messages.append('Enter recording FPS to calculate target times.')
            availability.configure(text='\n'.join(messages))
        except PanelError as exc:
            summary.configure(text=str(exc)); availability.configure(text='')
    for var in (initial,interval,rows,cols,reference,recording): var.trace_add('write',refresh)
    refresh()
    crop=section('Image crop')
    roi=field(crop,'Crop ROI (ymin, ymax, xmin, xmax)',f'0, {shape[0]}, 0, {shape[1]}' if shape else '',0,0,2)
    overlay_group=section('Visible overlays')
    flags={}
    for i,(code,label) in enumerate(overlay_labels(spray).items()):
        flags[code]=tk.BooleanVar(master=win,value=True)
        ui_checkbox(overlay_group,text=label,variable=flags[code]).grid(row=i,column=0,columnspan=2,sticky='w',padx=8,pady=3)
    def toggle_all(value):
        for flag in flags.values(): flag.set(value)
    tools=ctk.CTkFrame(overlay_group,fg_color='transparent')
    tools.grid(row=len(flags),column=0,columnspan=2,sticky='ew',padx=8,pady=6)
    tools.grid_columnconfigure((0,1),weight=1)
    ui_button(tools,text='Select all',command=lambda:toggle_all(True)).grid(row=0,column=0,sticky='ew',padx=(0,4))
    ui_button(tools,text='Clear all',command=lambda:toggle_all(False)).grid(row=0,column=1,sticky='ew',padx=(4,0))
    ui_label(body,text='Visibility affects export only. Target and frame labels always appear inside each image.',wraplength=420,justify='left').pack(anchor='w',pady=(6,8))
    def ensure_current(ids):
        if (capture_session(app),getattr(app,'current_mode',None))!=session:
            raise PanelError('The analysis session changed. Reopen the panel.')
        if spray: cache.require(app,ids)
    def generate():
        try:
            ids=selected(); ensure_current(ids)
            nr,nc=int(rows.get()),int(cols.get()); ref=nonnegative(reference.get(),'Reference frame'); fps=float(recording.get())
            region=tuple(map(int,roi.get().split(',')))
            if len(region)!=4 or shape is None: raise PanelError('Enter valid crop coordinates for a readable video.')
            validate_selection(ids,region,shape,total,nr,nc,ref,fps)
            destination=filedialog.asksaveasfilename(parent=win,title='Save masked frames panel',defaultextension='.png',filetypes=[('PNG','*.png'),('TIFF','*.tif'),('JPEG','*.jpg'),('PDF','*.pdf')])
            if not destination: return
            ensure_current(ids)
            enabled=ALL-frozenset(code for code,flag in flags.items() if not flag.get())
            tiles=spray_tiles(app,cache,ids,region,enabled) if spray else render_legacy(ids,region,enabled)
            panel=compose_panel(ids,tiles,region,shape,total,nr,nc,ref,fps)
            ensure_current(ids); save_panel(panel,destination)
            app.frame_contato_inicial=ref; app._impact_panel_recording_fps=fps
            messagebox.showinfo('Success',f'Panel saved to:\n{destination}',parent=win)
        except (ValueError,OSError,RuntimeError,cv2.error) as exc:
            messagebox.showwarning('Masked Frames Panel',str(exc),parent=win)
    ui_button(win,text='Generate Masked Frames Panel',command=generate).pack(fill='x',padx=12,pady=(0,12))
    return win
