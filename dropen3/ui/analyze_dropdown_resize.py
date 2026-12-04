"""Responsive inline Analyze menu. All sizing is confined to its own panel."""
import math
import tkinter as tk
from tkinter import font as tkfont


def clamp_geometry(x, y, width, height, parent_width, parent_height):
    margin = 6
    width = min(max(1, int(width)), max(1, int(parent_width) - 2 * margin))
    height = min(max(1, int(height)), max(1, int(parent_height) - 2 * margin))
    x = max(0, min(int(x), int(parent_width) - width - margin))
    y = max(0, min(int(y), int(parent_height) - height - margin))
    return x, y, width, height


def _walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from _walk(child)


def _scale(widget):
    getter = getattr(widget, '_get_widget_scaling', None)
    return max(0.1, float(getter())) if callable(getter) else 1.0


def _stretch(widget, vertical=False):
    """Keep existing geometry manager, ordering and padding."""
    manager = widget.winfo_manager()
    if manager == 'pack':
        fill = widget.pack_info().get('fill', 'none')
        widget.pack_configure(fill='both' if vertical or fill in ('both', 'y') else 'x', **({'expand': True} if vertical else {}))
    elif manager == 'grid':
        info = widget.grid_info()
        sticky = 'nsew' if vertical else ''.join(c for c in 'nsew' if c in str(info.get('sticky', '')) or c in 'ew')
        widget.grid_configure(sticky=sticky)
        parent = widget.master
        for col in range(int(info['column']), int(info['column']) + int(info.get('columnspan', 1))):
            parent.grid_columnconfigure(col, weight=1)
        if vertical:
            for row in range(int(info['row']), int(info['row']) + int(info.get('rowspan', 1))):
                parent.grid_rowconfigure(row, weight=1)


def _fit_button(button):
    label = getattr(button, '_text_label', None)
    if label is None or button.winfo_width() <= 1:
        return
    scale = _scale(button)
    reserve = math.ceil(44 * scale)
    image = getattr(button, '_image_label', None)
    if image is not None and image.winfo_manager():
        if button.cget('compound') in ('left', 'right'):
            reserve += image.winfo_reqwidth()
    wrap = max(1, button.winfo_width() - reserve)
    if label.winfo_pixels(str(label.cget('wraplength'))) != wrap:
        label.configure(wraplength=wrap, justify='left')
    base = button._dropen3_analyze_base_height
    height = max(base, math.ceil(label.winfo_reqheight() / scale) + 12)
    if int(button.cget('height')) != height:
        button.configure(height=height)


def _prepare_contents(panel):
    longest = 0
    for widget in list(_walk(panel)):
        # A vertical CTkScrollableFrame lives inside a Canvas; its outer
        # CTkFrame, not the embedded frame, owns the pack/grid geometry.
        outer = getattr(widget, '_parent_frame', None)
        canvas = getattr(widget, '_parent_canvas', None)
        if outer is not None and canvas is not None:
            if getattr(widget, '_orientation', 'vertical') == 'vertical':
                _stretch(outer, vertical=True)
        label = getattr(widget, '_text_label', None)
        if label is None or not isinstance(label, tk.Label):
            continue
        if not callable(getattr(widget, '_get_widget_scaling', None)):
            continue
        # CTkButton (not CTkOptionMenu/CTkComboBox): those do not expose compound.
        try:
            widget.cget('compound')
            text = str(widget.cget('text'))
            base = int(widget.cget('height'))
        except (ValueError, TypeError, tk.TclError, AttributeError):
            continue
        font = tkfont.Font(root=panel, font=label.cget('font'))
        longest = max(longest, max((font.measure(line) for line in text.splitlines()), default=0))
        _stretch(widget)
        # Category/group frames may themselves have a fixed requested width.
        # Expand them horizontally without changing their vertical ordering.
        ancestor = widget.master
        while ancestor is not panel and ancestor is not None:
            if isinstance(ancestor, tk.Frame) and not hasattr(ancestor, '_parent_canvas'):
                _stretch(ancestor)
            ancestor = getattr(ancestor, 'master', None)
        if not hasattr(widget, '_dropen3_analyze_base_height'):
            widget._dropen3_analyze_base_height = base
            # Bind to the CTkButton frame itself, not only its internal canvas.
            tk.Misc.bind(widget, '<Configure>', lambda e, b=widget: _fit_button(b), add='+')
        _fit_button(widget)
    return longest


def _install_grip(host, panel):
    grip = getattr(panel, '_dropen3_resize_grip', None)
    if grip is not None and grip.winfo_exists():
        grip.lift()
        return
    bg = '#64748b'
    try:
        color = panel._apply_appearance_mode(panel.cget('fg_color'))
        if color != 'transparent':
            bg = color
    except (AttributeError, ValueError, tk.TclError):
        pass
    grip = tk.Label(panel, text='\u25e2', bg=bg, fg='#8493a8', bd=0, highlightthickness=0)
    try:
        grip.configure(cursor='size_nw_se')
    except tk.TclError:
        grip.configure(cursor='bottom_right_corner')
    panel._dropen3_resize_grip = grip
    state = {}

    def start(event):
        scale = _scale(panel)
        state.update(x=event.x_root, y=event.y_root,
                     width=panel.winfo_width() / scale,
                     height=panel.winfo_height() / scale)
        return 'break'

    def drag(event):
        if state:
            scale = _scale(panel)
            panel._dropen3_manual_size = (
                max(260, round(state['width'] + (event.x_root - state['x']) / scale)),
                max(180, round(state['height'] + (event.y_root - state['y']) / scale)),
            )
            host._position_analyze_dropdown()
        return 'break'

    def reset(event):
        panel._dropen3_manual_size = None
        host._position_analyze_dropdown()
        return 'break'

    grip.bind('<ButtonPress-1>', start)
    grip.bind('<B1-Motion>', drag)
    grip.bind('<ButtonRelease-1>', lambda event: state.clear() or 'break')
    grip.bind('<Double-Button-1>', reset)
    size = max(16, round(20 * _scale(panel)))
    grip.place(relx=1, rely=1, anchor='se', width=size, height=size)
    grip.lift()


def responsive_analyze_geometry(host, panel, x, y, width, height):
    """Return logical geometry; test doubles keep the original behavior."""
    if not isinstance(panel, tk.Misc):
        return x, y, width, height
    scale = _scale(panel)
    parent = host.view_container
    parent_width = int(parent.winfo_width() / scale)
    parent_height = int(parent.winfo_height() / scale)
    if min(parent_width, parent_height) <= 1:
        return x, y, width, height
    # The panel owns its explicit requested geometry, not its descendants.
    panel.pack_propagate(False)
    panel.grid_propagate(False)
    longest = _prepare_contents(panel)
    manual = getattr(panel, '_dropen3_manual_size', None)
    if manual is None:
        width = max(int(width), 480, math.ceil(longest / scale) + 116)
    else:
        width, height = manual
    _install_grip(host, panel)
    return clamp_geometry(x, y, width, height, parent_width, parent_height)
