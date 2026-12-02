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
    if sys.platform == 'win32' and callable(getattr(window, 'after', None)):
        def reapply_icon():
            try:
                if window.winfo_exists():
                    try_window_icon(window)
            except Exception:
                # Window may have been closed before the scheduled callback.
                pass
        window.after(350, reapply_icon)
    return window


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


def brand_plot_windows(pyplot):
    """Brand GUI figure managers, never the figure or exported plot pixels."""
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


def show_branded_preview(name, image):
    """Display an unaltered diagnostic image in a native, resizable child window.

    Kept under the original API name for compatibility with the workflow code.
    The Windows title bar can have the app icon, but no embedded logo, header,
    or extra pixels are added to the binary mask.
    """
    import cv2
    if image is None or not image.size:
        return
    cv2.imshow(name, image)
