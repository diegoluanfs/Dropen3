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
        window.iconbitmap(default=str(assets / "dropen3.ico"))
        return
    path = assets / "logo.png"
    # Keep the Tk reference alive for the life of the window.
    window._dropen3_icon = tk.PhotoImage(master=window, file=str(path))
    window.iconphoto(True, window._dropen3_icon)
