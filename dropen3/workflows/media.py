"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from ..compat import *
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip


class MediaMixin:
    def on_slider_move(self, value):
        """Atualiza o vídeo dinamicamente baseado na rolagem do Slider."""
        if self.cap:
            frame_destino = int(float(value))
            
            # 1. Sincroniza a variável de controle de frames do aplicativo
            self.current_frame_idx = frame_destino
            
            # 2. Força o OpenCV a pular rigidamente para essa posição
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_destino)
            
            # 3. Lê o frame imediatamente para limpar o buffer e renderizar na tela
            ret, frame = self.cap.read()
            if ret:
                self.img_result_original = frame.copy()
                self.display_frame(frame, update_original=False)
                
                # Atualiza o contador pequeno centralizado
                if hasattr(self, 'lbl_frame_counter') and self.total_frames > 0:
                    self.lbl_frame_counter.configure(text=f"Frame: {self.current_frame_idx} / {self.total_frames - 1}")
                  
                              
                # 4. Mantém o ponteiro fixado no frame correto para a próxima leitura do 'Start'
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_destino)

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
        # 1. Limpa completamente os estados anteriores antes de importar um novo arquivo
        self.stop_video()
        self.img_result_original = None
        self.zoom_factor = 1.0 
        self.roi_zoom = None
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

        # 2. Caixa de diálogo para selecionar a nova mídia
        path = filedialog.askopenfilename(
            title="Selecionar Mídia",
            filetypes=[
                ("Vídeos", "*.avi *.mp4 *.mkv *.mov"), 
                ("Imagens", "*.jpg *.png *.jpeg *.bmp")
            ]
        )
        
        if not path: 
            return
            
        self.video_path = path

        if path.lower().endswith(('.jpg', '.png', '.jpeg', '.bmp')):
            self.cap = None
            frame = cv2.imread(path)
            if frame is not None:
                self.display_frame(frame)
                self.lbl_status.configure(text=f"Imagem: {os.path.basename(path)}")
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
                self.lbl_status.configure(text=f"Vídeo: {os.path.basename(path)}")
            else:
                messagebox.showerror("Erro", "Não foi possível abrir o arquivo de vídeo.")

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
                if hasattr(self, 'lbl_frame_counter') and self.total_frames > 0:
                    self.lbl_frame_counter.configure(text=f"Frame: {self.current_frame_idx} / {self.total_frames - 1}")

    def toggle_video(self):
        if not self.cap: return
        # --- ADICIONE ESTA LINHA ABAIXO ---
            # Sincroniza o OpenCV com a posição atual da bolinha do Slider antes de dar o Play
        if hasattr(self, 'video_slider_var'):
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, int(self.video_slider_var.get()))
            # ----------------------------------
        self.video_playing = not self.video_playing
        self.btn_play.configure(text="PAUSE" if self.video_playing else "START")
        if self.video_playing: self.run_video_loop()

    def run_video_loop(self):
        if self.video_playing and self.cap:
            if self.current_frame_idx < self.total_frames - 1:
                self.current_frame_idx += 1; self.show_frame(); self.after_id = self.after(30, self.run_video_loop)
            else: self.video_playing = False; self.btn_play.configure(text="START")

    def stop_video(self):
        self.video_playing = False
        if self.after_id: self.after_cancel(self.after_id)
        self.btn_play.configure(text="START")

    def prev_frame(self):
        if self.current_frame_idx > 0: self.current_frame_idx -= 1; self.show_frame()

    def next_frame(self):
        if self.current_frame_idx < self.total_frames - 1: self.current_frame_idx += 1; self.show_frame()
