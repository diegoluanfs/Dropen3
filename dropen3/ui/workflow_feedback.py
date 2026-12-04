"""Temporary, non-blocking guidance and explicit user reset confirmation."""
import tkinter as tk

GROUPS = frozenset(('Static Angle', 'Hysteresis', 'Drop Impact'))
METHODS = frozenset(('Tangent method', 'Polynomial Fit', 'Three points',
                     'Weighted Least Squares', 'WLS (Pre-deposited Drop)',
                     'Envelope-Diameter Method', 'Interfacial Baseline Method',
                     'Spray & Secondary Droplets'))
ACCENT = ('#946200', '#efc270')  # Light / dark mode; temporary border only.
INTERVAL_MS = 450


def _live(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


def _targets(menu):
    groups, methods = [], []
    for button in menu.winfo_children():
        try:
            label = button.cget('text')
            if button.cget('state') == 'disabled' or not button.winfo_ismapped():
                continue
            if label not in GROUPS | METHODS:
                continue
            original = {k: button.cget(k) for k in ('border_color', 'border_width')}
        except (AttributeError, ValueError, KeyError, tk.TclError):
            continue
        (groups if label in GROUPS else methods).append((button, original))
    return groups or methods


def cancel_method_hint(owner, *, restore=True):
    session = getattr(owner, '_method_hint_session', None)
    if session is None:
        return
    owner._method_hint_session = None
    menu, items, pending = session
    if pending is not None:
        try:
            menu.after_cancel(pending)
        except tk.TclError:
            pass
    if restore:
        for button, original in items:
            if _live(button):
                try:
                    button.configure(**original)
                except tk.TclError:
                    pass


def pulse_analysis_methods(owner):
    """Pulse the visible method choices; never rebuild or navigate the sidebar."""
    cancel_method_hint(owner)
    menu = getattr(owner, 'menu_container', None)
    if menu is None or not _live(menu):
        return
    items = _targets(menu)
    if not items:
        return
    # Tk's native Destroy binding cancels the pending after before its command
    # is removed. CTk's bind override is intended for pointer events only.
    if isinstance(menu, tk.Misc) and not getattr(menu, '_method_hint_bound', False):
        def on_destroy(event):
            if event.widget is menu:
                cancel_method_hint(owner, restore=False)
        tk.Misc.bind(menu, '<Destroy>', on_destroy, add='+')
        menu._method_hint_bound = True
    session = [menu, items, None]
    owner._method_hint_session = session

    def tick(step):
        if getattr(owner, '_method_hint_session', None) is not session:
            return
        session[2] = None
        if not _live(menu) or not any(_live(b) for b, _ in items):
            cancel_method_hint(owner, restore=False)
            return
        if step >= 6:
            cancel_method_hint(owner)
            return
        for button, original in items:
            if _live(button):
                try:
                    if step % 2 == 0 and button.cget('state') != 'disabled':
                        button.configure(border_color=ACCENT, border_width=max(2, int(original['border_width'])))
                    else:
                        button.configure(**original)
                except tk.TclError:
                    pass
        try:
            session[2] = menu.after(INTERVAL_MS, lambda: tick(step + 1))
        except tk.TclError:
            cancel_method_hint(owner)
    tick(0)


def confirm_reset(owner, dialogs, action):
    """Only the explicit UI command is guarded; internal reset calls are untouched."""
    if getattr(owner, '_workspace_reset_prompt_open', False):
        return False
    owner._workspace_reset_prompt_open = True
    try:
        if dialogs.askyesno(
            'Reset Workspace',
            'Reset the current workspace?\n\n'
            'Loaded media, unsaved measurements and analysis progress will be cleared. '
            'Files already saved to disk will not be deleted.\n\n'
            'This action cannot be undone.',
            parent=owner, default='no', icon='warning',
        ) is not True:
            return False
        cancel_method_hint(owner)
        action()
        return True
    finally:
        owner._workspace_reset_prompt_open = False
