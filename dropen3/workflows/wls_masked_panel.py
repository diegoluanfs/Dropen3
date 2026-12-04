"""Shared non-modal Hysteresis export UI; no scientific computations."""
from pathlib import Path
import os
import re
import math
import tempfile

from .wls_panel_cache import (METHODS, OVERLAYS, PanelError, current_cache,
                              validate_roi)


from .panel_frame_selection import (MAX_FRAMES, MAX_COLUMNS, build_selection,
                                    validate_plan, add_selection_controls, confirm_reset_defaults, confirm_duplicate_frames, video_metadata, read_selection_controls,
                                    video_information, measured_information, missing_measurements, target_times_field, selection_log)


from .panel_defaults import (suggest_defaults, apply_defaults, rate_note, confirm_rate, advanced_settings, compact_video_information)


def sequence_indices(initial, rows, columns, interval):
    """Generate an exact row-major grid using one-based Data Table frame IDs."""
    values = []
    for name, value in zip(('Initial frame', 'Rows', 'Columns', 'Frame interval'),
                           (initial, rows, columns, interval)):
        if not re.fullmatch(r'[0-9]+', str(value).strip()):
            raise PanelError(f'{name} must be a positive integer.')
        try:
            n = int(value)
        except (ValueError, OverflowError) as exc:
            raise PanelError(f'{name} is invalid.') from exc
        if n < 1:
            raise PanelError(f'{name} must be a positive integer.')
        values.append(n)
    start, rows, columns, step = values
    if columns > MAX_COLUMNS or rows * columns > MAX_FRAMES:
        raise PanelError(f'Use at most {MAX_COLUMNS} columns and {MAX_FRAMES} images.')
    return [start + i * step for i in range(rows * columns)]


def frame_time(index, fps, reference=0):
    """Match the WLS Data Table time origin by default."""
    if not math.isfinite(fps) or fps <= 0:
        raise PanelError('Invalid analysis FPS.')
    return (index - reference) / fps


def _badge_font(size):
    from PIL import ImageFont
    for name in ('DejaVuSans-Bold.ttf', 'arialbd.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow versions before scalable default fonts
        return ImageFont.load_default()


def draw_info_badge(image, labels):
    """Render a measured-size badge inside a native-resolution RGB tile.

    Never modify the input image, resize it, or reserve an external text band.
    The original scientific annotations remain unchanged outside the badge.
    """
    from PIL import ImageDraw
    if not labels:
        return image
    tile = image.copy()
    w, h = tile.size
    draw = ImageDraw.Draw(tile)
    margin = max(2, min(18, round(min(w, h) * .018)))
    preferred = max(12, min(40, round(w / 28), round(h / 15)))
    for size in range(preferred, 9, -1):
        font = _badge_font(size)
        pad_x, pad_y = max(4, round(size * .48)), max(3, round(size * .32))
        line_gap = max(2, round(size * .18))
        bounds = [draw.textbbox((0, 0), line, font=font) for line in labels]
        widths = [right-left for left, top, right, bottom in bounds]
        heights = [bottom-top for left, top, right, bottom in bounds]
        box_w = max(widths) + 2 * pad_x
        box_h = sum(heights) + (len(labels)-1)*line_gap + 2*pad_y
        if box_w <= w-2*margin and box_h <= h-2*margin:
            break
    else:
        raise PanelError('Crop is too small for the in-image information block. Widen or enlarge it.')
    x, y = margin, margin
    draw.rounded_rectangle((x, y, x+box_w-1, y+box_h-1),
                           radius=min(max(3, round(size*.3)), box_h//2, box_w//2),
                           fill=(102, 102, 102), outline=(40, 40, 40),
                           width=max(1, round(size/16)))
    cursor = y+pad_y
    for label, (left, top, right, bottom) in zip(labels, bounds):
        draw.text((x+pad_x-left, cursor-top), label, font=font, fill=(255,255,255))
        cursor += bottom-top+line_gap
    return tile


def make_panel(cache, indices, roi, overlays, reference=0, columns=3,
               timestamp=True, angles=False, *, rows=None, selection=None, show_frame_number=True):
    from PIL import Image
    y0,y1,x0,x1 = validate_roi(roi, cache.shape)
    w,h=x1-x0,y1-y0
    if not 1 <= columns <= MAX_COLUMNS or not indices or len(indices) > MAX_FRAMES:
        raise PanelError('Choose 1–6 columns and 1–60 frames.')
    validate_plan(selection, indices, rows, columns)
    if rows is not None:
        if rows < 1 or rows * columns > MAX_FRAMES or (rows * columns != len(indices) if selection is None else rows * columns < len(indices)):
            raise PanelError('Rows × columns must equal the number of frames.')
        cols = columns
    else:
        cols = min(columns, len(indices))
        rows = (len(indices) + cols - 1) // cols
    # Native tile dimensions; all metadata is drawn inside each tile.
    gap=8
    width=cols*w+(cols-1)*gap; height=rows*h+(rows-1)*gap
    if width*height > 100_000_000:
        raise PanelError('Panel too large. Use fewer frames or a smaller crop.')
    panel=Image.new('RGB',(width,height),'white')
    for pos,index in enumerate(indices):
        x=(pos%cols)*(w+gap); y=(pos//cols)*(h+gap)
        tile=Image.fromarray(cache.read(index,roi,overlays))
        r=cache.records[index]
        labels=[]
        if timestamp:
            if selection is not None:
                labels.extend(selection.frames[pos].labels(show_frame_number=show_frame_number))
            else:
                labels.append(f"Target: {frame_time(index,r['fps'],reference):.9g} s")
                if show_frame_number:
                    labels.append(f'Frame: {index}')
        if angles:
            fmt=lambda a: 'N/A' if a is None else f'{a:.2f}°'
            labels.append(f"L: {fmt(r['left_angle'])} | R: {fmt(r['right_angle'])}")
        panel.paste(draw_info_badge(tile, labels),(x,y))
    return panel


def save_panel(panel, path):
    suffix=Path(path).suffix.lower()
    formats={'.png':'PNG','.tif':'TIFF','.tiff':'TIFF','.jpg':'JPEG','.jpeg':'JPEG','.pdf':'PDF'}
    if suffix not in formats:
        raise PanelError('Choose PNG, TIFF, JPEG or PDF.')
    path=Path(path)
    fd,tmp=tempfile.mkstemp(prefix='.dropen3-',suffix=suffix,dir=path.parent)
    os.close(fd)
    try:
        options={'dpi':(300,300)}
        if formats[suffix]=='JPEG': options.update(quality=95,subsampling=0)
        if formats[suffix]=='PDF': options={'resolution':300.0}
        panel.save(tmp,format=formats[suffix],**options)
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def open_wls_masked_panel(app):
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import customtkinter as ctk
    from ..ui.appearance import ui_label, ui_entry, ui_button, ui_checkbox, font
    from ..ui.branding import configure_child_window
    try:
        cache=current_cache(app)
    except PanelError as exc:
        messagebox.showwarning('Hysteresis Panel',str(exc),parent=app)
        return
    existing=getattr(app,'_wls_masked_panel_window',None)
    if existing is not None and existing.winfo_exists():
        if getattr(existing,'_wls_cache',None) is cache:
            existing.lift(); existing.focus_set(); return existing
        existing.destroy()
    win=ctk.CTkToplevel(app); app._wls_masked_panel_window=win; win._wls_cache=cache
    win.title('Generate Masked Frames Panel — Hysteresis')
    configure_child_window(win,min_width=460,min_height=360)
    win.geometry('580x720')
    body=ctk.CTkScrollableFrame(win); body.pack(fill='both',expand=True,padx=12,pady=10)
    ui_label(body, text=METHODS[cache.session[1]]).pack(anchor='w', pady=(2, 4))
    ui_label(body, text='Frame numbers follow the WLS Data Table. Default timing follows the analysis.',
             wraplength=420, justify='left').pack(anchor='w')

    ui_button(body,text='Reset defaults',command=lambda:reset_defaults()).pack(fill='x',pady=(8,4))
    advanced, advanced_button = advanced_settings(body, ctk, ui_button)
    def section(title, parent=body):
        ui_label(parent, text=title).pack(anchor='w', pady=(12, 3))
        group = ctk.CTkFrame(parent)
        group.pack(fill='x', pady=(0, 4))
        group.grid_columnconfigure((0, 1), weight=1)
        return group

    def field(parent, label, default, row, column, span=1):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.grid(row=row, column=column, columnspan=span,
                       sticky='nsew', padx=8, pady=6)
        label_widget = ui_label(container, text=label)
        label_widget.pack(anchor='w')
        var = tk.StringVar(master=win, value=str(default))
        entry = ui_entry(container, textvariable=var)
        entry.pack(fill='x')
        var._panel_entry = entry
        var._panel_cell = container
        var._panel_label = label_widget
        return var

    first = min(cache.records)
    shape = cache.shape
    _, total, file_fps = video_metadata(cache.session[2])
    default_values, fps_source = suggest_defaults(minimum=1,total=total,available=cache.records,
        reference=first,analysis_fps=cache.records[first]['fps'],file_fps=file_fps,unit='s',shape=shape)
    controls = add_selection_controls(win=win, section=section, field=field, tk=tk,
        ctk=ctk, ui_label=ui_label, ui_button=ui_button, first=first, reference=first,
        fps=default_values['fps'], unit='s', file_fps=file_fps, minimum=1,
        advanced_section=lambda title:section(title,advanced),
        target_field=lambda *args: target_times_field(*args,ctk=ctk,ui_label=ui_label,font=font("entry")))
    info = section('Video information')
    fps_note = ui_label(body,text='',wraplength=420,justify='left')
    fps_note.pack(anchor='w',fill='x',padx=4,pady=3)
    compact_info = ui_label(info,text='',wraplength=420,justify='left')
    compact_info.grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    detail = section('Video timing details',advanced)
    video_info = ui_label(detail,text='',wraplength=420,justify='left')
    video_info.grid(row=0,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    summary = ui_label(body, text='', wraplength=420, justify='left')
    summary.pack(anchor='w', fill='x', padx=4, pady=(5, 2))
    availability = ui_label(body, text='', wraplength=420, justify='left')
    availability.pack(anchor='w', fill='x', padx=4, pady=(0, 5))

    def selected_frames(*, live=False):
        values = read_selection_controls(controls) if live else {k:v.get() for k,v in controls.items()}
        return build_selection(**values, minimum=1, total=total)

    def refresh_preview(*_):
        values = {k:v.get() for k,v in controls.items()} if _ else read_selection_controls(controls)
        timing = {k:values[k] for k in ('reference','fps','unit','origin')}
        compact_info.configure(text=compact_video_information(total,file_fps,1))
        video_info.configure(text=video_information(total=total,file_fps=file_fps,minimum=1,**timing))
        measured = measured_information(cache.records,minimum=1,total=total,**timing)
        availability.configure(text=measured)
        try:
            plan = build_selection(**values, minimum=1, total=total)
            summary.configure(text=plan.summary())
            missing = missing_measurements(plan,cache.records.__contains__)
            availability.configure(text=measured+'\n'+(missing or 'All selected frames are measured.'))
        except PanelError as exc:
            summary.configure(text=str(exc))

    for var in controls.values():
        var.trace_add('write', refresh_preview)
    advanced_button.pack(fill='x',pady=(8,4))
    crop = section('Image crop',advanced)
    h, w = cache.shape
    roi = field(crop, 'Crop ROI (ymin, ymax, xmin, xmax)', f'0, {h}, 0, {w}', 0, 0, 2)
    image_labels = section('Image labels',advanced)
    show_frame_number = tk.BooleanVar(master=win, value=True)
    ui_checkbox(image_labels, text='Show frame number', variable=show_frame_number).grid(
        row=0, column=0, columnspan=2, sticky='w', padx=8, pady=3)
    overlay_group = section('Visible overlays',advanced)
    labels = {'contour':'Droplet contour', 'baseline':'Baseline', 'diameter':'Droplet diameter',
              'base_diameter':'Base diameter', 'contacts':'Contact points', 'tangents':'Contact angle tangents',
              'angles':'Contact angle values (L/R)'}
    flags = {}
    for i, (code, label) in enumerate(labels.items()):
        flags[code] = tk.BooleanVar(master=win, value=True)
        ui_checkbox(overlay_group, text=label, variable=flags[code]).grid(
            row=i, column=0, columnspan=2, sticky='w', padx=8, pady=3)
    ui_label(body, text='Target appears inside each image. Frame number is optional. Actual time is included if the target was rounded. FPS and reference edits affect this export only.',
             wraplength=420, justify='left').pack(anchor='w', pady=(6, 8))

    def reset_defaults():
        nonlocal total, file_fps, shape, default_values, fps_source
        if not confirm_reset_defaults(messagebox, win):
            return
        try:
            cache.require(app)
            _, total, file_fps = video_metadata(cache.session[2])
            shape = cache.shape
            first_measured = min(cache.records)
            default_values, fps_source = suggest_defaults(minimum=1,total=total,available=cache.records,
                reference=first_measured,analysis_fps=cache.records[first_measured]['fps'],
                file_fps=file_fps,unit='s',shape=shape,preferred_mode=controls['mode'].get())
            apply_defaults(controls,default_values,roi,shape,flags,preserve_mode=True)
            show_frame_number.set(True)
            advanced.pack_forget()
            advanced_button.configure(text="Advanced settings ▸")
            fps_note.configure(text=rate_note(fps_source))
            refresh_preview()
        except (ValueError,OSError) as exc:
            messagebox.showwarning('Hysteresis Panel',str(exc),parent=win)
    apply_defaults(controls,default_values,roi,shape,flags)
    fps_note.configure(text=rate_note(fps_source))
    refresh_preview()

    def generate():
        try:
            cache.require(app)
            plan = selected_frames(live=True)
            ids = plan.indices
            nrows, cols = plan.rows, plan.columns
            region = tuple(map(int, roi._panel_entry.get().split(',')))
            if len(region) != 4:
                raise PanelError('Enter four crop coordinates.')
            validate_roi(region, cache.shape)
            missing = missing_measurements(plan,cache.records.__contains__)
            if missing: raise PanelError(missing)
            cache.require(app, ids)
            fps = cache.records[ids[0]]['fps']
            if any(not abs(cache.records[i]['fps'] - fps) < 1e-9 for i in ids):
                raise PanelError('Inconsistent recording FPS in selected frames.')
            visible = [k for k in OVERLAYS if flags[k].get()]
            if not confirm_rate(fps_source,default_values['fps'],controls['fps']._panel_entry.get(),messagebox,win):
                return
            if not confirm_duplicate_frames(plan, messagebox, win):
                return
            print(selection_log(plan))
            panel = make_panel(cache, ids, region, visible, reference=plan.reference, columns=cols,
                               timestamp=True, angles=flags['angles'].get(), rows=nrows, selection=plan,
                               show_frame_number=show_frame_number.get())
            path = filedialog.asksaveasfilename(parent=win, title='Save masked frames panel',
                defaultextension='.png', filetypes=[('PNG','*.png'), ('TIFF','*.tif'), ('JPEG','*.jpg'), ('PDF','*.pdf')])
            if not path:
                return
            cache.require(app, ids)
            save_panel(panel, path)
            messagebox.showinfo('Success', f'Panel saved to:\n{path}', parent=win)
        except (ValueError, OSError) as exc:
            messagebox.showwarning('Hysteresis Panel', str(exc), parent=win)
    ui_button(win, text='Generate Masked Frames Panel', command=generate).pack(
        fill='x', padx=12, pady=(0, 12))
    # No grab_set, topmost or wait_window: Home stays accessible.
    return win
