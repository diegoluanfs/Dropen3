"""Bounded HighGUI preview for frame and baseline selection.

Presentation only: callbacks receive coordinates in the original image, never
in a resized preview. The calling workflow retains ownership of its frames.
"""
import cv2
import numpy as np

from .view_geometry import ZOOM_STEP, next_zoom, viewport_transform, render_pixels
from .guidance import guidance_height, draw_guidance
from .branding import apply_highgui_icon
from .navigation import step_index

SEEK_EVENT = -2
SLIDER_HEIGHT = 48


class FramePicker:
    def __init__(self, owner, name, instructions=()):
        self.name = name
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
        self._layout_header()
        self.frame_index = 0
        self.total_frames = 0
        self._pending_seek = None
        self._slider_dragging = False
        self.zoom = 1.0
        self.pan = (0.5, 0.5)
        self.frame = None
        self.transform = None
        self.callback = None
        self.clip_drag = False
        # A normal HighGUI window has user-resizable borders and keeps its native
        # toolbar. The render canvas keeps stable coordinates for precise picking.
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

    def _layout_header(self):
        # Instruction banner only; child windows never contain a second logo.
        self.logo_height = 0
        self.guidance_height = guidance_height(self.width, self.instructions, self.height - self.footer)
        self.header = self.guidance_height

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
        h, w = self.frame.shape[:2]
        self.transform, self.pan = viewport_transform(w, h, self.width, self.height - self.header - self.footer,
                                                       self.zoom, self.pan, anchor=anchor)
        preview = render_pixels(self.frame, self.transform)
        canvas = np.zeros((self.height, self.width, 3), dtype=self.frame.dtype)
        dx, dy, dw, dh = self.transform.display
        canvas[self.header+dy:self.header+dy+dh, dx:dx+dw] = preview
        if self.guidance_height:
            draw_guidance(canvas[:self.height-self.footer], self.instructions, self.status)
        if self.footer:
            self._draw_slider(canvas)
        cv2.imshow(self.name, canvas)

    def _mouse(self, event, x, y, flags, param):
        if self.transform is None:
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
        if pixel is None and self.clip_drag and event in (cv2.EVENT_MOUSEMOVE, cv2.EVENT_LBUTTONUP):
            pixel = self.transform.pixel(x, y, clip=True)
        if self.callback is not None and pixel is not None:
            self.callback(event, *pixel, flags, param)

    def wait_key(self, delay=0):
        """Keep full codes; F restores the full frame. Closed window cancels."""
        while True:
            key = cv2.waitKeyEx(delay if delay else 30)
            try:
                visible = cv2.getWindowProperty(self.name, cv2.WND_PROP_VISIBLE)
            except cv2.error:
                return 27
            if visible < 1:
                return 27
            if key == 27:
                self._pending_seek = None
                return 27
            if self._pending_seek is not None:
                return SEEK_EVENT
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
