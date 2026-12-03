"""Shared non-modal Hysteresis export UI; no scientific computations."""
from pathlib import Path
import os
import re
import math
import tempfile

from .wls_panel_cache import (METHODS, OVERLAYS, PanelError, current_cache,
                              validate_roi)


MAX_FRAMES = 60
MAX_COLUMNS = 6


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
               timestamp=True, angles=False, *, rows=None):
    from PIL import Image
    y0,y1,x0,x1 = validate_roi(roi, cache.shape)
    w,h=x1-x0,y1-y0
    if not 1 <= columns <= MAX_COLUMNS or not indices or len(indices) > MAX_FRAMES:
        raise PanelError('Choose 1–6 columns and 1–60 frames.')
    if rows is not None:
        if rows < 1 or rows * columns != len(indices):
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
            labels.extend((f"Target: {frame_time(index,r['fps'],reference):.9g} s",
                           f"Frame: {index}"))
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
    from ..ui.appearance import ui_label, ui_entry, ui_button, ui_checkbox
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
    ui_label(body, text='Frame numbers and times follow the WLS Data Table.',
             wraplength=420, justify='left').pack(anchor='w')

    def section(title):
        ui_label(body, text=title).pack(anchor='w', pady=(12, 3))
        group = ctk.CTkFrame(body)
        group.pack(fill='x', pady=(0, 4))
        group.grid_columnconfigure((0, 1), weight=1)
        return group

    def field(parent, label, default, row, column, span=1):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.grid(row=row, column=column, columnspan=span,
                       sticky='nsew', padx=8, pady=6)
        ui_label(container, text=label).pack(anchor='w')
        var = tk.StringVar(master=win, value=str(default))
        entry = ui_entry(container, textvariable=var)
        entry.pack(fill='x')
        return var

    first = min(cache.records)
    selection = section('Frame selection')
    initial = field(selection, 'Initial frame', first, 0, 0)
    interval = field(selection, 'Frame interval', 10, 0, 1)
    layout = section('Panel layout')
    rows = field(layout, 'Rows', 1, 0, 0)
    columns = field(layout, 'Columns (1–6)', 1, 0, 1)
    summary = ui_label(body, text='', wraplength=420, justify='left')
    summary.pack(anchor='w', fill='x', padx=4, pady=(5, 2))
    availability = ui_label(body, text='', wraplength=420, justify='left')
    availability.pack(anchor='w', fill='x', padx=4, pady=(0, 5))

    def selected_frames():
        return sequence_indices(initial.get(), rows.get(), columns.get(), interval.get())

    def refresh_preview(*_):
        try:
            ids = selected_frames()
            shown = ', '.join(map(str, ids[:12])) + (' …' if len(ids) > 12 else '')
            summary.configure(text=f'{len(ids)} images | Last frame: {ids[-1]}\nFrames: {shown}')
            missing = [i for i in ids if i not in cache.records]
            measured = f'Measured range: {min(cache.records)}–{max(cache.records)}' if cache.records else 'No measured frames.'
            detail = ('\nNot measured: ' + ', '.join(map(str, missing[:12])) + (' …' if len(missing) > 12 else '')) if missing else '\nAll selected frames are measured.'
            availability.configure(text=measured + detail)
        except PanelError as exc:
            summary.configure(text=str(exc))
            availability.configure(text='')

    for var in (initial, interval, rows, columns):
        var.trace_add('write', refresh_preview)
    refresh_preview()
    crop = section('Image crop')
    h, w = cache.shape
    roi = field(crop, 'Crop ROI (ymin, ymax, xmin, xmax)', f'0, {h}, 0, {w}', 0, 0, 2)
    overlay_group = section('Visible overlays')
    labels = {'contour':'Droplet contour', 'baseline':'Baseline', 'diameter':'Droplet diameter',
              'base_diameter':'Base diameter', 'contacts':'Contact points', 'tangents':'Contact angle tangents',
              'angles':'Contact angle values (L/R)'}
    flags = {}
    for i, (code, label) in enumerate(labels.items()):
        flags[code] = tk.BooleanVar(master=win, value=code != 'angles')
        ui_checkbox(overlay_group, text=label, variable=flags[code]).grid(
            row=i, column=0, columnspan=2, sticky='w', padx=8, pady=3)
    ui_label(body, text='Target time (s) and frame number appear inside each image in a gray information block.',
             wraplength=420, justify='left').pack(anchor='w', pady=(6, 8))

    def generate():
        try:
            cache.require(app)
            ids = selected_frames()
            nrows, cols = int(rows.get()), int(columns.get())
            region = tuple(map(int, roi.get().split(',')))
            if len(region) != 4:
                raise PanelError('Enter four crop coordinates.')
            validate_roi(region, cache.shape)
            cache.require(app, ids)
            fps = cache.records[ids[0]]['fps']
            if any(not abs(cache.records[i]['fps'] - fps) < 1e-9 for i in ids):
                raise PanelError('Inconsistent recording FPS in selected frames.')
            visible = [k for k in OVERLAYS if flags[k].get()]
            panel = make_panel(cache, ids, region, visible, reference=0, columns=cols,
                               timestamp=True, angles=flags['angles'].get(), rows=nrows)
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
