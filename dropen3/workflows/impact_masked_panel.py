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
from .panel_frame_selection import (build_selection, validate_plan, add_selection_controls,
                                    confirm_reset_defaults, confirm_duplicate_frames, video_metadata, ABSOLUTE, read_selection_controls,
                                    video_information, missing_measurements, target_times_field, selection_log)


from .panel_defaults import (suggest_defaults, apply_defaults, rate_note, confirm_rate, advanced_settings, spray_indices, compact_video_information)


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


def validate_selection(indices, roi, shape, total, rows, cols, reference, fps, *, selection=None):
    validate_plan(selection, indices, rows, cols)
    if not 1<=cols<=MAX_COLUMNS or rows<1 or rows*cols>MAX_FRAMES or (rows*cols!=len(indices) if selection is None else rows*cols<len(indices)) or len(indices)>MAX_FRAMES:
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


def compose_panel(indices, tiles, roi, shape, total, rows, cols, reference, fps, *, selection=None, show_frame_number=True):
    """tiles yields (source index, cropped RGB array); fail on missing/misaligned frames."""
    from PIL import Image
    w,h,width,height=validate_selection(indices,roi,shape,total,rows,cols,reference,fps,selection=selection)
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
            if selection is not None:
                labels=selection.frames[pos].labels(show_frame_number=show_frame_number)
            else:
                labels=[f'Target: {target_ms(index,reference,fps):.9g} ms']
                if show_frame_number:
                    labels.append(f'Frame: {index}')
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


def open_impact_masked_panel(app, render_legacy):
    import tkinter as tk
    from tkinter import filedialog,messagebox
    import customtkinter as ctk
    import cv2
    from ..ui.appearance import ui_label,ui_entry,ui_button,ui_checkbox,font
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
    ui_label(body,text='Zero-based video frame numbers. Select absolute or reference-relative acquisition time.',wraplength=420,justify='left').pack(anchor='w')
    ui_button(body,text='Reset defaults',command=lambda:reset_defaults()).pack(fill='x',pady=(8,4))
    advanced, advanced_button = advanced_settings(body,ctk,ui_button)
    def section(title,parent=body):
        ui_label(parent,text=title).pack(anchor='w',pady=(12,3))
        group=ctk.CTkFrame(parent); group.pack(fill='x',pady=(0,4))
        group.grid_columnconfigure((0,1),weight=1); return group
    def field(parent,label,default,row,column,span=1):
        cell=ctk.CTkFrame(parent,fg_color='transparent'); cell.grid(row=row,column=column,columnspan=span,sticky='nsew',padx=8,pady=6)
        label_widget=ui_label(cell,text=label); label_widget.pack(anchor='w')
        var=tk.StringVar(master=win,value=str(default)); entry=ui_entry(cell,textvariable=var); entry.pack(fill='x'); var._panel_entry=entry; var._panel_cell=cell; var._panel_label=label_widget; return var
    def suggest(preferred_mode=None):
        # The scientific acquisition rate is taken from the active analysis.
        # File FPS is an explicitly labelled fallback, never a forced setting.
        try:
            dt=float(getattr(app,'params',{}).get('dt',0))
            analysis_fps=1/dt if math.isfinite(dt) and dt>0 else ''
        except (ValueError,TypeError,OverflowError):
            analysis_fps=''
        return suggest_defaults(minimum=0,total=total,available=spray_indices(cache) if spray else None,
            reference=getattr(app,'frame_contato_inicial',0),analysis_fps=analysis_fps,
            file_fps=file_fps,unit='ms',shape=shape,preferred_mode=preferred_mode)
    default_values,fps_source=suggest()
    controls=add_selection_controls(win=win,section=section,field=field,tk=tk,
        ctk=ctk,ui_label=ui_label,ui_button=ui_button,first=default_values['initial'],reference=default_values['reference'],
        fps=default_values['fps'],unit='ms',file_fps=file_fps,minimum=0,
        advanced_section=lambda title:section(title,advanced),
        target_field=lambda *args: target_times_field(*args,ctk=ctk,ui_label=ui_label,font=font("entry")))
    info=section('Video information')
    fps_note=ui_label(body,text='',wraplength=420,justify='left'); fps_note.pack(anchor='w',fill='x',padx=4,pady=3)
    compact_info=ui_label(info,text='',wraplength=420,justify='left')
    compact_info.grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    detail=section('Video timing details',advanced)
    video_info=ui_label(detail,text='',wraplength=420,justify='left')
    video_info.grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    summary=ui_label(body,text='',wraplength=420,justify='left'); summary.pack(anchor='w',fill='x',padx=4,pady=(5,2))
    availability=ui_label(body,text='',wraplength=420,justify='left'); availability.pack(anchor='w',fill='x',padx=4,pady=(0,5))
    def selected(*, live=False):
        values=read_selection_controls(controls) if live else {k:v.get() for k,v in controls.items()}
        return build_selection(**values,minimum=0,total=total)
    def refresh(*_):
        values={k:v.get() for k,v in controls.items()} if _ else read_selection_controls(controls)
        timing={k:values[k] for k in ('reference','fps','unit','origin')}
        compact_info.configure(text=compact_video_information(total,file_fps,0))
        video_info.configure(text=video_information(total=total,file_fps=file_fps,minimum=0,**timing))
        availability.configure(text='')
        try:
            plan=build_selection(**values,minimum=0,total=total)
            summary.configure(text=plan.summary())
            messages=[]
            if spray:
                missing=missing_measurements(plan,lambda i:cache.file(i).is_file(),kind='annotated spray')
                messages.append(missing or 'All selected spray frames are cached.')
            messages.append(f'Actual time: {float(min(f.actual for f in plan.frames)):.9g}–{float(max(f.actual for f in plan.frames)):.9g} {plan.frames[0].unit}')
            availability.configure(text='\n'.join(messages))
        except PanelError as exc:
            summary.configure(text=str(exc))
    for var in controls.values(): var.trace_add('write',refresh)
    advanced_button.pack(fill='x',pady=(8,4))
    crop=section('Image crop',advanced)
    roi=field(crop,'Crop ROI (ymin, ymax, xmin, xmax)',f'0, {shape[0]}, 0, {shape[1]}' if shape else '',0,0,2)
    image_labels=section('Image labels',advanced)
    show_frame_number=tk.BooleanVar(master=win,value=True)
    ui_checkbox(image_labels,text='Show frame number',variable=show_frame_number).grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=3)
    overlay_group=section('Visible overlays',advanced)
    flags={}
    for i,(code,label) in enumerate(overlay_labels(spray, envelope_only=getattr(app, 'ultimo_metodo_selecionado', None)=='DROP_TERCEIRO').items()):
        flags[code]=tk.BooleanVar(master=win,value=True)
        ui_checkbox(overlay_group,text=label,variable=flags[code]).grid(row=i,column=0,columnspan=2,sticky='w',padx=8,pady=3)
    def toggle_all(value):
        for flag in flags.values(): flag.set(value)
    tools=ctk.CTkFrame(overlay_group,fg_color='transparent')
    tools.grid(row=len(flags),column=0,columnspan=2,sticky='ew',padx=8,pady=6)
    tools.grid_columnconfigure((0,1),weight=1)
    ui_button(tools,text='Select all',command=lambda:toggle_all(True)).grid(row=0,column=0,sticky='ew',padx=(0,4))
    ui_button(tools,text='Clear all',command=lambda:toggle_all(False)).grid(row=0,column=1,sticky='ew',padx=(4,0))
    ui_label(body,text='Visibility and calibration affect export only. Target appears inside each image. Frame number is optional. Actual time is shown if rounded.',wraplength=420,justify='left').pack(anchor='w',pady=(6,8))
    def ensure_current(ids):
        if (capture_session(app),getattr(app,'current_mode',None))!=session:
            raise PanelError('The analysis session changed. Reopen the panel.')
        if spray: cache.require(app,ids)
    def reset_defaults():
        nonlocal total,file_fps,shape,default_values,fps_source
        if not confirm_reset_defaults(messagebox, win):
            return
        try:
            ensure_current([])
            shape,total,file_fps=video_metadata(path)
            if spray: shape=cache.shape
            default_values,fps_source=suggest(controls['mode'].get())
            apply_defaults(controls,default_values,roi,shape,flags,preserve_mode=True)
            show_frame_number.set(True)
            advanced.pack_forget()
            advanced_button.configure(text="Advanced settings ▸")
            fps_note.configure(text=rate_note(fps_source))
            refresh()
        except (ValueError,OSError,RuntimeError) as exc:
            messagebox.showwarning('Masked Frames Panel',str(exc),parent=win)
    apply_defaults(controls,default_values,roi,shape,flags)
    fps_note.configure(text=rate_note(fps_source))
    refresh()
    def generate():
        try:
            plan=selected(live=True); ids=plan.indices
            if spray:
                missing=missing_measurements(plan,lambda i:cache.file(i).is_file(),kind='annotated spray')
                if missing: raise PanelError(missing)
            ensure_current(ids)
            nr,nc=plan.rows,plan.columns; ref=plan.reference; fps=float(plan.fps)
            region=tuple(map(int,roi._panel_entry.get().split(',')))
            if len(region)!=4 or shape is None: raise PanelError('Enter valid crop coordinates for a readable video.')
            validate_selection(ids,region,shape,total,nr,nc,ref,fps,selection=plan)
            if not confirm_rate(fps_source,default_values['fps'],controls['fps']._panel_entry.get(),messagebox,win): return
            if not confirm_duplicate_frames(plan,messagebox,win): return
            enabled=ALL-frozenset(code for code,flag in flags.items() if not flag.get())
            destination=filedialog.asksaveasfilename(parent=win,title='Save masked frames panel',defaultextension='.png',filetypes=[('PNG','*.png'),('TIFF','*.tif'),('JPEG','*.jpg'),('PDF','*.pdf')])
            if not destination: return
            ensure_current(ids)
            print(selection_log(plan))
            tiles=spray_tiles(app,cache,ids,region,enabled) if spray else render_legacy(ids,region,enabled)
            panel=compose_panel(ids,tiles,region,shape,total,nr,nc,ref,fps,selection=plan,
                                show_frame_number=show_frame_number.get())
            ensure_current(ids); save_panel(panel,destination)
            # Export calibration is local to this window; do not overwrite analysis settings.
            messagebox.showinfo('Success',f'Panel saved to:\n{destination}',parent=win)
        except (ValueError,OSError,RuntimeError,cv2.error) as exc:
            messagebox.showwarning('Masked Frames Panel',str(exc),parent=win)
    ui_button(win,text='Generate Masked Frames Panel',command=generate).pack(fill='x',padx=12,pady=(0,12))
    return win
