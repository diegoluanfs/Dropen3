"""Frozen application entry point. No scientific algorithms are changed here."""
from __future__ import annotations
import os
from pathlib import Path
import sys
import traceback


def probe():
    """Staged smoke check, not a scientific validation or a complete codec test."""
    import cv2
    import numpy as np
    import scipy
    import pandas
    import matplotlib
    import PIL
    import customtkinter as ctk
    from dropen3.application import Dropen3App
    from dropen3.ui.branding import load_logo, apply_window_icon
    print('Loaded scientific and GUI dependencies.', flush=True)
    sample = np.zeros((16, 16, 3), dtype=np.uint8)
    ok, buf = cv2.imencode('.png', sample)
    if not ok or not np.array_equal(cv2.imdecode(buf, cv2.IMREAD_COLOR), sample):
        raise RuntimeError('OpenCV PNG round-trip failed')
    root = ctk.CTk()
    try:
        root.withdraw()
        apply_window_icon(root)
        logo, logo_size = load_logo()
        logo_image = ctk.CTkImage(light_image=logo, dark_image=logo, size=logo_size)
        ctk.CTkLabel(root, image=logo_image, text="").pack()
        root.update_idletasks()
    finally:
        root.destroy()
    print('Basic OpenCV and Tk smoke checks passed.', flush=True)


def run():
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Dropen3' / 'logs'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'application.log').open('a', encoding='utf-8', buffering=1) as log:
        previous = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log
        try:
            if '--preflight-probe' in sys.argv[1:]:
                probe()
            else:
                from dropen3.application import main
                main()
            return 0
        except Exception:
            traceback.print_exc(file=log)
            return 71
        finally:
            sys.stdout, sys.stderr = previous


if __name__ == '__main__':
    raise SystemExit(run())
