"""Export-only suggestions. No edits to a user's settings outside explicit reset."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from .panel_frame_selection import (FRAME_MODE, TIME_MODE, RELATIVE, MAX_INDEX,
    recording_rate, unit_scale)
from .wls_panel_cache import PanelError


def choose_rate(analysis_fps, file_fps):
    for value, source in ((analysis_fps, 'analysis'), (file_fps, 'file')):
        try:
            recording_rate(value)
            return str(value), source
        except PanelError:
            pass
    return '', 'unknown'


def rate_note(source):
    return {'analysis': 'Suggested FPS: analysis acquisition rate.',
            'file': 'Suggested FPS: file playback rate only. Confirm actual recording FPS in Advanced settings.',
            'unknown': 'Recording FPS unavailable. Enter the actual acquisition rate in Advanced settings.'}[source]


def decimal_time(value):
    with localcontext() as ctx:
        ctx.prec = 35
        return format(Decimal(value.numerator)/Decimal(value.denominator), '.12g')


def spray_indices(cache):
    return sorted(int(p.stem) for p in Path(cache.directory.name).glob('*.png')
                  if p.stem.isascii() and p.stem.isdigit() and p.is_file())


def suggest_defaults(*, minimum, total, available, reference, analysis_fps, file_fps, unit, shape, preferred_mode=None):
    """available=None means legacy renderer supports the physical video range.
    A non-None iterable is an exact set of cached frame IDs, not a min/max interval.
    """
    maximum = min(MAX_INDEX, minimum+total-1) if total and total>0 else MAX_INDEX
    if available is None:
        ids = range(minimum, maximum+1) if total and total>0 else ()
    else:
        ids = sorted({i for i in available if isinstance(i,int) and minimum<=i<=maximum})
    fps, source = choose_rate(analysis_fps, file_fps)
    n = min(6,len(ids))
    # Existing panel limits also apply to automatically generated grids.
    if shape and shape[0]>0 and shape[1]>0:
        while n>1:
            r,c = (2,3) if n==6 else ((2,2) if n==4 else (1,n))
            if (c*shape[1]+(c-1)*8)*(r*shape[0]+(r-1)*8)<=100_000_000: break
            n-=1
    if preferred_mode not in (None, FRAME_MODE, TIME_MODE):
        raise PanelError('Select a valid frame selection mode.')
    if n:
        first,last = ids[0],ids[-1]
        step=max(1,(last-first)//max(1,n-1))
        uniform=[first+i*step for i in range(n)]
        # Contiguous video ranges have O(1) membership. Cached sets avoid gaps.
        lookup=ids if isinstance(ids,range) else set(ids)
        if all(i in lookup for i in uniform):
            picked=uniform; mode=FRAME_MODE
        else:
            picked=[ids[round(Fraction(i*(len(ids)-1),max(1,n-1)))] for i in range(n)]
            mode=TIME_MODE
            if preferred_mode == FRAME_MODE:
                # Find a valid regular sequence anchored at the first available
                # frame, preferring more tiles, then a wider temporal spread.
                # A single measured frame is always a safe last resort.
                picked=[first]; step=1
                for count in range(n,1,-1):
                    for end in reversed(ids):
                        span=end-first
                        if span<=0 or span%(count-1): continue
                        candidate_step=span//(count-1)
                        candidate=[first+i*candidate_step for i in range(count)]
                        if all(i in lookup for i in candidate):
                            picked=candidate; step=candidate_step; break
                    if len(picked)>1: break
                mode=FRAME_MODE
    else:
        first=minimum; step=1; picked=[]; mode=FRAME_MODE
    if not isinstance(reference,int) or reference<0 or reference>maximum:
        reference=first
    count=max(1,len(picked)); rows,cols=(2,3) if count==6 else ((2,2) if count==4 else (1,count))
    targets=''
    if fps and picked:
        rate=recording_rate(fps)
        targets=', '.join(decimal_time(Fraction(i-reference)*unit_scale(unit)/rate) for i in picked)
    # Without a known rate, a one-frame default can still be selected explicitly.
    if not fps and mode==TIME_MODE and preferred_mode is None:
        mode=FRAME_MODE; rows=cols=1; step=1
    if preferred_mode is not None:
        mode=preferred_mode
    # No automatic substitution of an edited field.
    return dict(mode=mode,initial=str(first),interval=str(step),targets=targets,
                rows=str(rows),columns=str(cols),reference=str(reference),fps=fps,
                unit=unit,origin=RELATIVE), source


def apply_defaults(controls, values, roi, shape, flags, *, preserve_mode=False):
    """Called only during initialization or explicit Reset defaults."""
    for key,value in values.items():
        if preserve_mode and key == 'mode':
            continue
        controls[key].set(value)
    roi.set(f'0, {shape[0]}, 0, {shape[1]}' if shape else '')
    for flag in flags.values(): flag.set(True)


def confirm_rate(source, suggested, current, messagebox, parent):
    # Do not change a supplied FPS. Warn only when using the playback suggestion.
    if source=='file' and recording_rate(current)==recording_rate(suggested):
        return messagebox.askyesno('Confirm recording FPS',
            'Recording FPS was suggested from file playback metadata. Is this the actual acquisition FPS?',parent=parent)
    return True


def advanced_settings(body, ctk, ui_button):
    """Create a collapsed container. Expanding/collapsing never resets entries."""
    group=ctk.CTkFrame(body,fg_color='transparent')
    def toggle():
        if group.winfo_manager():
            group.pack_forget()
            button.configure(text='Advanced settings ▸')
        else:
            group.pack(fill='x',after=button,pady=(0,4))
            button.configure(text='Advanced settings ▾')
    button=ui_button(body,text='Advanced settings ▸',command=toggle)
    return group,button


def compact_video_information(total, file_fps, minimum):
    frames=f'{total} frames ({minimum}–{minimum+total-1})' if total else 'Frame count unavailable'
    if file_fps:
        frames+=f' | File FPS: {file_fps:.9g}'
        if total: frames+=f' | {total/file_fps:.9g} s playback'
    return frames
