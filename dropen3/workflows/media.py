"""Media preview and keyboard navigation, with original analysis preview logic."""

from ..compat import *
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip
from ..ui.navigation import step_index, tk_frame_direction


class MediaMixin:
    def _preview_navigation_allowed(self):
        return self.cap is not None and self.total_frames > 0 and not self.analysis_active and not self.vel_active

    def _sync_frame_controls(self):
        if hasattr(self, 'video_slider_var'):
            self.video_slider_var.set(self.current_frame_idx)
        if hasattr(self, 'lbl_frame_counter'):
            self.lbl_frame_counter.configure(text=f"Frame: {self.current_frame_idx} / {max(0, self.total_frames - 1)}")

    def _on_frame_key(self, event):
        widget = event.widget
        if widget.winfo_class() in {'Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox', 'TSpinbox', 'Treeview'}:
            return
        direction = tk_frame_direction(event.keysym)
        if direction and self._preview_navigation_allowed():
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
        if not self._preview_navigation_allowed():
            return
        self.stop_video()
        self._seek_preview(step_index(int(float(value)), self.total_frames, 0))
        self._sync_frame_controls()

    def get_or_load_media(self, is_video=True):
        """Checks if media is already loaded and asks the user whether to use it or load another one."""
        has_media = (
            getattr(self, 'video_path', None) is not None or 
            getattr(self, 'img_result_original', None) is not None or 
            getattr(self, 'cap', None) is not None
        )
        
        if has_media:
            if messagebox.askyesno("Media Loaded", "Would you like to use the already loaded media?"):
                return getattr(self, 'video_path', True) # Retorna True/Path indicando que há mídia ativa
        
        filetypes = [("Videos/Images", "*.avi *.mp4 *.mkv *.mov *.jpg *.png *.jpeg")] if is_video else [("Images", "*.jpg *.png *.jpeg *.bmp"), ("All", "*.*")]
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            self.video_path = path
            return path
        return None

    def load_media(self):
        # 2. Caixa de diálogo para selecionar a nova mídia
        path = filedialog.askopenfilename(
            title="Select Media",
            filetypes=[
                ("Videos", "*.avi *.mp4 *.mkv *.mov"), 
                ("Images", "*.jpg *.png *.jpeg *.bmp")
            ]
        )
        
        if not path: 
            return
            
        # 1. Limpa completamente os estados anteriores antes de importar um novo arquivo
        self.stop_video()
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

        if path.lower().endswith(('.jpg', '.png', '.jpeg', '.bmp')):
            self.cap = None
            frame = cv2.imread(path)
            if frame is not None:
                self.display_frame(frame)
                self.lbl_status.configure(text=f"Image: {os.path.basename(path)}")
        else:
            self.cap = cv2.VideoCapture(path)
            if self.cap:
                total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if hasattr(self, 'video_slider'):
                    self.video_slider.configure(to=max(0, total_frames - 1))
            if self.cap.isOpened():
                self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                self.current_frame_idx = 0
                self.show_frame()
                self.lbl_status.configure(text=f"Video: {os.path.basename(path)}")
            else:
                messagebox.showerror("Error", "Unable to open the video file.")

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
                self.display_frame(frame)
                # Atualiza o contador pequeno centralizado
                self._sync_frame_controls()
                return True
        return False

    def toggle_video(self):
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
        self._step_preview(-1)

    def next_frame(self):
        self._step_preview(1)
