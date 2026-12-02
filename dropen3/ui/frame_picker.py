"""Bounded HighGUI preview for frame and baseline selection.

Presentation only: callbacks receive coordinates in the original image, never
in a resized preview. The calling workflow retains ownership of its frames.
"""
import cv2
import numpy as np

from .view_geometry import ZOOM_STEP, next_zoom, viewport_transform, render_pixels
from .guidance import (
    guidance_height, draw_guidance, ROI, REVIEW_ROI, BASE_CONFIRM, BASE_AUTO, THREE_POINTS
)
from .branding import apply_highgui_icon
from .navigation import step_index
from .selection_toolbar import toolbar_layout, draw_toolbar
from .stage_protocol import STAGE_PREVIOUS, STAGE_NEXT
from .frame_export import copy_frame_to_clipboard, save_frame

SEEK_EVENT = -2
SLIDER_HEIGHT = 48


class FramePicker:
    def __init__(self, owner, name, instructions=(), *, stage_index=None, stage_count=None, show_navigation=False):
        self.name = name
        self.owner = owner
        self.stage_index = stage_index
        self.stage_count = stage_count
        self.stage_ready = True
        self.show_navigation = show_navigation
        self._pan_anchor = None
        self._pan_moved = False
        # The Win32/Qt HighGUI callback must not enter Tk dialogs, matplotlib,
        # or cv2.imshow while OpenCV is dispatching native mouse messages.
        # Such cross-toolkit reentry can abort the process outside Python.
        self._mouse_dispatching = False
        self._needs_render = False
        self._pending_actions = []
        self._pending_callbacks = []
        # Stay within the desktop work area so the main application menu is not hidden.
        screen_w = owner.winfo_screenwidth()
        screen_h = owner.winfo_screenheight()
        self.width = min(940, max(200, screen_w - 100))
        # Where feasible, keep the selection window to the right of the sidebar.
        side = getattr(owner, "sidebar", None)
        if side is not None and hasattr(owner, "winfo_rootx"):
            right_start = owner.winfo_rootx() + side.winfo_width() + 22
            right_space = screen_w - right_start - 16
            if right_space >= 300:
                self.width = min(self.width, right_space)
        self.height = min(690, max(200, screen_h - 180))
        self.instructions = tuple(instructions)
        self.status = ""
        self.footer = 0
        self.frame_index = 0
        self.total_frames = 0
        self._pending_seek = None
        self._slider_dragging = False
        self._pending_key = None
        self.zoom = 1.0
        self.pan = (0.5, 0.5)
        self.frame = None
        self.transform = None
        self.callback = None
        self.clip_drag = False
        self._layout_header()
        # A normal HighGUI window has user-resizable borders. Our explicit
        # toolbar remains visible even if the backend lacks native controls.
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        try:
            cv2.resizeWindow(name, self.width, self.height)
            # Prefer the area to the right of the application's sidebar, when
            # sufficient space remains; never position the child off-screen.
            side = getattr(owner, "sidebar", None)
            origin_x = owner.winfo_rootx() if hasattr(owner, "winfo_rootx") else 0
            origin_y = owner.winfo_rooty() if hasattr(owner, "winfo_rooty") else 0
            sidebar_width = side.winfo_width() if side is not None else 0
            preferred_x = origin_x + sidebar_width + 22
            x = preferred_x if preferred_x + self.width <= screen_w - 8 else max(0, screen_w - self.width - 24)
            y = max(0, min(origin_y + 42, screen_h - self.height - 60))
            cv2.moveWindow(name, x, y)
        except cv2.error:
            # Headless tests and some HighGUI backends do not provide resize support.
            pass
        cv2.setMouseCallback(name, self._mouse)
        apply_highgui_icon(name)

    def set_frame_position(self, index, total):
        """Synchronize the visible slider with the decoded original frame index."""
        self.total_frames = max(0, int(total))
        self.frame_index = step_index(index, self.total_frames, 0)
        self.footer = SLIDER_HEIGHT if self.total_frames > 0 else 0
        self._layout_header()

    def _toolbar_controls(self):
        """Actions match the keyboard events already supported by each workflow."""
        controls = []
        if self.stage_count is not None or self.show_navigation or self.total_frames > 1:
            controls.extend((("previous", "Previous"), ("next", "Next")))
        controls.extend((("zoom_in", "Zoom +"), ("zoom_out", "Zoom -"),
                         ("fit", "Fit"), ("save", "Save Frame"), ("copy", "Copy Frame")))
        if self.instructions in (ROI, BASE_CONFIRM, REVIEW_ROI):
            controls.append(("reset", "Reset"))
        if self.instructions not in (BASE_AUTO, THREE_POINTS):
            label = "Accept" if self.instructions == REVIEW_ROI else "Confirm"
            controls.append(("confirm", label))
        controls.append(("cancel", "Cancel"))
        return tuple(controls)

    def set_stage_ready(self, ready):
        ready = bool(ready)
        if self.stage_ready != ready:
            self.stage_ready = ready
            self._render()

    def _layout_header(self):
        # The instruction banner, commands, and frame slider are independent of
        # the original measurement image. Child windows never embed a logo strip.
        self.logo_height = 0
        controls = self._toolbar_controls()
        _, self.toolbar_height = toolbar_layout(self.width, 0, controls)
        remaining = self.height - self.footer - self.toolbar_height
        self.guidance_height = guidance_height(self.width, self.instructions, remaining)
        self.toolbar_buttons, _ = toolbar_layout(self.width, self.guidance_height, controls)
        self.header = self.guidance_height + self.toolbar_height

    def _toolbar_enabled(self, action):
        if action == "previous":
            if self.stage_count is not None:
                return self.stage_index is not None and self.stage_index > 0
            return self.total_frames > 1 and self.frame_index > 0
        if action == "next":
            if self.stage_count is not None:
                return self.stage_index is not None and self.stage_index < self.stage_count - 1 and self.stage_ready
            return self.total_frames > 1 and self.frame_index < self.total_frames - 1
        if action == "confirm" and self.stage_count is not None and self.instructions in (BASE_AUTO, BASE_CONFIRM, ROI):
            return self.stage_ready
        if action == "zoom_out":
            return self.zoom > 1.0
        if action == "zoom_in":
            return self.zoom < 32.0
        return True

    def _toolbar_mouse(self, event, x, y):
        if not (self.guidance_height <= y < self.header):
            return False
        if event == cv2.EVENT_LBUTTONDOWN:
            for action, _label, x1, y1, x2, y2 in self.toolbar_buttons:
                if x1 <= x < x2 and y1 <= y < y2 and self._toolbar_enabled(action):
                    if action in ("zoom_in", "zoom_out", "fit"):
                        if action == "fit":
                            self.zoom, self.pan = 1.0, (0.5, 0.5)
                        else:
                            self.zoom = next_zoom(self.zoom, ZOOM_STEP if action == "zoom_in" else 1 / ZOOM_STEP)
                        self._render()
                    elif action in ("save", "copy"):
                        # Never open a Tk filedialog or touch Win32 clipboard
                        # inside an OpenCV mouse callback.
                        self._pending_actions.append(action)
                    else:
                        self._pending_key = {
                            "previous": STAGE_PREVIOUS if self.stage_count is not None else ord("a"),
                            "next": STAGE_NEXT if self.stage_count is not None else ord("d"),
                            "reset": ord("r"), "confirm": ord("y") if self.instructions == REVIEW_ROI else 13,
                            "cancel": 27,
                        }[action]
                    break
        return True

    def _export_current_frame(self, action):
        if self.frame is None:
            return
        try:
            if action == "save":
                path = save_frame(self.frame, self.owner, self.name)
                if path:
                    self.set_status("Frame saved successfully.")
            elif action == "copy":
                copy_frame_to_clipboard(self.frame)
                self.set_status("Frame copied to clipboard.")
            self._render()
        except (OSError, ValueError, RuntimeError) as exc:
            # Errors must not interrupt a video analysis or corrupt selection.
            from tkinter import messagebox
            messagebox.showerror('Frame Export Error', str(exc))

    def take_seek(self):
        index = self._pending_seek
        self._pending_seek = None
        return index

    def _slider_limits(self):
        return 20, self.width - 21

    def _draw_slider(self, canvas):
        y = self.height - self.footer
        canvas[y:] = (23, 25, 25)
        left, right = self._slider_limits()
        bar_y = y + 32
        fraction = self.frame_index / max(1, self.total_frames - 1)
        thumb = round(left + fraction * (right - left))
        cv2.putText(canvas, f"Frame: {self.frame_index} / {self.total_frames - 1}",
                    (left, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (80, 235, 95), 1, cv2.LINE_AA)
        cv2.line(canvas, (left, bar_y), (right, bar_y), (95, 95, 95), 4)
        cv2.line(canvas, (left, bar_y), (thumb, bar_y), (70, 160, 230), 4)
        cv2.circle(canvas, (thumb, bar_y), 7, (235, 235, 235), -1)

    def _slider_mouse(self, event, x, y):
        if not self.footer:
            return False
        if event == cv2.EVENT_LBUTTONDOWN and y >= self.height - self.footer:
            self._slider_dragging = True
        if self._slider_dragging and event in (cv2.EVENT_LBUTTONDOWN, cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            left, right = self._slider_limits()
            fraction = min(1.0, max(0.0, (x - left) / (right - left)))
            index = round(fraction * max(0, self.total_frames - 1))
            self._pending_seek = index if index != self.frame_index else None
            if event == cv2.EVENT_LBUTTONUP:
                self._slider_dragging = False
            return True
        return y >= self.height - self.footer

    def set_callback(self, callback, *, clip_drag=False):
        self.callback = callback
        self.clip_drag = clip_drag

    def set_status(self, status):
        self.status = status

    def show(self, frame):
        self.frame = frame
        self._render()

    def _render(self, anchor=None):
        if self.frame is None:
            return
        if self._mouse_dispatching:
            # Defer imshow until waitKeyEx returns and releases the callback.
            self._needs_render = True
            self._pending_anchor = anchor
            return
        self._needs_render = False
        h, w = self.frame.shape[:2]
        self.transform, self.pan = viewport_transform(w, h, self.width, self.height - self.header - self.footer,
                                                       self.zoom, self.pan, anchor=anchor)
        preview = render_pixels(self.frame, self.transform)
        if preview.ndim == 2:
            preview = cv2.cvtColor(preview, cv2.COLOR_GRAY2BGR)
        elif preview.ndim == 3 and preview.shape[2] == 4:
            preview = cv2.cvtColor(preview, cv2.COLOR_BGRA2BGR)
        canvas = np.zeros((self.height, self.width, 3), dtype=self.frame.dtype)
        dx, dy, dw, dh = self.transform.display
        canvas[self.header+dy:self.header+dy+dh, dx:dx+dw] = preview
        if self.guidance_height:
            draw_guidance(canvas[:self.height-self.footer-self.toolbar_height], self.instructions, self.status)
        draw_toolbar(canvas, self.guidance_height, self.toolbar_height,
                     self.toolbar_buttons, self._toolbar_enabled)
        if self.footer:
            self._draw_slider(canvas)
        cv2.imshow(self.name, canvas)

    def _pan_to(self, x, y):
        start_x, start_y, source, display, original_pan = self._pan_anchor
        x0, y0, x1, y1 = source
        dx, dy, dw, dh = display
        height, width = self.frame.shape[:2]
        extent_x, extent_y = max(0, width - (x1 - x0)), max(0, height - (y1 - y0))
        shift_x = (x - start_x) * (x1 - x0) / max(1, dw)
        shift_y = (y - start_y) * (y1 - y0) / max(1, dh)
        self.pan = (max(0.0, min(1.0, (x0 - shift_x) / extent_x)) if extent_x else 0.5,
                    max(0.0, min(1.0, (y0 - shift_y) / extent_y)) if extent_y else 0.5)
        self._render()

    def _handle_pan(self, event, x, image_y, flags, param):
        origin_x, origin_y = self._pan_anchor[:2]
        if abs(x - origin_x) + abs(image_y - origin_y) >= 3:
            self._pan_moved = True
        if self._pan_moved:
            self._pan_to(x, image_y)
        if event == cv2.EVENT_LBUTTONUP:
            moved = self._pan_moved
            source_pixel = self.transform.pixel(x, image_y)
            self._pan_anchor = None
            self._pan_moved = False
            if not moved and not self.clip_drag and source_pixel is not None and self.callback:
                self._pending_callbacks.append((self.callback, cv2.EVENT_LBUTTONDOWN, *source_pixel, flags, param))

    def _mouse(self, event, x, y, flags, param):
        # Dispatch only lightweight state changes in the native HighGUI
        # callback. All Python UI callbacks run later, after waitKeyEx.
        self._mouse_dispatching = True
        try:
            self._handle_mouse(event, x, y, flags, param)
        finally:
            self._mouse_dispatching = False

    def _handle_mouse(self, event, x, y, flags, param):
        if self.transform is None:
            return
        if self._pan_anchor is not None and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            self._handle_pan(event, x, y - self.header, flags, param)
            return
        if not (self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP)):
            if self._toolbar_mouse(event, x, y):
                return
        if self._slider_mouse(event, x, y) or self._pending_seek is not None:
            return
        # Header clicks never select measurement points. A drag that starts
        # in the image may end outside it and is clipped by the ROI handler.
        if y < self.header and not (self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP)):
            return
        y -= self.header
        pixel = self.transform.pixel(x, y)
        if event == cv2.EVENT_MOUSEWHEEL:
            if pixel is None:
                return
            # HighGUI uses the signed high word of flags on Win32/GTK.
            delta = (flags >> 16) & 0xffff
            if delta >= 0x8000:
                delta -= 0x10000
            if delta:
                self.zoom = next_zoom(self.zoom, ZOOM_STEP if delta > 0 else 1 / ZOOM_STEP)
                self._render((*pixel, x, y))
            return
        # At magnification >1, ordinary left-button dragging pans the image.
        # Hold Shift while dragging to draw a ROI instead; a stationary click
        # continues to select baseline/contact points at original coordinates.
        if event == cv2.EVENT_LBUTTONDOWN and self.zoom > 1.0 and pixel is not None and not (flags & cv2.EVENT_FLAG_SHIFTKEY):
            self._pan_anchor = (x, y, self.transform.source, self.transform.display, self.pan)
            self._pan_moved = False
            return
        if pixel is None and self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            pixel = self.transform.pixel(x, y, clip=True)
        if self.callback is not None and pixel is not None:
            self._pending_callbacks.append((self.callback, event, *pixel, flags, param))

    def _flush_ui_events(self):
        """Run deferred UI operations after the native OpenCV callback returns."""
        if self._mouse_dispatching:
            return
        callbacks, self._pending_callbacks = self._pending_callbacks, []
        for callback, event, x, y, flags, param in callbacks:
            callback(event, x, y, flags, param)
        actions, self._pending_actions = self._pending_actions, []
        for action in actions:
            self._export_current_frame(action)
        if self._needs_render:
            anchor = getattr(self, '_pending_anchor', None)
            self._pending_anchor = None
            self._render(anchor)

    def wait_key(self, delay=0):
        """Keep full codes; F restores the full frame. Closed window cancels."""
        while True:
            key = cv2.waitKeyEx(delay if delay else 30)
            self._flush_ui_events()
            try:
                visible = cv2.getWindowProperty(self.name, cv2.WND_PROP_VISIBLE)
            except cv2.error:
                return 27
            if visible < 1:
                return 27
            if key == 27:
                self._pending_seek = None
                return 27
            if self._pending_key is not None:
                pending, self._pending_key = self._pending_key, None
                if pending == 27:
                    self._pending_seek = None
                return pending
            if self._pending_seek is not None:
                return SEEK_EVENT
            if key == 3:  # Ctrl+C in Windows/HighGUI
                self._export_current_frame('copy')
                if delay:
                    return -1
                continue
            if key in (ord('f'), ord('F')):
                self.zoom = 1.0
                self.pan = (0.5, 0.5)
                self._render()
                if delay:
                    return -1
                continue
            if key != -1 or delay:
                return 13 if key == 10 else key

    def close(self):
        try:
            cv2.destroyWindow(self.name)
        except cv2.error:
            pass
