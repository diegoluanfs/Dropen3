"""Unannotated source-video export using the existing masked-panel controls."""
from pathlib import Path
import math

from .panel_frame_selection import (
    build_selection, read_selection_controls, add_selection_controls,
    target_times_field, confirm_reset_defaults, confirm_duplicate_frames, video_information, video_metadata,
    selection_log, integer,
)
from .panel_defaults import (
    suggest_defaults, apply_defaults, rate_note, confirm_rate, advanced_settings,
    compact_video_information,
)
from .wls_panel_cache import PanelError, validate_roi, key as wls_session_key
from .wls_masked_panel import draw_info_badge, save_panel
from ..ui.analyze_modeless import capture_session

TITLE = 'Generate Frames from Video'


def video_defaults(app, shape, total, file_fps, preferred_mode=None, *, available=None):
    """Use the same time/index convention as the corresponding masked exporter."""
    mode = getattr(app, 'current_mode', None)
    minimum, unit = (1, 's') if mode == 'HIS' else (0, 'ms')
    reference, rate = minimum, ''
    if mode == 'HIS':
        cache = getattr(app, '_wls_panel_cache', None)
        if cache is not None and cache.session == wls_session_key(app) and not cache.failed and cache.records:
            reference = min(cache.records)
            rate = cache.records[reference]['fps']
    elif mode in ('DROP', 'SPRAY_IMPACT', 'DROP_SPRAY'):
        params = getattr(app, 'params', {}) or {}
        try:
            dt = float(params.get('dt', 0))
            if math.isfinite(dt) and dt > 0:
                rate = 1 / dt
        except (ValueError, TypeError, OverflowError):
            pass
        if not rate:
            rate = params.get('fps_real', '')
        reference = getattr(app, 'frame_contato_inicial', minimum)
    # The source video has every decodable physical frame, not just measurements.
    if not isinstance(reference, int) or not minimum <= reference < minimum + total:
        reference = minimum
    values, source = suggest_defaults(minimum=minimum, total=total, available=available,
        reference=reference, analysis_fps=rate, file_fps=file_fps, unit=unit,
        shape=shape, preferred_mode=preferred_mode)
    return values, source, minimum


def validate_export(plan, roi, shape, total, minimum):
    if shape is None or not total:
        raise PanelError('Video metadata unavailable. Open a readable video first.')
    if any(not minimum <= i < minimum + total for i in plan.indices):
        raise PanelError('Selected frame is outside the video.')
    y0, y1, x0, x1 = validate_roi(roi, shape)
    w, h = x1-x0, y1-y0
    width = plan.columns*w + (plan.columns-1)*8
    height = plan.rows*h + (plan.rows-1)*8
    if width*height > 100_000_000:
        raise PanelError('Panel too large. Use fewer frames or a smaller crop.')
    return w, h, width, height


def render_video_panel(path, plan, roi, shape, total, minimum, *, show_frame_number=True):
    """Independent decoder; no changes to playback, analysis or cached results."""
    import cv2
    from PIL import Image
    w, h, width, height = validate_export(plan, roi, shape, total, minimum)
    panel = Image.new('RGB', (width, height), 'white')
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise PanelError('Could not open the selected video.')
        y0, y1, x0, x1 = roi
        for pos, selected in enumerate(plan.frames):
            # WLS Data Table numbering is one-based; OpenCV is zero-based.
            index = selected.index - minimum
            if not cap.set(cv2.CAP_PROP_POS_FRAMES, index):
                raise PanelError(f'Could not seek to frame {selected.index}.')
            ok, raw = cap.read()
            if not ok or raw is None or raw.shape[:2] != shape:
                raise PanelError(f'Could not decode frame {selected.index}. No partial panel was saved.')
            crop = raw[y0:y1, x0:x1]
            if crop.ndim == 2:
                rgb = cv2.cvtColor(crop, cv2.COLOR_GRAY2RGB)
            elif crop.shape[2] == 4:
                rgb = cv2.cvtColor(crop, cv2.COLOR_BGRA2RGB)
            else:
                rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
            tile = Image.fromarray(rgb)
            if tile.size != (w, h):
                raise PanelError('Unexpected crop dimensions.')
            panel.paste(draw_info_badge(tile, selected.labels(show_frame_number=show_frame_number)),
                ((pos % plan.columns)*(w+8), (pos // plan.columns)*(h+8)))
    finally:
        cap.release()
    return panel


def open_video_frames_panel(app, *, binary_cache=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import customtkinter as ctk
    import cv2
    from ..ui.appearance import ui_label, ui_entry, ui_button, ui_checkbox, font
    from ..ui.branding import configure_child_window

    binary = binary_cache is not None
    title = TITLE
    window_attr = '_video_frames_panel_window'
    if binary:
        from .binary_frames_panel import TITLE as binary_title, render_binary_panel, validate_binary_selection
        from .binary_panel_cache import current_binary_cache
        title = binary_title
        window_attr = '_binary_frames_panel_window'
    path = getattr(app, 'video_path', None)
    if not path or not Path(path).is_file():
        messagebox.showwarning(title, 'No valid video was loaded.', parent=app)
        return
    session = (capture_session(app), getattr(app, 'current_mode', None), binary_cache)
    existing = getattr(app, window_attr, None)
    if existing is not None and existing.winfo_exists():
        if existing._video_session == session:
            existing.lift(); existing.focus_set(); return existing
        existing.destroy()
    def metadata():
        if binary:
            return binary_cache.shape, binary_cache.total, binary_cache.file_fps
        return video_metadata(path)

    def suggestions(preferred_mode=None):
        if binary:
            return video_defaults(app, shape, total, file_fps, preferred_mode,
                                  available=binary_cache.records)
        return video_defaults(app, shape, total, file_fps, preferred_mode)

    shape, total, file_fps = metadata()
    defaults, fps_source, minimum = suggestions()
    win = ctk.CTkToplevel(app)
    setattr(app, window_attr, win)
    win._video_session = session
    win.title(title)
    configure_child_window(win, min_width=460, min_height=360)
    win.geometry('580x720')
    body = ctk.CTkScrollableFrame(win)
    body.pack(fill='both', expand=True, padx=12, pady=10)
    ui_label(body, text='Recorded binary masks' if binary else 'Original video frames').pack(anchor='w', pady=(2, 4))
    ui_label(body, text=('Frame numbers follow the WLS Data Table (one-based).' if minimum else 'Zero-based video frame numbers.') + (' Original mask dimensions; no scientific overlays.' if binary else ' No scientific overlays.'),
             wraplength=420, justify='left').pack(anchor='w')
    ui_button(body, text='Reset defaults', command=lambda: reset_defaults()).pack(fill='x', pady=(8,4))
    advanced, advanced_button = advanced_settings(body, ctk, ui_button)

    def section(title, parent=body):
        ui_label(parent, text=title).pack(anchor='w', pady=(12,3))
        group = ctk.CTkFrame(parent)
        group.pack(fill='x', pady=(0,4))
        group.grid_columnconfigure((0,1), weight=1)
        return group

    def field(parent, label, default, row, column, span=1):
        cell = ctk.CTkFrame(parent, fg_color='transparent')
        cell.grid(row=row, column=column, columnspan=span, sticky='nsew', padx=8, pady=6)
        heading = ui_label(cell, text=label); heading.pack(anchor='w')
        var = tk.StringVar(master=win, value=str(default))
        entry = ui_entry(cell, textvariable=var); entry.pack(fill='x')
        var._panel_entry, var._panel_cell, var._panel_label = entry, cell, heading
        return var

    controls = add_selection_controls(win=win, section=section, field=field, tk=tk, ctk=ctk,
        ui_label=ui_label, ui_button=ui_button, first=defaults['initial'], reference=defaults['reference'],
        fps=defaults['fps'], unit=defaults['unit'], file_fps=file_fps, minimum=minimum,
        advanced_section=lambda title: section(title, advanced),
        target_field=lambda *args: target_times_field(*args, ctk=ctk, ui_label=ui_label, font=font('entry')))
    info = section('Video information')
    compact = ui_label(info, text='', wraplength=420, justify='left')
    compact.grid(row=0, column=0, columnspan=2, sticky='w', padx=8, pady=6)
    fps_note = ui_label(body, text='', wraplength=420, justify='left')
    fps_note.pack(anchor='w', fill='x', padx=4, pady=3)
    detail = section('Video timing details', advanced)
    timing_info = ui_label(detail, text='', wraplength=420, justify='left')
    timing_info.grid(row=0, column=0, columnspan=2, sticky='w', padx=8, pady=6)
    summary = ui_label(body, text='', wraplength=420, justify='left')
    summary.pack(anchor='w', fill='x', padx=4, pady=(5,2))
    advanced_button.pack(fill='x', pady=(8,4))
    crop = section('Image crop', advanced)
    roi = field(crop, 'Crop ROI (ymin, ymax, xmin, xmax)', '', 0, 0, 2)
    image_labels = section('Image labels', advanced)
    show_frame_number = tk.BooleanVar(master=win, value=True)
    ui_checkbox(image_labels, text='Show frame number', variable=show_frame_number).grid(
        row=0, column=0, columnspan=2, sticky='w', padx=8, pady=3)
    ui_label(body, text='Target appears inside each image. Frame number is optional. Actual time is shown if rounded.',
             wraplength=420, justify='left').pack(anchor='w', pady=(6,8))

    def ensure_current():
        if (capture_session(app), getattr(app, 'current_mode', None), binary_cache) != session or (binary and current_binary_cache(app) is not binary_cache):
            raise PanelError('The analysis session changed. Reopen the panel.')

    def region(*, live=True):
        parts = (roi._panel_entry.get() if live else roi.get()).split(',')
        if len(parts) != 4:
            raise PanelError('Enter four crop coordinates.')
        return tuple(integer(p, 'Crop coordinate') for p in parts)

    def refresh(*_):
        # Trace notifications read StringVars only; Generate reads actual widgets.
        values = {k:v.get() for k,v in controls.items()}
        description = compact_video_information(total, file_fps, minimum)
        if binary:
            ids = sorted(binary_cache.records)
            description += f' | Binary masks: {len(ids)}'
            if ids:
                description += f' ({ids[0]}–{ids[-1]})'
        compact.configure(text=description)
        timing_info.configure(text=video_information(total=total, file_fps=file_fps, minimum=minimum,
            **{k:values[k] for k in ('reference','fps','unit','origin')}))
        try:
            plan = build_selection(**values, minimum=minimum, total=total)
            validate_export(plan, region(live=False), shape, total, minimum)
            if binary: validate_binary_selection(binary_cache, plan)
            summary.configure(text=plan.summary())
        except PanelError as exc:
            summary.configure(text=str(exc))

    def reset_defaults():
        nonlocal shape, total, file_fps, defaults, fps_source
        if not confirm_reset_defaults(messagebox, win):
            return
        try:
            ensure_current()
            shape, total, file_fps = metadata()
            defaults, fps_source, _ = suggestions(controls['mode'].get())
            apply_defaults(controls, defaults, roi, shape, {}, preserve_mode=True)
            show_frame_number.set(True)
            advanced.pack_forget()
            advanced_button.configure(text='Advanced settings ▸')
            fps_note.configure(text=rate_note(fps_source))
            refresh()
        except (ValueError, OSError, RuntimeError, cv2.error) as exc:
            messagebox.showwarning(title, str(exc), parent=win)

    def generate():
        try:
            ensure_current()
            values = read_selection_controls(controls)
            plan = build_selection(**values, minimum=minimum, total=total)
            bounds = region()
            validate_export(plan, bounds, shape, total, minimum)
            if binary: validate_binary_selection(binary_cache, plan)
            if not confirm_rate(fps_source, defaults['fps'], values['fps'], messagebox, win): return
            if not confirm_duplicate_frames(plan, messagebox, win): return
            dest = filedialog.asksaveasfilename(parent=win, title='Save binary frames panel' if binary else 'Save video frames panel', defaultextension='.png',
                filetypes=[('PNG','*.png'),('TIFF','*.tif'),('JPEG','*.jpg'),('PDF','*.pdf')])
            if not dest: return
            ensure_current()
            print(selection_log(plan).replace('[Dropen3 masked panel]', '[Dropen3 binary panel]' if binary else '[Dropen3 video panel]', 1))
            if binary:
                panel = render_binary_panel(binary_cache, plan, bounds, show_frame_number=show_frame_number.get())
            else:
                panel = render_video_panel(path, plan, bounds, shape, total, minimum,
                                           show_frame_number=show_frame_number.get())
            ensure_current()
            save_panel(panel, dest)
            messagebox.showinfo('Success', f'Panel saved to:\n{dest}', parent=win)
        except (ValueError, OSError, RuntimeError, cv2.error) as exc:
            messagebox.showwarning(title, str(exc), parent=win)

    apply_defaults(controls, defaults, roi, shape, {})
    fps_note.configure(text=rate_note(fps_source))
    for var in controls.values(): var.trace_add('write', refresh)
    roi.trace_add('write', refresh)
    refresh()
    ui_button(win, text='Generate Binary Frames Panel' if binary else 'Generate Frames Panel', command=generate).pack(fill='x', padx=12, pady=(0,12))
    return win
