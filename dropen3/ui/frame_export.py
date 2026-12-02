"""Native-resolution frame export, independent of preview decorations or zoom.

The Windows clipboard uses CF_DIB (bottom-up, padded 24-bit BGR), so a user
can paste the actual frame directly into image editors and Office applications.
"""
from __future__ import annotations

import ctypes
import re
import struct
import sys
from pathlib import Path

import cv2
import numpy as np


def _bgr_frame(frame):
    if frame is None or not getattr(frame, 'size', 0):
        raise ValueError('There is no frame to export.')
    if frame.ndim == 2:
        return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    if frame.ndim == 3 and frame.shape[2] == 3:
        return np.ascontiguousarray(frame)
    if frame.ndim == 3 and frame.shape[2] == 4:
        return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
    raise ValueError('Unsupported frame format.')


def save_frame(frame, owner=None, name='frame'):
    """Ask for a path, then encode the original frame; None means cancelled."""
    from tkinter import filedialog

    path = filedialog.asksaveasfilename(
        parent=owner if hasattr(owner, 'tk') else None,
        title='Save Current Frame',
        initialfile=f'{re.sub(r"[^A-Za-z0-9._-]", "_", name)}.png' ,
        defaultextension='.png',
        filetypes=[('PNG image', '*.png'), ('JPEG image', '*.jpg'), ('Bitmap image', '*.bmp')],
    )
    if not path:
        return None
    suffix = Path(path).suffix.lower()
    if suffix not in {'.png', '.jpg', '.jpeg', '.bmp'}:
        raise ValueError('Select PNG, JPEG or BMP format.')
    image = _bgr_frame(frame)
    ok, encoded = cv2.imencode(suffix, image)
    if not ok:
        raise OSError('Frame encoding failed.')
    # np.tofile handles paths with Unicode characters on Windows reliably.
    encoded.tofile(path)
    return str(path)


def frame_as_dib(frame):
    """Create a Windows CF_DIB byte buffer for the original scientific frame."""
    image = _bgr_frame(frame)
    height, width = image.shape[:2]
    stride = (width * 3 + 3) & ~3
    rows = []
    for row in image[::-1]:
        raw = row.tobytes()
        rows.append(raw + b'\x00' * (stride - width * 3))
    pixels = b''.join(rows)
    header = struct.pack('<IiiHHIIiiII', 40, width, height, 1, 24, 0,
                         len(pixels), 0, 0, 0, 0)
    return header + pixels


def copy_frame_to_clipboard(frame):
    """Copy native frame pixels as an image to the Windows system clipboard."""
    if sys.platform != 'win32':
        raise RuntimeError('Image clipboard export is available on Windows.')
    import ctypes.wintypes as wintypes
    payload = frame_as_dib(frame)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    user = ctypes.WinDLL('user32', use_last_error=True)
    kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalUnlock.restype = wintypes.BOOL
    kernel.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalFree.restype = wintypes.HGLOBAL
    user.OpenClipboard.argtypes = [wintypes.HWND]
    user.OpenClipboard.restype = wintypes.BOOL
    user.EmptyClipboard.restype = wintypes.BOOL
    user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user.SetClipboardData.restype = wintypes.HANDLE
    user.CloseClipboard.restype = wintypes.BOOL

    hmem = kernel.GlobalAlloc(0x0002, len(payload))  # GMEM_MOVEABLE
    if not hmem:
        raise OSError('Unable to allocate clipboard memory.')
    handed_over = False
    try:
        address = kernel.GlobalLock(hmem)
        if not address:
            raise OSError('Unable to lock clipboard memory.')
        try:
            ctypes.memmove(address, payload, len(payload))
        finally:
            kernel.GlobalUnlock(hmem)
        if not user.OpenClipboard(None):
            raise OSError('Clipboard is busy. Close other clipboard applications and try again.')
        try:
            if not user.EmptyClipboard():
                raise OSError('Unable to empty the clipboard.')
            if not user.SetClipboardData(8, hmem):  # CF_DIB
                raise OSError('Unable to copy the frame to the clipboard.')
            handed_over = True
        finally:
            user.CloseClipboard()
    finally:
        if not handed_over:
            kernel.GlobalFree(hmem)
    return True
