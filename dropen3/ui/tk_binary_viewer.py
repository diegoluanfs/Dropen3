"""Tk-native live binary preview with no OpenCV HighGUI event loop.

HighGUI's Win32 message pump (waitKeyEx / waitKey) can re-enter Tk events while
moving or resizing windows, causing a fatal CPython GIL error. The continuous
preview therefore lives entirely in the application's Tk event loop.

This module is presentation-only. Frames in history are immutable copies;
zoom/pan/export never modify the masks or affect scientific measurements.
The interactive HighGUI FramePicker for *manual setup* remains separate.
"""
from __future__ import annotations

from collections import deque
import tkinter as tk
from tkinter import messagebox

import cv2
import numpy as np
from PIL import Image, ImageTk

from .branding import configure_child_window, place_binary_preview
from .frame_export import copy_frame_to_clipboard, save_frame
from .view_geometry import ZOOM_STEP, next_zoom, render_pixels, viewport_transform
from .selection_toolbar import (
    toolbar_layout, draw_toolbar, draw_frame_slider, BAR_BACKGROUND, BUTTON_BACKGROUND,
)

MAX_HISTORY_BYTES = 64 * 1024 * 1024

# Match the Config WLS: Frame menu pixel-for-pixel. The toolbar and frame
# slider use its own shared OpenCV *drawing functions* rendered on Tk canvases.
# No HighGUI window or native event pump is involved in live analysis.
def _rgb_hex(bgr):
    return '#%02x%02x%02x' % (bgr[2], bgr[1], bgr[0])

PANEL_BG = _rgb_hex(BAR_BACKGROUND)
BUTTON_BG = _rgb_hex(BUTTON_BACKGROUND)
CANVAS_BG = '#171919'
SLIDER_HEIGHT = 48
BINARY_MENU = (
    ('previous', 'Previous'), ('next', 'Next'),
    ('zoom_in', 'Zoom +'), ('zoom_out', 'Zoom -'),
    ('fit', 'Fit'), ('save', 'Save Frame'), ('copy', 'Copy Frame'),
    ('live', 'Live'), ('close', 'Close'),
)


class TkBinaryViewer:
    """Resizable binary window, controlled solely by the Tk main thread."""

    def __init__(self, owner, name, first_frame):
        self.owner = owner
        self.name = name
        self.closed = False
        self.history = deque(maxlen=max(2, min(120, MAX_HISTORY_BYTES // max(1, first_frame.nbytes))))
        self.index = 0
        self.frame_ids = deque(maxlen=self.history.maxlen)
        self._incoming_frame_id = None
        self.total_frames = 0  # Full source video, not the bounded binary-mask cache.
        self.follow_latest = True
        self.last_frame_object = None
        self.zoom = 1.0
        self.pan = (0.5, 0.5)
        self.transform = None
        self._photo = None
        self._pending_render = None
        self._pan_anchor = None
        self.toolbar_buttons = ()
        self._toolbar_photo = None
        self._slider_photo = None
        self._slider_dragging = False

        self.window = tk.Toplevel(owner)
        self.window.title(name)
        # This is a live preview, not a manual selection dialog. Keep only the
        # toolbar at the top, binary image in the middle and frame slider below.
        configure_child_window(self.window, min_width=380, min_height=380)
        self.window.protocol('WM_DELETE_WINDOW', self.close_by_user)
        # The live binary window is the deliberate exception: smaller and
        # offset horizontally and vertically instead of centered over parent.
        place_binary_preview(self.window, owner)

        self.window.configure(bg=PANEL_BG)
        # Fixed ordering: menu (top), image (resizable), frame slider (bottom).
        # Only the WLS *selection* dialog displays the instructional banner.
        self.window.grid_columnconfigure(0, weight=1)
        self.window.grid_rowconfigure(1, weight=1)
        self.toolbar = tk.Canvas(self.window, bg=PANEL_BG, highlightthickness=0, bd=0,
                                 height=toolbar_layout(440, 0, BINARY_MENU)[1], width=1)
        self.toolbar.grid(row=0, column=0, sticky='ew')
        self.toolbar.bind('<Configure>', self._on_menu_resize)
        self.toolbar.bind('<Button-1>', self._on_toolbar_click)

        self.canvas = tk.Canvas(self.window, background=CANVAS_BG, highlightthickness=0,
                                borderwidth=0, width=1, height=1)
        self.canvas.grid(row=1, column=0, sticky='nsew', padx=6)
        self._canvas_item = self.canvas.create_image(0, 0, anchor='nw')
        self.canvas.bind('<Configure>', self._on_configure)
        self.canvas.bind('<MouseWheel>', self._on_wheel)
        self.canvas.bind('<Button-4>', lambda event: self._wheel_direction(1, event.x, event.y))
        self.canvas.bind('<Button-5>', lambda event: self._wheel_direction(-1, event.x, event.y))
        self.canvas.bind('<ButtonPress-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_pan)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)

        # Same frame-seek footer used by Config WLS: Frame; the cursor and
        # counter are painted outside the scientific binary-mask pixels.
        self.status_var = tk.StringVar(master=self.window, value='Live')
        self.counter_var = tk.StringVar(master=self.window, value='Frame: 0 / 0')
        self.slider = tk.Canvas(self.window, height=SLIDER_HEIGHT, width=1, bg=PANEL_BG,
                                highlightthickness=0, bd=0)
        self.slider.grid(row=2, column=0, sticky='ew')
        self.slider.bind('<ButtonPress-1>', self._on_slider_press)
        self.slider.bind('<B1-Motion>', self._on_slider_drag)
        self.slider.bind('<ButtonRelease-1>', self._on_slider_release)
        self.slider.bind('<Configure>', self._on_menu_resize)
        # The image lives in the only stretchable row of the three-row grid.

        # Bind shortcuts only to this window; avoid modifying the parent app.
        for sequence, command in (
            ('<Left>', lambda: self.step(-1)), ('<Right>', lambda: self.step(1)),
            ('<a>', lambda: self.step(-1)), ('<d>', lambda: self.step(1)),
            ('<f>', self.fit),
            ('<Control-c>', self.copy), ('<Escape>', self.close_by_user),
        ):
            self.window.bind(sequence, lambda _event, action=command: action())
        self.window.update_idletasks()
        self._draw_selector_chrome()

    def _on_menu_resize(self, _event):
        self._schedule_render()

    def _paint_bgr_canvas(self, widget, pixels, image_attr):
        photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB)),
                                    master=self.window)
        setattr(self, image_attr, photo)
        widget.delete('all')
        widget.create_image(0, 0, image=photo, anchor='nw')

    def _draw_selector_chrome(self):
        if not self.is_open():
            return
        width = max(1, self.toolbar.winfo_width())
        if width < 50:
            return
        # Reuse only the toolbar painter/buttons from Config WLS: Frame.
        # No instructional banner in the binary preview; no HighGUI event pump.
        self.toolbar_buttons, th = toolbar_layout(width, 0, BINARY_MENU)
        if int(self.toolbar.cget('height')) != th:
            self.toolbar.configure(height=th)
        strip = np.zeros((th, width, 3), dtype=np.uint8)
        draw_toolbar(strip, 0, th, self.toolbar_buttons, self._toolbar_enabled)
        self._paint_bgr_canvas(self.toolbar, strip, '_toolbar_photo')

        footer_width = max(50, self.slider.winfo_width())
        footer = np.zeros((SLIDER_HEIGHT, footer_width, 3), dtype=np.uint8)
        draw_frame_slider(footer, top=0, frame_index=self._display_video_index(),
                          total_frames=self._display_video_count())
        self._paint_bgr_canvas(self.slider, footer, '_slider_photo')

    def _toolbar_enabled(self, action):
        if action == 'previous':
            return self.index > 0
        if action == 'next':
            return self.index < len(self.history) - 1
        if action == 'zoom_in':
            return self.zoom < 32.0
        if action == 'zoom_out':
            return self.zoom > 1.0
        if action == 'live':
            return bool(self.history)
        if action in ('save', 'copy'):
            return bool(self.history)
        return True

    def _on_toolbar_click(self, event):
        if not self.is_open():
            return
        commands = {
            'previous': lambda: self.step(-1),
            'next': lambda: self.step(1),
            'zoom_in': lambda: self.change_zoom(ZOOM_STEP),
            'zoom_out': lambda: self.change_zoom(1 / ZOOM_STEP),
            'fit': self.fit,
            'save': self.save,
            'copy': self.copy,
            'live': self.go_live,
            'close': self.close_by_user,
        }
        for action, _label, x1, y1, x2, y2 in self.toolbar_buttons:
            if x1 <= event.x < x2 and y1 <= event.y < y2 and self._toolbar_enabled(action):
                commands[action]()
                return

    def _seek_from_event(self, event):
        if not self.history:
            return
        width = max(50, self.slider.winfo_width())
        left, right = 20, width - 21
        ratio = max(0.0, min(1.0, (event.x - left) / max(1, right - left)))
        # The ruler spans the *whole* video. Only masks already produced by the
        # scientific loop can be inspected; choose the closest cached frame
        # without seeking or rerunning the scientific decoder.
        requested = round(ratio * max(0, self._display_video_count() - 1))
        nearest = min(range(len(self.history)),
                      key=lambda i: (abs(self._video_index_at(i) - requested), i))
        self._select_index(nearest)

    def _on_slider_press(self, event):
        self._slider_dragging = True
        self._seek_from_event(event)

    def _on_slider_drag(self, event):
        if self._slider_dragging:
            self._seek_from_event(event)

    def _on_slider_release(self, event):
        if self._slider_dragging:
            self._seek_from_event(event)
            self._slider_dragging = False

    def is_open(self):
        if self.closed:
            return False
        try:
            return bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    def set_frame_index(self, frame_index):
        """Accept the decoded frame's one-based OpenCV next-read position."""
        self._incoming_frame_id = frame_index

    def set_total_frames(self, total_frames):
        """Use the video's full frame count, independent of the mask cache."""
        try:
            count = int(total_frames)
        except (TypeError, ValueError, OverflowError):
            return
        if count > 0:
            self.total_frames = count

    def _video_index_at(self, history_index):
        """Get a zero-based *source video* index from the cached mask metadata."""
        frame_ids = getattr(self, 'frame_ids', ())
        if history_index < len(frame_ids):
            frame_id = frame_ids[history_index]
            try:
                if frame_id is not None and int(frame_id) >= 1:
                    return int(frame_id) - 1
            except (TypeError, ValueError, OverflowError):
                pass
        return history_index

    def _display_video_index(self):
        return self._video_index_at(self.index)

    def _display_video_count(self):
        # A capture can report 0 when metadata is unavailable; in that case
        # retain meaningful frame positions without pretending the cache is
        # the full video. Normal files use CAP_PROP_FRAME_COUNT.
        last = max((self._video_index_at(i) for i in range(len(self.history))),
                   default=0)
        return max(1, getattr(self, 'total_frames', 0), last + 1)

    def show(self, image):
        if not self.is_open() or image is None or not getattr(image, 'size', 0):
            return
        # Pause polls may redisplay a copy of the same decoded frame. Do not
        # add it as a new history position and make Previous/Next misleading.
        repeated_frame = (self._incoming_frame_id is not None and self.frame_ids
                          and self.frame_ids[-1] == self._incoming_frame_id)
        new_frame_id = (self._incoming_frame_id is not None and
                        (not self.frame_ids or self.frame_ids[-1] != self._incoming_frame_id))
        if (image is not self.last_frame_object or new_frame_id) and not repeated_frame:
            self.last_frame_object = image
            was_full = len(self.history) == self.history.maxlen
            self.history.append(image.copy())
            self.frame_ids.append(self._incoming_frame_id)
            if self.follow_latest:
                self.index = len(self.history) - 1
            elif was_full:
                self.index = max(0, self.index - 1)
        self._schedule_render()

    def _schedule_render(self):
        if not self.is_open() or self._pending_render is not None:
            return
        # Coalesce frame and resize events to about 60 Hz without idle starvation.
        self._pending_render = self.window.after(15, self._render)

    def _render(self):
        self._pending_render = None
        if not self.is_open() or not self.history:
            return
        image = self.history[self.index]
        height, width = image.shape[:2]
        display_width = max(1, self.canvas.winfo_width())
        display_height = max(1, self.canvas.winfo_height())
        self.transform, self.pan = viewport_transform(
            width, height, display_width, display_height, self.zoom, self.pan,
        )
        pixels = render_pixels(image, self.transform)
        if pixels.ndim == 2:
            pil = Image.fromarray(pixels, 'L')
        elif pixels.shape[2] == 3:
            pil = Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB))
        else:
            pil = Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGRA2RGBA))
        self._photo = ImageTk.PhotoImage(pil, master=self.window)
        dx, dy, _, _ = self.transform.display
        self.canvas.coords(self._canvas_item, dx, dy)
        self.canvas.itemconfigure(self._canvas_item, image=self._photo)
        self.status_var.set('Live' if self.follow_latest else 'History')
        self.counter_var.set(f'Frame {self._display_video_index() + 1} / {self._display_video_count()}')
        self._draw_selector_chrome()

    def _on_configure(self, _event):
        self._schedule_render()

    def _select_index(self, index):
        if not self.history or not self.is_open():
            return
        self.index = max(0, min(len(self.history) - 1, index))
        self.follow_latest = self.index == len(self.history) - 1
        if self.follow_latest:
            restore = getattr(self.owner, '_restore_binary_live_preview', None)
            if callable(restore):
                restore()
        else:
            seek = getattr(self.owner, '_inspect_binary_frame', None)
            frame_id = self.frame_ids[self.index] if self.index < len(self.frame_ids) else None
            if callable(seek) and frame_id is not None and seek(frame_id) is False:
                # Do not leave an old binary frame beside a newer main preview
                # if an independent decoder cannot read the requested frame.
                self.index = len(self.history) - 1
                self.follow_latest = True
                restore = getattr(self.owner, '_restore_binary_live_preview', None)
                if callable(restore):
                    restore()
        self._schedule_render()

    def step(self, direction):
        self._select_index(self.index + direction)

    def go_live(self):
        if self.history:
            self._select_index(len(self.history) - 1)

    def change_zoom(self, factor, *, pointer=None):
        if not self.history:
            return
        desired = next_zoom(self.zoom, factor)
        if desired == self.zoom:
            return
        if pointer is not None and self.transform is not None:
            pixel = self.transform.pixel(*pointer)
            if pixel is not None:
                image = self.history[self.index]
                self.zoom = desired
                _, self.pan = viewport_transform(
                    image.shape[1], image.shape[0],
                    max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height()),
                    self.zoom, self.pan, anchor=(*pixel, *pointer),
                )
            else:
                self.zoom = desired
        else:
            self.zoom = desired
        self._schedule_render()

    def fit(self):
        self.zoom = 1.0
        self.pan = (0.5, 0.5)
        self._schedule_render()

    def _wheel_direction(self, direction, x, y):
        self.change_zoom(ZOOM_STEP if direction > 0 else 1 / ZOOM_STEP, pointer=(x, y))

    def _on_wheel(self, event):
        if event.delta:
            self._wheel_direction(1 if event.delta > 0 else -1, event.x, event.y)

    def _on_press(self, event):
        if self.zoom > 1 and self.transform is not None:
            self._pan_anchor = (event.x, event.y, self.transform.source, self.transform.display)

    def _on_pan(self, event):
        if self._pan_anchor is None or not self.history:
            return
        start_x, start_y, source, display = self._pan_anchor
        x0, y0, x1, y1 = source
        _, _, dw, dh = display
        image_h, image_w = self.history[self.index].shape[:2]
        extent_x, extent_y = max(0, image_w - (x1 - x0)), max(0, image_h - (y1 - y0))
        offset_x = (event.x - start_x) * (x1 - x0) / max(1, dw)
        offset_y = (event.y - start_y) * (y1 - y0) / max(1, dh)
        self.pan = (
            max(0.0, min(1.0, (x0 - offset_x) / extent_x)) if extent_x else 0.5,
            max(0.0, min(1.0, (y0 - offset_y) / extent_y)) if extent_y else 0.5,
        )
        self._schedule_render()

    def _on_release(self, _event):
        self._pan_anchor = None

    def _export(self, action):
        if not self.is_open() or not self.history:
            return
        image = self.history[self.index]
        try:
            if action == 'save':
                saved = save_frame(image, self.window, self.name)
                if saved:
                    self.status_var.set('Frame saved')
            else:
                copy_frame_to_clipboard(image)
                self.status_var.set('Frame copied')
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror('Frame Export Error', str(exc), parent=self.window)

    def save(self):
        self._export('save')

    def copy(self):
        self._export('copy')

    def close_by_user(self):
        """A user dismissal opts out of future live binary previews.

        Internal shutdown on reset/method changes must not touch the preference.
        """
        flag = getattr(self.owner, 'show_binary_var', None)
        if flag is not None:
            try:
                flag.set(False)
            except (AttributeError, tk.TclError):
                pass
        # One shared checkbox controls every binary preview for the analysis.
        from .binary_viewer import close_all_binary_previews
        close_all_binary_previews(self.owner)
        if not self.closed:
            self.close()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self._pending_render is not None:
            try:
                self.window.after_cancel(self._pending_render)
            except tk.TclError:
                pass
            self._pending_render = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
        viewers = getattr(self.owner, '_binary_viewers', None)
        if isinstance(viewers, dict) and viewers.get(self.name) is self:
            del viewers[self.name]
        self.history.clear()
        self.frame_ids.clear()
        self._photo = None
        restore = getattr(self.owner, '_restore_binary_live_preview', None)
        if callable(restore) and getattr(self.owner, '_binary_inspection_frame_index', None) is not None:
            restore()
        close_reader = getattr(self.owner, '_close_binary_inspection_capture', None)
        if callable(close_reader):
            close_reader()
