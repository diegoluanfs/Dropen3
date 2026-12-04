"""Shared export-only time calibration and selection for WLS and impact."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math
import re
from .wls_panel_cache import PanelError

MAX_FRAMES = 60
MAX_COLUMNS = 6
MAX_INDEX = 2_147_483_647
FRAME_MODE = 'By Frame Interval'
TIME_MODE = 'By Target Times'
RELATIVE = 'Relative to reference frame'
ABSOLUTE = 'Absolute video time'


def integer(value, name, minimum=0, maximum=MAX_INDEX):
    text = str(value).strip()
    if len(text) > 10 or not re.fullmatch(r'[0-9]+', text):
        raise PanelError(f'{name} must be an integer >= {minimum}.')
    n = int(text)
    if not minimum <= n <= maximum:
        raise PanelError(f'{name} must be between {minimum} and {maximum}.')
    return n


def number(value, name):
    text = str(value).strip()
    try:
        if len(text) > 64 or not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', text):
            raise ValueError()
        n = Decimal(text)
        if not n.is_finite() or abs(n.as_tuple().exponent) > 100 or abs(n.adjusted()) > 100:
            raise ValueError()
        return Fraction(n)
    except (ValueError, InvalidOperation, OverflowError) as exc:
        raise PanelError(f'{name} must be a finite number (use a decimal point).') from exc


def recording_rate(value):
    rate = number(value, 'Recording FPS')
    if rate <= 0:
        raise PanelError('Recording FPS must be positive.')
    return rate


def unit_scale(unit):
    if unit not in ('s', 'ms'):
        raise PanelError('Select seconds or milliseconds.')
    return 1000 if unit == 'ms' else 1


@dataclass(frozen=True)
class SelectedFrame:
    index: int
    requested: Fraction
    actual: Fraction
    unit: str
    requested_text: str | None = None

    @property
    def target_text(self):
        return self.requested_text if self.requested_text is not None else f'{float(self.requested):.12g}'

    @property
    def actual_text(self):
        return f'{float(self.actual):.12g}'

    @property
    def visibly_rounded(self):
        # Do not show a duplicate Actual line for a rounded decimal default.
        return self.requested != self.actual and self.target_text != self.actual_text

    def labels(self, *, show_frame_number=True):
        labels = [f'Target: {self.target_text} {self.unit}']
        if self.visibly_rounded:
            labels.append(f'Actual: {self.actual_text} {self.unit}')
        if show_frame_number:
            labels.append(f'Frame: {self.index}')
        return labels


@dataclass(frozen=True)
class Selection:
    frames: tuple
    rows: int
    columns: int
    reference: int
    fps: Fraction
    mode: str
    origin: str = RELATIVE

    @property
    def indices(self):
        return [f.index for f in self.frames]

    @property
    def duplicates(self):
        return len(set(self.indices)) != len(self.frames)

    def summary(self):
        shown = ', '.join(map(str, self.indices[:12])) + (' …' if len(self.frames) > 12 else '')
        text = f'{len(self.frames)} images | Last selected frame: {self.indices[-1]}\nFrames: {shown}'
        if self.duplicates:
            text += '\nSome target times select the same frame; each requested tile is retained.'
        if self.mode == TIME_MODE:
            mappings = [f'{f.target_text} {f.unit} → frame {f.index}' +
                        (f' (actual {f.actual_text} {f.unit})' if f.visibly_rounded else '')
                        for f in self.frames[:6]]
            text += '\n' + '; '.join(mappings) + ('; …' if len(self.frames)>6 else '')
        adjusted = sum(f.visibly_rounded for f in self.frames)
        if adjusted:
            text += f'\n{adjusted} target(s) rounded to the nearest acquired frame. Actual time will be shown.'
        if self.rows*self.columns > len(self.frames):
            text += f'\n{self.rows*self.columns-len(self.frames)} unused grid cell(s).'
        return text


def effective_reference(reference, origin, minimum, total=None):
    """Absolute time starts at the first physical frame, not virtual WLS frame 0."""
    if origin == ABSOLUTE:
        return minimum
    if origin != RELATIVE:
        raise PanelError('Select a valid time origin.')
    ref = integer(reference, 'Reference frame')
    # WLS reference 0 is retained as a virtual origin for the Data Table.
    if total is not None and total > 0 and ref >= total + minimum:
        raise PanelError(f'Reference frame {ref} is outside the video. Valid video frames: {minimum}–{minimum+total-1}.')
    return ref


def format_time(value, unit):
    return f'{float(value):.12g} {unit}'


def frame_time_at(index, reference, fps, unit):
    return Fraction(index-reference)*unit_scale(unit)/fps


def video_information(*, total, file_fps, minimum, reference, fps, unit, origin=RELATIVE):
    """Show bounds independently of whether the current selection is valid."""
    lines = []
    if total and total > 0:
        lines.append(f'Video frames: {minimum}–{minimum+total-1} ({total} total)')
        if file_fps and math.isfinite(file_fps) and file_fps > 0:
            lines.append(f'File FPS: {file_fps:.9g} | Playback duration: {total/file_fps:.9g} s')
        else:
            lines.append('File FPS / playback duration unavailable.')
    else:
        lines.append('Video frame count unavailable; exact upper bound unknown.')
    try:
        rate = recording_rate(fps)
        scale = unit_scale(unit)
        ref = effective_reference(reference, origin, minimum, total)
        lines.append(f'Time zero: frame {ref}' + (' (virtual WLS Data Table origin)' if ref < minimum else ''))
        if total and total > 0:
            lines.append(f'Acquisition duration: {format_time(Fraction(total)*scale/rate, unit)}')
            lo = frame_time_at(minimum, ref, rate, unit)
            hi = frame_time_at(minimum+total-1, ref, rate, unit)
            lines.append(f'Minimum target time: {format_time(lo, unit)}')
            lines.append(f'Maximum target time: {format_time(hi, unit)}')
            lines.append('Limits are timestamps of the first and last video frames; measurements may cover less.')
        else:
            lines.append(f'Minimum target time: {format_time(frame_time_at(minimum, ref, rate, unit), unit)} | Maximum: unknown')
    except PanelError as exc:
        lines.append(str(exc))
    return '\n'.join(lines)


def missing_measurements(plan, available, *, kind='measured'):
    """Report exact missing targets; never silently substitute or drop a frame."""
    absent = [f for f in plan.frames if not available(f.index)]
    if not absent:
        return ''
    shown = '; '.join(f'{format_time(f.requested, f.unit)} → frame {f.index}' for f in absent[:8])
    if len(absent) > 8:
        shown += f'; +{len(absent)-8} more'
    return (f'No {kind} frames available for: {shown}. ' +
            ('Select frames listed in Data Table.' if kind == 'measured' else 'Run the analysis through the requested frames first.'))


def measured_information(records, *, reference, fps, unit, minimum, total=None, origin=RELATIVE):
    if not records:
        return 'No measured frames.'
    first, last = min(records), max(records)
    text = f'Measured frames: {first}–{last} ({len(records)} measured; gaps possible).'
    try:
        ref = effective_reference(reference, origin, minimum, total)
        rate = recording_rate(fps)
        text += ('\nFirst measured target: '+format_time(frame_time_at(first, ref, rate, unit), unit)
                 +' | Last measured target: '+format_time(frame_time_at(last, ref, rate, unit), unit))
    except PanelError:
        pass
    return text


def exact_target_text(token):
    """Display the user's decimal value without replacing it with frame time."""
    value = Decimal(str(token).strip())
    if not value: return '0'
    text = format(value, 'f')
    if len(text)>64: return str(value)
    return text.rstrip('0').rstrip('.') if '.' in text else text


class TargetTimesControl:
    """The visible text widget is the sole source of target times.

    No StringVar mirror or default snapshot. Modified events update the summary,
    while Generate reads the widget immediately, even before events are drained.
    """
    def __init__(self, textbox, cell, label, default):
        self._textbox = textbox
        self._panel_cell = cell
        self._panel_label = label
        self._callbacks = []
        self.set(default)
        textbox.bind('<<Modified>>', self._modified, add='+')

    def get(self):
        return self._textbox.get('1.0', 'end-1c')

    def set(self, value):
        self._textbox.delete('1.0', 'end')
        self._textbox.insert('1.0', str(value))
        self._textbox.edit_modified(False)
        self._notify()

    def trace_add(self, mode, callback):
        if mode != 'write':
            raise ValueError('Only write notifications are supported.')
        self._callbacks.append(callback)

    def _notify(self):
        for callback in tuple(self._callbacks):
            callback()

    def _modified(self, _event=None):
        if self._textbox.edit_modified():
            self._textbox.edit_modified(False)
            self._notify()


def target_times_field(parent, label, default, row, column, span, *, ctk, ui_label, font=None):
    cell = ctk.CTkFrame(parent, fg_color='transparent')
    cell.grid(row=row, column=column, columnspan=span, sticky='nsew', padx=8, pady=6)
    heading = ui_label(cell, text=label)
    heading.pack(anchor='w')
    options = dict(height=70, wrap='word', undo=True)
    if font is not None:
        options['font'] = font
    textbox = ctk.CTkTextbox(cell, **options)
    textbox.pack(fill='x')
    return TargetTimesControl(textbox, cell, heading, default)


def read_selection_controls(controls):
    """Read actual widgets, including the independent target text control."""
    return {key: getattr(var, '_panel_entry', var).get() for key,var in controls.items()}


def selection_log(plan):
    """Diagnostic trace of the exact immutable export selection, not defaults."""
    return ('[Dropen3 masked panel] ' + plan.mode + ' | ' + '; '.join(
        ' / '.join(frame.labels()) for frame in plan.frames))


def build_selection(*, mode, initial, interval, targets, rows, columns, reference, fps, unit, minimum=0, total=None, origin=RELATIVE):
    nr = integer(rows, 'Rows', 1, MAX_FRAMES)
    nc = integer(columns, 'Columns', 1, MAX_COLUMNS)
    if nr*nc > MAX_FRAMES:
        raise PanelError(f'Use at most {MAX_FRAMES} grid cells.')
    ref = effective_reference(reference, origin, minimum, total)
    rate = recording_rate(fps)
    scale = unit_scale(unit)
    if mode == FRAME_MODE:
        start = integer(initial, 'Initial frame', minimum)
        step = integer(interval, 'Frame interval', 1)
        indices = [start+i*step for i in range(nr*nc)]
        requested = [Fraction(i-ref)*scale/rate for i in indices]
    elif mode == TIME_MODE:
        tokens = str(targets).split(',')
        if not 1 <= len(tokens) <= MAX_FRAMES or any(not t.strip() for t in tokens):
            raise PanelError('Enter 1–60 target times separated by commas (decimal point).')
        if len(tokens) > nr*nc:
            raise PanelError(f'Grid has {nr*nc} cells but {len(tokens)} target times. Increase rows or columns.')
        requested = [number(t, 'Target time') for t in tokens]
        # Exact rational arithmetic; round half to even, as Python round in the legacy panel.
        indices = [ref+round(t*rate/scale) for t in requested]
    else:
        raise PanelError('Select a valid frame selection mode.')
    maximum = min(MAX_INDEX, total+minimum-1) if total is not None and total > 0 else MAX_INDEX
    invalid = [(i,t) for i,t in zip(indices,requested) if i < minimum or i > maximum]
    if invalid:
        shown = '; '.join(f'{format_time(t,unit)} → frame {i}' for i,t in invalid[:8])
        if len(invalid)>8: shown += f'; +{len(invalid)-8} more'
        limits = f'Minimum target time: {format_time(frame_time_at(minimum,ref,rate,unit),unit)}.'
        if total is not None and total > 0:
            limits += f' Maximum target time: {format_time(frame_time_at(maximum,ref,rate,unit),unit)}.'
        raise PanelError(f'Outside video or supported frame range: {shown}. Valid frames: {minimum}–{maximum}. {limits}')
    texts = [exact_target_text(t) for t in tokens] if mode == TIME_MODE else [None]*len(indices)
    frames = tuple(SelectedFrame(i, t, Fraction(i-ref)*scale/rate, unit, text)
                   for i,t,text in zip(indices, requested, texts))
    return Selection(frames,nr,nc,ref,rate,mode,origin)


def validate_plan(plan, indices, rows, columns):
    if plan is not None and (list(indices) != plan.indices or rows != plan.rows or columns != plan.columns):
        raise PanelError('Frame selection and grid do not match.')


def add_selection_controls(*, win, section, field, tk, ctk, ui_label, ui_button, first, reference, fps, unit, file_fps, minimum, advanced_section=None, target_field=None):
    """Build identical selection controls in the existing non-modal panels."""
    selection = section('Frame selection')
    mode = tk.StringVar(master=win, value=FRAME_MODE)
    ctk.CTkOptionMenu(selection, values=[FRAME_MODE,TIME_MODE], variable=mode).grid(row=0,column=0,columnspan=2,sticky='ew',padx=8,pady=6)
    initial = field(selection,'Initial frame',first,1,0)
    interval = field(selection,'Frame interval (step)',10,1,1)
    origin = tk.StringVar(master=win,value=RELATIVE)
    ui_label(selection,text='Time origin').grid(row=2,column=0,columnspan=2,sticky='w',padx=8,pady=(6,0))
    ctk.CTkOptionMenu(selection,values=[RELATIVE,ABSOLUTE],variable=origin).grid(row=3,column=0,columnspan=2,sticky='ew',padx=8,pady=6)
    ref = field(selection,'Reference frame (t = 0)',reference,4,0,2)
    origin_hint = ui_label(selection,text='',wraplength=420,justify='left')
    origin_hint.grid(row=5,column=0,columnspan=2,sticky='w',padx=8,pady=4)
    targets = (target_field or field)(selection,'Target times (comma-separated, decimal point)','0, 0.2, 0.5, 1, 2, 4, 7, 10, 15' if unit=='ms' else '0, 1, 2',6,0,2)
    timing = (advanced_section or section)('Time calibration')
    recording = field(timing,'Recording FPS',fps,0,0,2)
    units = tk.StringVar(master=win,value=unit)
    def update_unit(*_):
        targets._panel_label.configure(text=f'Target times ({units.get()}, comma-separated)')
    units.trace_add('write',update_unit); update_unit()
    ui_label(timing,text='Time unit').grid(row=1,column=0,sticky='w',padx=8,pady=3)
    ctk.CTkOptionMenu(timing,values=['s','ms'],variable=units).grid(row=1,column=1,sticky='ew',padx=8,pady=3)
    ui_label(timing,text=('File FPS: '+f'{file_fps:.9g}' if file_fps else 'File FPS unavailable')+' — use actual acquisition FPS, not playback speed. Changing the unit reinterprets the entered values.',wraplength=420,justify='left').grid(row=2,column=0,columnspan=2,sticky='w',padx=8,pady=6)
    layout = section('Panel layout')
    rows = field(layout,'Rows',1,0,0)
    columns = field(layout,'Columns (1–6)',1,0,1)
    def fit_rows():
        try:
            nc = integer(getattr(columns, '_panel_entry', columns).get(), 'Columns', 1, MAX_COLUMNS)
            tokens = getattr(targets, '_panel_entry', targets).get().split(',')
            if not 1 <= len(tokens) <= MAX_FRAMES or any(not t.strip() for t in tokens):
                return
            nr = (len(tokens)+nc-1)//nc
            if nr*nc <= MAX_FRAMES:
                rows.set(str(nr))
        except PanelError:
            return
    fit = ui_button(layout,text='Fit rows to target times',command=fit_rows)
    fit.grid(row=1,column=0,columnspan=2,sticky='ew',padx=8,pady=6)
    def visibility(*_):
        time_mode = mode.get()==TIME_MODE
        if time_mode:
            initial._panel_cell.grid_remove(); interval._panel_cell.grid_remove()
            targets._panel_cell.grid(row=6,column=0,columnspan=2,sticky='nsew',padx=8,pady=6)
            fit.grid(row=1,column=0,columnspan=2,sticky='ew',padx=8,pady=6)
        else:
            targets._panel_cell.grid_remove(); fit.grid_remove()
            initial._panel_cell.grid(row=1,column=0,sticky='nsew',padx=8,pady=6)
            interval._panel_cell.grid(row=1,column=1,sticky='nsew',padx=8,pady=6)
        if origin.get()==ABSOLUTE:
            ref._panel_cell.grid_remove()
            origin_hint.configure(text=f'Time zero is the first video frame ({minimum}). Times use Recording FPS.')
        else:
            ref._panel_cell.grid(row=4,column=0,columnspan=2,sticky='nsew',padx=8,pady=6)
            ref._panel_label.configure(text='Initial frame (t = 0)' if time_mode else 'Reference frame (t = 0)')
            origin_hint.configure(text='Times are relative to this frame.' + (' WLS reference 0 is virtual (Data Table origin); frame 1 is the first video frame.' if minimum==1 else ''))
    mode.trace_add('write',visibility); origin.trace_add('write',visibility); visibility()
    return dict(mode=mode,initial=initial,interval=interval,targets=targets,rows=rows,columns=columns,reference=ref,fps=recording,unit=units,origin=origin)


def confirm_reset_defaults(messagebox, parent):
    """Require explicit consent before discarding custom panel settings."""
    return messagebox.askyesno(
        'Reset defaults',
        'Restore the default panel settings? Your custom values will be lost.\n\n'
        'The current frame selection mode will be preserved.',
        parent=parent, icon='warning', default='no',
    )


def confirm_duplicate_frames(plan, messagebox, parent):
    if not plan.duplicates:
        return True
    return messagebox.askyesno('Repeated frame selection',
        'Several requested times map to the same acquired frame. Keep all requested tiles?', parent=parent)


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
