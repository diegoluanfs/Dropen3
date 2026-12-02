"""Fixed-size preview and pixel-accurate display-only zoom."""
from ..compat import *
from .view_geometry import ZOOM_STEP, next_zoom, viewport_transform, render_pixels


class ViewportMixin:
    def _view_size(self):
        return max(1, self.canvas_view.winfo_width()), max(1, self.canvas_view.winfo_height())

    def _redraw_view(self):
        if self.img_result_original is not None:
            frame = getattr(self, '_viewport_frame', None)
            if frame is None:
                frame = self.img_result_original
            self._render_view(frame)

    def _on_view_configure(self, event):
        # Coalesce resize events and do not render while the table is displayed.
        pending = getattr(self, '_view_resize_id', None)
        if pending is not None:
            self.after_cancel(pending)
        self._view_resize_id = self.after_idle(self._finish_view_resize)

    def _finish_view_resize(self):
        self._view_resize_id = None
        if self.canvas_view.winfo_ismapped():
            self._redraw_view()

    def _render_view(self, frame, anchor=None):
        if frame is None:
            return
        vw, vh = self._view_size()
        if min(vw, vh) <= 1:
            return
        h, w = frame.shape[:2]
        transform, pan = viewport_transform(w, h, vw, vh, self.zoom_factor,
            (self.pan_x_var.get(), self.pan_y_var.get()), self.roi_zoom, anchor)
        self._view_transform = transform
        if anchor is not None:
            self.pan_x_var.set(pan[0]); self.pan_y_var.set(pan[1])
        x0, y0, x1, y1 = transform.source
        # Preserve the existing Save Image contract: source-resolution visible crop,
        # not the resized screen pixels. The scientific input is untouched.
        self.current_vis_img = frame[y0:y1, x0:x1].copy()
        if not self.canvas_view.winfo_ismapped():
            return
        preview = render_pixels(frame, transform)
        image = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(preview, cv2.COLOR_BGR2RGB)), master=self.canvas_view)
        self.canvas_view.configure(image=image, text='')
        self.canvas_view.image = image

    def apply_zoom(self, factor):
        if self.img_result_original is None:
            return
        self.zoom_factor = next_zoom(self.zoom_factor, factor)
        self._redraw_view()

    def reset_zoom(self):
        self.zoom_factor = 1.0
        self.roi_zoom = None
        self.pan_x_var.set(0.5); self.pan_y_var.set(0.5)
        self._redraw_view()
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text='Fit: full image.')

    def atualizar_pan_zoom(self, valor=None):
        self._redraw_view()

    def on_mouse_wheel(self, event):
        if self.img_result_original is None:
            return
        delta = getattr(event, 'delta', 0)
        num = getattr(event, 'num', None)
        if delta > 0 or num == 4:
            factor = ZOOM_STEP
        elif delta < 0 or num == 5:
            factor = 1 / ZOOM_STEP
        else:
            return
        previous = getattr(self, '_view_transform', None)
        pixel = previous.pixel(event.x, event.y) if previous else None
        self.zoom_factor = next_zoom(self.zoom_factor, factor)
        frame = getattr(self, '_viewport_frame', None)
        if frame is None:
            frame = self.img_result_original
        self._render_view(frame, (*pixel, event.x, event.y) if pixel else None)
        return 'break'

    def on_click_press(self, event):
        transform = getattr(self, '_view_transform', None)
        if self.img_result_original is None or transform is None:
            return
        if transform.pixel(event.x, event.y) is None:
            return
        self.dragging = True
        self.start_x, self.start_y = event.x, event.y
        self._viewport_pan_active = self.zoom_factor > 1.0 and not (getattr(event, 'state', 0) & 0x0001)
        self._viewport_pan_origin = (transform.source, transform.display)
        if self._viewport_pan_active:
            # The hovering magnifier is a separate widget: it intercepts
            # drag events unless removed before the left-button gesture.
            self.hide_zoom_window()

    def on_mouse_drag(self, event):
        if not getattr(self, 'dragging', False) or not getattr(self, '_viewport_pan_active', False):
            return
        (x0, y0, x1, y1), (dx, dy, dw, dh) = self._viewport_pan_origin
        frame = getattr(self, '_viewport_frame', None)
        if frame is None:
            frame = self.img_result_original
        height, width = frame.shape[:2]
        source_width, source_height = x1-x0, y1-y0
        roi = getattr(self, 'roi_zoom', None)
        left, top, right, bottom = roi if roi is not None else (0, 0, width, height)
        extent_x, extent_y = right-left-source_width, bottom-top-source_height
        delta_x = (event.x-self.start_x) * source_width / max(1, dw)
        delta_y = (event.y-self.start_y) * source_height / max(1, dh)
        self.pan_x_var.set(max(0.0, min(1.0, (x0-left-delta_x)/extent_x)) if extent_x else 0.5)
        self.pan_y_var.set(max(0.0, min(1.0, (y0-top-delta_y)/extent_y)) if extent_y else 0.5)
        self._redraw_view()

    def on_click_release(self, event):
        if not getattr(self, 'dragging', False):
            return
        self.dragging = False
        if getattr(self, '_viewport_pan_active', False):
            self._viewport_pan_active = False
            return
        transform = getattr(self, '_view_transform', None)
        if (self.img_result_original is not None and transform and
                abs(event.x-self.start_x) > 10 and abs(event.y-self.start_y) > 10):
            self.roi_zoom = transform.selection((self.start_x, self.start_y), (event.x, event.y))
            self.zoom_factor = 1.0
            self.pan_x_var.set(0.5); self.pan_y_var.set(0.5)
            self.update_zoom_view(is_roi=True)

    def copy_current_frame(self, event=None):
        from .frame_export import copy_frame_to_clipboard
        from tkinter import messagebox
        frame = getattr(self, '_viewport_frame', None)
        if frame is None:
            return 'break'
        try:
            copy_frame_to_clipboard(frame)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text='Current frame copied to clipboard.')
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror('Frame Export Error', str(error))
        return 'break'

    def toggle_zoom_hover(self):
        self.zoom_hover_enabled = not self.zoom_hover_enabled
        self.btn_toggle_zoom.configure(text='🔍 Hover: ON' if self.zoom_hover_enabled else '🔍 Hover: OFF',
                                       fg_color='#28a745' if self.zoom_hover_enabled else '#444444')
        self.lbl_status.configure(text='Pixel magnifier enabled.' if self.zoom_hover_enabled else 'Pixel magnifier disabled.')
        if not self.zoom_hover_enabled:
            self.hide_zoom_window()

    def update_zoom_view(self, is_roi=False):
        self._redraw_view()

    def display_frame(self, frame, update_original=True):
        if frame is None:
            return
        captured = frame.copy()
        if update_original:
            self.img_result_original = captured.copy()
        is_source = (getattr(self, '_source_frame_rendering', False) or
                     not getattr(self, '_analysis_context_active', False))
        if is_source and not (getattr(self, 'analysis_active', False) or getattr(self, 'vel_active', False)):
            self._original_frame = captured.copy()
        else:
            self._analysis_latest_frame = captured.copy()
        active = getattr(self, '_active_media_view', 'original')
        if (is_source and active == 'original') or (not is_source and active == 'analysis'):
            self._viewport_frame = captured
            self._render_view(captured)

    def on_mouse_move(self, event):
        if getattr(self, 'dragging', False):
            return  # Do not recreate the magnifier above an active pan gesture.
        if not self.zoom_hover_enabled or self.img_result_original is None:
            return
        mx = self.canvas_view.winfo_pointerx() - self.canvas_view.winfo_rootx()
        my = self.canvas_view.winfo_pointery() - self.canvas_view.winfo_rooty()
        transform = getattr(self, '_view_transform', None)
        pixel = transform.pixel(mx, my) if transform else None
        if pixel is None:
            self.hide_zoom_window(); return
        x, y = pixel
        # Sample original frame pixels, not screen interpolation or the zoom crop.
        img = (getattr(self, '_viewport_frame', None)
               if getattr(self, '_active_media_view', 'original') == 'original'
               else self.img_result_original)
        if img is None:
            return
        h, w = img.shape[:2]
        side = max(1, int(self.zoom_window_size / self.magnification))
        x0 = max(0, min(x - side // 2, w - side)); y0 = max(0, min(y - side // 2, h - side))
        crop = img[y0:y0+side, x0:x0+side]
        preview = cv2.resize(crop, (self.zoom_window_size, self.zoom_window_size), interpolation=cv2.INTER_NEAREST_EXACT)
        photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(preview, cv2.COLOR_BGR2RGB)), master=self.canvas_view)
        b, g, r = map(int, img[y, x])
        caption = f'({x}, {y})  RGB {r}, {g}, {b}'
        if self.zoom_label is None:
            self.zoom_label = tk.Label(self.canvas_view, bg='#222222', fg='white', bd=1, relief='solid', compound='top')
            self.zoom_label.bind('<Motion>', self.on_mouse_move)
        self.zoom_label.configure(image=photo, text=caption)
        self.zoom_label.image = photo
        # Put magnifier beside the pointer, rather than capturing the cursor.
        vw, vh = self._view_size()
        size = self.zoom_window_size
        left = mx + 16 if mx + size + 20 <= vw else max(0, mx - size - 16)
        top = my + 16 if my + size + 36 <= vh else max(0, my - size - 36)
        self.zoom_label.place(x=left, y=top)
        self.zoom_label.lift()

    def hide_zoom_window(self, event=None):
        if self.zoom_label is not None:
            self.zoom_label.destroy()
            self.zoom_label = None
