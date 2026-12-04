"""Load the official logo independently of the working directory."""
from pathlib import Path
from PIL import Image


def load_logo(max_size: int = 100) -> tuple[Image.Image, tuple[int, int]]:
    """Return the original RGBA pixels and a proportional logical display size.

    The asset is stored relative to the package in source, installed wheels,
    and the PyInstaller bundle. Image data is loaded before closing the file.
    """
    if max_size < 1:
        raise ValueError("Logo size must be positive.")
    path = Path(__file__).resolve().parents[1] / "assets" / "logo.png"
    with Image.open(path) as source:
        image = source.convert("RGBA")
    scale = max_size / max(image.size)
    size = tuple(max(1, round(dimension * scale)) for dimension in image.size)
    return image, size


def apply_window_icon(window):
    """Use the official logo on Tk windows, without depending on cwd."""
    import sys
    import tkinter as tk
    assets = Path(__file__).resolve().parents[1] / "assets"
    if sys.platform == "win32":
        window.iconbitmap(str(assets / "dropen3.ico"))
        return
    path = assets / "logo.png"
    # Keep the Tk reference alive for the life of the window.
    window._dropen3_icon = tk.PhotoImage(master=window, file=str(path))
    window.iconphoto(True, window._dropen3_icon)


def try_window_icon(window):
    """Brand a user-facing Tk/CTk window without blocking its workflow."""
    try:
        apply_window_icon(window)
    except Exception as exc:
        print(f"Unable to set Dropen3 window icon: {exc}")


def configure_child_window(window, min_width=320, min_height=240):
    """Set the native title icon on child dialogs, including CTk on Windows.

    CTkToplevel can apply its own default Windows icon shortly after creation.
    Reassert our icon once, after its initialization callback (never in a loop).
    """
    import sys
    try_window_icon(window)
    window.resizable(True, True)
    window.minsize(min_width, min_height)
    # Manage the icon callback lifecycle.
    import tkinter as tk

    if sys.platform == 'win32' and all(
        callable(getattr(window, method, None))
        for method in ('after', 'after_cancel', 'bind')
    ):
        def cancel_icon_callback():
            pending = getattr(
                window, '_dropen3_icon_after_id', None
            )
            window._dropen3_icon_after_id = None

            if pending is not None:
                try:
                    window.after_cancel(pending)
                except (tk.TclError, RuntimeError, ValueError):
                    pass

        def on_window_destroy(event):
            if event.widget is window:
                cancel_icon_callback()

        def reapply_icon():
            window._dropen3_icon_after_id = None

            try:
                if window.winfo_exists():
                    try_window_icon(window)
            except tk.TclError:
                pass

        cancel_icon_callback()

        if not getattr(
            window, '_dropen3_icon_destroy_bound', False
        ):
            window.bind(
                '<Destroy>',
                on_window_destroy,
                add='+'
            )
            window._dropen3_icon_destroy_bound = True

        window._dropen3_icon_after_id = window.after(
            350, reapply_icon
        )
    return window



def calculate_child_geometry(parent_x, parent_y, parent_width, parent_height,
                             screen_width, screen_height, width, height,
                             *, mode='center', offset_x=0, offset_y=0,
                             margin=16):
    """Return an on-screen geometry tuple for a child of the main app.

    All coordinates are in Tk logical pixels.  Normal dialogs are centered
    over their parent; the live binary preview is deliberately smaller and
    placed to the parent's lower right. This is only window presentation.
    """
    available_w = max(1, int(screen_width) - 2 * margin)
    available_h = max(1, int(screen_height) - 2 * margin)
    width = max(1, min(int(width), available_w))
    height = max(1, min(int(height), available_h))
    if mode == 'center':
        x = int(parent_x) + (int(parent_width) - width) // 2 + offset_x
        y = int(parent_y) + (int(parent_height) - height) // 2 + offset_y
    elif mode == 'offset':
        x = int(parent_x) + offset_x
        y = int(parent_y) + offset_y
    else:
        raise ValueError(f'Unknown child placement mode: {mode}')
    x = min(max(margin, x), max(margin, int(screen_width) - width - margin))
    y = min(max(margin, y), max(margin, int(screen_height) - height - margin))
    return width, height, x, y


def position_child_window(window, parent, width, height, *, mode='center',
                          offset_x=0, offset_y=0, margin=16):
    """Place a Tk or CTk dialog relative to its owner, not screen center.

    Call this after assigning the dialog's dimensions; never change widget
    layout, measurement coordinate systems or the owner's window position.
    """
    parent = parent.winfo_toplevel() if hasattr(parent, 'winfo_toplevel') else parent
    # Non-graphical test doubles may not provide Tk geometry introspection.
    # Keep the original dimensions rather than raising during setup.
    if not all(hasattr(parent, name) for name in (
        'winfo_rootx', 'winfo_rooty', 'winfo_width', 'winfo_height',
    )) or not hasattr(window, 'winfo_screenwidth'):
        window.geometry(f'{int(width)}x{int(height)}')
        return int(width), int(height), 0, 0
    parent_x = parent.winfo_rootx()
    parent_y = parent.winfo_rooty()
    parent_w = parent.winfo_width()
    parent_h = parent.winfo_height()
    screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
    # If the parent hasn't been mapped, use the screen as a stable fallback.
    if parent_w <= 1 or parent_h <= 1:
        parent_x, parent_y, parent_w, parent_h = 0, 0, screen_w, screen_h
    w, h, x, y = calculate_child_geometry(
        parent_x, parent_y, parent_w, parent_h,
        screen_w, screen_h, width, height,
        mode=mode, offset_x=offset_x, offset_y=offset_y, margin=margin,
    )
    window.geometry(f'{w}x{h}+{x}+{y}')

    # On Windows, geometry(+x+y) may refer to the native outer frame while
    # winfo_rootx/y report the client area's top-left. The non-client border
    # is often 8 px wide (and the title bar affects Y), so simply requesting
    # the centered geometry can leave the actual content off-center.
    # Correct the measured offset *once*, after the window manager has mapped
    # the child. Never bind this to Configure or resize: users must be free
    # to drag and resize windows without being snapped back to the parent.
    if callable(getattr(window, 'after_idle', None)):
        def align_mapped_client_area():
            try:
                if not window.winfo_exists() or not window.winfo_ismapped():
                    return
                dx = x - window.winfo_rootx()
                dy = y - window.winfo_rooty()
                if dx or dy:
                    # Tk interprets negative geometry offsets relative to the
                    # opposite screen edge, not as negative absolute pixels.
                    # Keep the outer frame on screen when the parent is very
                    # close to the screen's top/left boundary.
                    corrected_x = max(0, x + dx)
                    corrected_y = max(0, y + dy)
                    window.geometry(f'{w}x{h}+{corrected_x}+{corrected_y}')
            except Exception:
                # A child can close between scheduling and the idle callback.
                return
        window.after_idle(align_mapped_client_area)

    return w, h, x, y


def place_binary_preview(window, parent):
    """Open the binary preview smaller, offset right and down from parent.

    Uses the same bounded placement helper as normal dialogs, but not the
    center mode. No HighGUI event pump, window animation or recurring move.
    """
    pw = max(400, parent.winfo_width())
    ph = max(320, parent.winfo_height())
    width = min(780, max(440, int(pw * 0.62)))
    height = min(560, max(300, int(ph * 0.62)))
    return position_child_window(
        window, parent, width, height, mode='offset',
        offset_x=min(180, max(56, int(pw * 0.18))),
        offset_y=min(120, max(48, int(ph * 0.15))),
    )

def window_logo(window, themed=False, size=32):
    """Small logo for a popup header; keep its Tk image alive on the window."""
    try:
        image, dimensions = load_logo(size)
        if themed:
            import customtkinter as ctk
            result = ctk.CTkImage(light_image=image, dark_image=image, size=dimensions)
        else:
            from PIL import ImageTk
            result = ImageTk.PhotoImage(image.resize(dimensions, Image.Resampling.LANCZOS), master=window)
        window._dropen3_header_logo = result
        return result
    except Exception as exc:
        print(f"Unable to load Dropen3 window logo: {exc}")
        return None



def branded_dialog_heading(window, title, size=26):
    """Text-only child heading; the official logo belongs to the OS title bar.

    Retaining the helper's signature avoids breaking existing dialog callers.
    ``size`` is reserved for compatibility with previous releases.
    """
    import customtkinter as ctk
    from .appearance import font

    row = ctk.CTkFrame(window, fg_color='transparent')
    row.pack(padx=16, pady=(15, 7), anchor='center')
    ctk.CTkLabel(row, text=title, font=font('panel_title', bold=True)).pack(side='left')
    return row


def brand_plot_windows(pyplot, owner=None):
    """Brand figure windows and initially center them over the application.

    Only move a figure once, when first shown. Subsequent styling calls must
    not disrupt users who have already dragged a plot elsewhere. No changes
    are made to the figure pixels, exported plots or scientific calculations.
    """
    from matplotlib._pylab_helpers import Gcf
    for manager in Gcf.get_all_fig_managers():
        window = getattr(manager, 'window', None)
        if window is None:
            continue
        if hasattr(window, 'iconphoto'):
            try_window_icon(window)
        elif hasattr(window, 'setWindowIcon'):
            try:
                from matplotlib.backends.qt_compat import QtGui
                window.setWindowIcon(QtGui.QIcon(str(Path(__file__).resolve().parents[1] / 'assets' / 'dropen3.ico')))
            except Exception as exc:
                print(f"Unable to set Dropen3 plot icon: {exc}")
        if owner is None or getattr(manager, '_dropen3_parent_positioned', False):
            continue
        # Position after the backend has settled the figure's initial size.
        # For TkAgg the actual placement is deferred to the next idle tick.
        if hasattr(window, 'after_idle'):
            def locate_tk(child=window, parent=owner):
                try:
                    # Center the *mapped* figure size, not its requested size.
                    # A backend may report a larger requested size than the
                    # window's actual dimensions (especially with DPI scaling).
                    width = child.winfo_width()
                    height = child.winfo_height()
                    if width <= 1:
                        width = child.winfo_reqwidth()
                    if height <= 1:
                        height = child.winfo_reqheight()
                    position_child_window(child, parent, width, height)
                except (AttributeError, RuntimeError, ValueError):
                    pass  # The figure or owner was closed before being shown.
                except Exception as exc:
                    print(f"Unable to position Dropen3 plot: {exc}")
            window.after_idle(locate_tk)
            manager._dropen3_parent_positioned = True
        elif hasattr(window, 'move') and hasattr(window, 'width'):
            try:
                pw = owner.winfo_width()
                ph = owner.winfo_height()
                sw, sh = owner.winfo_screenwidth(), owner.winfo_screenheight()
                _, _, x, y = calculate_child_geometry(
                    owner.winfo_rootx(), owner.winfo_rooty(), pw, ph,
                    sw, sh, window.width(), window.height(),
                )
                window.move(x, y)
                manager._dropen3_parent_positioned = True
            except Exception:
                pass  # A backend that does not expose compatible window coords.


from functools import lru_cache


@lru_cache(maxsize=6)
def _banner_logo(size):
    """Cache a display-sized composite, preserving the original asset."""
    import numpy as np
    image, dimensions = load_logo(size)
    image = image.resize(dimensions, Image.Resampling.LANCZOS)
    background = Image.new('RGBA', dimensions, (25, 25, 23, 255))
    background.alpha_composite(image)
    return np.asarray(background.convert('RGB'))[:, :, ::-1].copy()


def draw_logo_band(band):
    """Paint only reserved UI space, never the decoded image or scientific mask."""
    import cv2
    band[:] = (23, 25, 25)
    h, w = band.shape[:2]
    if h < 12 or w < 24:
        return
    try:
        logo = _banner_logo(min(36, h - 6, w - 12))
        y = (h - logo.shape[0]) // 2
        band[y:y+logo.shape[0], 6:6+logo.shape[1]] = logo
        x = logo.shape[1] + 13
    except (OSError, ValueError):
        x = 6
    cv2.putText(band, 'Dropen3', (x, (h+12)//2), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (230, 230, 230), 1, cv2.LINE_AA)


@lru_cache(maxsize=1)
def _windows_icon_handle():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    load = user32.LoadImageW
    load.argtypes = (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT)
    load.restype = wintypes.HANDLE
    # One reusable icon for the lifetime of this process, not one per frame.
    return load(None, str(Path(__file__).resolve().parents[1] / 'assets' / 'dropen3.ico'), 1, 0, 0, 0x10 | 0x40)


def apply_highgui_icon(name):
    """Best-effort Win32 HighGUI title-bar icon; visual logo works on all backends."""
    import sys
    if sys.platform != 'win32':
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        find = user32.FindWindowW
        find.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
        find.restype = wintypes.HWND
        hwnd = find(None, name)
        icon = _windows_icon_handle()
        if not hwnd or not icon:
            return False
        # Never set an icon on an unrelated process with the same title.
        import os
        pid = wintypes.DWORD()
        owner = user32.GetWindowThreadProcessId
        owner.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        owner.restype = wintypes.DWORD
        owner(hwnd, ctypes.byref(pid))
        if pid.value != os.getpid():
            return False
        send = user32.SendMessageW
        send.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        send.restype = ctypes.c_ssize_t
        send(hwnd, 0x0080, 0, icon)
        send(hwnd, 0x0080, 1, icon)
        return True
    except (OSError, AttributeError, TypeError, ValueError):
        return False


def create_highgui_window(name, *, autosize=False):
    """Create a HighGUI window without the native Qt toolbar."""
    import cv2

    sizing = cv2.WINDOW_AUTOSIZE if autosize else cv2.WINDOW_NORMAL
    cv2.namedWindow(name, sizing | cv2.WINDOW_GUI_NORMAL)


def show_branded_preview(name, image):
    """Display an unaltered diagnostic image in a native, resizable child window.

    Kept under the original API name for compatibility with the workflow code.
    The Windows title bar can have the app icon, but no embedded logo, header,
    or extra pixels are added to the binary mask.
    """
    import cv2
    if image is None or not image.size:
        return
    create_highgui_window(name, autosize=True)
    cv2.imshow(name, image)
