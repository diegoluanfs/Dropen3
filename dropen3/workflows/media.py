"""Media preview and keyboard navigation, with original analysis preview logic."""

from ..compat import *
from ..ui.wls_diagnostics import clear_wls_history
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip
from ..ui.navigation import step_index, tk_frame_direction

from .media_types import media_kind, required_media_kind, media_filetypes, select_media_title
from ..ui.media_home import MediaHomeMixin


class MediaMixin(MediaHomeMixin):
    def _preview_navigation_allowed(self):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            return self._ensure_original_media() and self._original_total_frames > 0
        return self.cap is not None and self.total_frames > 0 and not self.analysis_active and not self.vel_active

    def _sync_frame_controls(self):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            index = self._original_frame_idx
            total = self._original_total_frames
        else:
            index = self.current_frame_idx
            total = self.total_frames
        if hasattr(self, 'video_slider'):
            self.video_slider.configure(to=max(1, total - 1))
        if hasattr(self, 'video_slider_var'):
            self.video_slider_var.set(index)
        if hasattr(self, 'lbl_frame_counter'):
            self.lbl_frame_counter.configure(text=f"Frame: {index} / {max(0, total - 1)}")

    def _on_frame_key(self, event):
        widget = event.widget
        if widget.winfo_class() in {'Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox', 'TSpinbox', 'Treeview'}:
            return
        direction = tk_frame_direction(event.keysym)
        if direction and self._preview_navigation_allowed():
            if getattr(self, '_active_media_view', 'analysis') == 'original':
                self._step_original_frame(direction)
            else:
                self._step_preview(direction)
            return 'break'

    def _step_preview(self, direction):
        if not self._preview_navigation_allowed():
            return
        self.stop_video()
        index = step_index(self.current_frame_idx, self.total_frames, direction)
        if index != self.current_frame_idx:
            self._seek_preview(index)
        self._sync_frame_controls()

    def _seek_preview(self, index):
        previous = self.current_frame_idx
        self.current_frame_idx = index
        if not self.show_frame():
            self.current_frame_idx = previous
            self.lbl_status.configure(text=f"Unable to decode frame {index}.")
            self._sync_frame_controls()
            return False
        return True

    def on_slider_move(self, value):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            return self._seek_original_from_slider(value)
        if not self._preview_navigation_allowed():
            return
        self.stop_video()
        self._seek_preview(step_index(int(float(value)), self.total_frames, 0))
        self._sync_frame_controls()

    def _warn_incompatible_media(self, required):
        label = "an image" if required == "image" else "a video"
        messagebox.showwarning("Unsupported Media", f"This analysis requires {label}. Please select a supported file.")

    def _open_selected_media(self, path, required=None):
        """Validate the selection before altering any current media state."""
        kind = media_kind(path)
        if required is not None and kind != required:
            self._warn_incompatible_media(required)
            return None
        if kind is None:
            messagebox.showwarning("Unsupported Media", "Please select a supported image or video file.")
            return None
        if not os.path.isfile(path):
            messagebox.showerror("File Not Found", "The selected file is no longer available.")
            return None
        if kind == "image":
            try:
                frame = cv2.imread(path)
            except cv2.error:
                frame = None
            if frame is None or not frame.size:
                messagebox.showerror("Invalid Image", "Unable to read the selected image file.")
                return None
            return kind, frame
        # Some video backends accept a still image as a single-frame stream.
        # Reject recognized image content even if its extension was renamed.
        if cv2.haveImageReader(path):
            self._warn_incompatible_media("video")
            return None
        capture = None
        try:
            capture = cv2.VideoCapture(path)
            if capture.isOpened():
                ok, frame = capture.read()
                if ok and frame is not None and frame.size:
                    return kind, capture
        except cv2.error:
            pass
        if capture is not None:
            capture.release()
        messagebox.showerror("Invalid Video", "Unable to decode the selected video file.")
        return None

    def _validate_media_path(self, path, required):
        opened = self._open_selected_media(path, required)
        if opened is None:
            return False
        kind, resource = opened
        if kind == "video":
            resource.release()
        return True

    def get_or_load_media(self, is_video=True):
        """Return a compatible path; never reuse an incompatible loaded file."""
        required = "video" if is_video else "image"
        loaded = getattr(self, 'video_path', None)
        if media_kind(loaded) == required and os.path.isfile(loaded):
            if messagebox.askyesno("Media Loaded", f"Would you like to use the already loaded {required}?"):
                if self._validate_media_path(loaded, required):
                    self._activate_analysis_source(loaded)
                    return loaded

        path = filedialog.askopenfilename(
            title=select_media_title(required), filetypes=media_filetypes(required)
        )
        if not path or not self._validate_media_path(path, required):
            return None
        self.video_path = path
        self._activate_analysis_source(path)
        return path

    def load_media(self):
        required = required_media_kind(getattr(self, 'current_mode', None))
        path = filedialog.askopenfilename(
            title=select_media_title(required), filetypes=media_filetypes(required)
        )
        if not path:
            return
        opened = self._open_selected_media(path, required)
        if opened is None:
            return
        kind, resource = opened
        # Explicit Import begins a fresh media-only session even for the same path.
        self._analysis_has_started = False
        clear_wls_history(self)  # New imported media must never reuse an older WLS report.
        self._remember_original_media(path)
        self._active_media_view = 'original'
        self._analysis_latest_frame = None
        self._analysis_context_active = False

        # Change the current media only after validating the new selection.
        self.stop_video()
        self.analysis_active = False
        self.vel_active = False
        self.img_result_original = None
        self.zoom_factor = 1.0
        self.roi_zoom = None
        self._viewport_frame = None
        self._view_transform = None
        self.hide_zoom_window()
        self.canvas_view.configure(image="", text="Awaiting media...")
        self.canvas_view.image = None
        self.pan_x_var.set(0.5); self.pan_y_var.set(0.5)
        self.current_frame_idx = 0
        self.total_frames = 0
        self._sync_frame_controls()
        self.video_path = None

        if self.cap:
            self.cap.release()
            self.cap = None
        if hasattr(self, 'cap_vel') and self.cap_vel:
            self.cap_vel.release()
            self.cap_vel = None
        if hasattr(self, 'cap_histerese') and self.cap_histerese:
            self.cap_histerese.release()
            self.cap_histerese = None

        self.video_path = path
        if kind == "image":
            self._source_frame_rendering = True
            try:
                self.display_frame(resource)
            finally:
                self._source_frame_rendering = False
            self.lbl_status.configure(text=f"Image: {os.path.basename(path)}")
        else:
            self.cap = resource
            self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if hasattr(self, 'video_slider'):
                self.video_slider.configure(to=max(0, self.total_frames - 1))
            self.current_frame_idx = 0
            self.show_frame()
            self.lbl_status.configure(text=f"Video: {os.path.basename(path)}")

    def show_frame(self):
        if self.cap:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.current_frame_idx)
            ret, frame = self.cap.read()
            if ret:
                if self.analysis_active:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    _, th = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY_INV)
                    cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    if cnts: cv2.drawContours(frame, [max(cnts, key=cv2.contourArea)], -1, (0, 255, 0), 2)
                self._source_frame_rendering = True
                try:
                    self.display_frame(frame)
                finally:
                    self._source_frame_rendering = False
                # Atualiza o contador pequeno centralizado
                self._sync_frame_controls()
                return True
        return False

    def toggle_video(self):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            return self._toggle_original_playback()
        if not self._preview_navigation_allowed():
            return
        if self.video_playing:
            self.stop_video()
        else:
            self.video_playing = True
            self.btn_play.configure(text="PAUSE")
            self.run_video_loop()

    def run_video_loop(self):
        self.after_id = None
        if self.video_playing and self._preview_navigation_allowed():
            if self.current_frame_idx < self.total_frames - 1:
                if self._seek_preview(self.current_frame_idx + 1):
                    self.after_id = self.after(30, self.run_video_loop)
                    return
        self.stop_video()

    def stop_video(self):
        self.video_playing = False
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None
        self.btn_play.configure(text="START")

    def prev_frame(self):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            self._step_original_frame(-1)
        else:
            self._step_preview(-1)

    def next_frame(self):
        if getattr(self, '_active_media_view', 'analysis') == 'original':
            self._step_original_frame(1)
        else:
            self._step_preview(1)
