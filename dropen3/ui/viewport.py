"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from ..compat import *
from ..science.legacy_methods import *
from .tooltip import Tooltip


class ViewportMixin:
    def apply_zoom(self, factor):
        self.zoom_factor *= factor
        if self.zoom_factor < 1.0:
            self.zoom_factor = 1.0
            self.roi_zoom = None
            
        if self.img_result_original is not None:
            self.display_frame(self.img_result_original, update_original=False)

    def reset_zoom(self):
        """Reseta imediatamente o zoom e o ROI para o tamanho original."""
        self.zoom_factor = 1.0
        self.roi_zoom = None
        # Opcional: centraliza os sliders de pan se você os estiver utilizando
        if hasattr(self, 'pan_x_var'):
            self.pan_x_var.set(0.5)
        if hasattr(self, 'pan_y_var'):
            self.pan_y_var.set(0.5)
            
        if self.img_result_original is not None:
            self.display_frame(self.img_result_original, update_original=False)
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Zoom reset to original size.")

    def atualizar_pan_zoom(self, valor=None):
    
        if self.img_result_original is not None:
            self.display_frame(
                self.img_result_original,
                update_original=False
            )

    def on_mouse_wheel(self, event):
        """Trata o zoom via scroll do mouse de forma robusta e multiplataforma."""
        if self.img_result_original is not None:
            # Suporte para Windows e macOS (event.delta)
            if hasattr(event, 'delta') and event.delta != 0:
                if event.delta > 0:
                    self.apply_zoom(1.1)  # Zoom In (Aproximar)
                else:
                    self.apply_zoom(0.9)  # Zoom Out (Afastar)
            
            # Suporte para Linux (event.num 4 = cima, 5 = baixo)
            elif hasattr(event, 'num'):
                if event.num == 4:
                    self.apply_zoom(1.1)
                elif event.num == 5:
                    self.apply_zoom(0.9)

    def on_click_press(self, event):
        if self.img_result_original is not None:
            self.dragging = True
            self.start_x, self.start_y = event.x, event.y

    def on_mouse_drag(self, event):
        pass 

    def on_click_release(self, event):
        if self.dragging and self.img_result_original is not None:
            self.dragging = False
            end_x, end_y = event.x, event.y
            if abs(end_x - self.start_x) > 10 and abs(end_y - self.start_y) > 10:
                self.roi_zoom = (self.start_x, self.start_y, end_x, end_y)
                self.update_zoom_view(is_roi=True)

    def toggle_zoom_hover(self):
        """Alterna o estado do zoom por hover do mouse entre Ligado e Desligado."""
        self.zoom_hover_enabled = not self.zoom_hover_enabled
        
        if self.zoom_hover_enabled:
            self.btn_toggle_zoom.configure(text="🔍 Hover: ON", fg_color="#28a745") # Verde quando ativo
            self.lbl_status.configure(text="Mouse hover zoom enabled.")
        else:
            self.btn_toggle_zoom.configure(text="🔍 Hover: OFF", fg_color="#444444") # Cinza quando inativo
            self.hide_zoom_window() # Garante que a lupa feche imediatamente se estiver aberta
            self.lbl_status.configure(text="Mouse hover zoom disabled.")

    def update_zoom_view(self, is_roi=False):
        # A lógica de recorte foi movida de forma segura para o display_frame.
        # Aqui, apenas avisamos a interface para atualizar com os dados recentes.
        if self.img_result_original is not None:
            self.display_frame(self.img_result_original, update_original=False)

    def display_frame(self, frame, update_original=True):
        if frame is None:
            return

        # Atualiza posição do slider com base no frame atual do vídeo
        if self.cap and hasattr(self, 'video_slider_var'):
            current_idx = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
            self.video_slider_var.set(current_idx)

        # Preserva o frame original sem resetar o estado dos zooms
        if update_original:
            self.img_result_original = frame.copy()

        # Prevenção de segurança para atributos de zoom
        if not hasattr(self, 'zoom_factor'): 
            self.zoom_factor = 1.0
        if not hasattr(self, 'roi_zoom'): 
            self.roi_zoom = None

                # --- RECORTE COM POSIÇÃO CONTROLADA PELOS SLIDERS ---
        h, w = frame.shape[:2]

        if not hasattr(self, "pan_x_var"):
            self.pan_x_var = tk.DoubleVar(value=0.5)
            self.pan_y_var = tk.DoubleVar(value=0.5)

        if self.zoom_factor > 1.0:
            new_w = max(1, int(w / self.zoom_factor))
            new_h = max(1, int(h / self.zoom_factor))

            # Limites máximos de deslocamento
            max_x = w - new_w
            max_y = h - new_h

            # Posição relativa controlada pelos sliders
            x1 = int(self.pan_x_var.get() * max_x)
            y1 = int(self.pan_y_var.get() * max_y)

            x1 = max(0, min(x1, max_x))
            y1 = max(0, min(y1, max_y))

            frame = frame[y1:y1 + new_h, x1:x1 + new_w]

        elif self.roi_zoom is not None:
            x1, y1, x2, y2 = self.roi_zoom

            x1, x2 = sorted((int(x1), int(x2)))
            y1, y2 = sorted((int(y1), int(y2)))

            if x2 > x1 and y2 > y1:
                frame = frame[y1:y2, x1:x2]
        # ====================================================

        # Atualiza dimensões após eventual corte
        h, w = frame.shape[:2]
        self.current_vis_img = frame.copy()

        # ====================================================
        # CÁLCULO DILIGENTE DO DIMENSIONAMENTO PROPORCIONAL
        # ====================================================
        # Em vez de ler a janela inteira com `winfo_width()` e usar "magic numbers" (ex: -300px),
        # capturamos diretamente as dimensões disponíveis do container do canvas:
        canvas_w = self.canvas_view.winfo_width()
        canvas_h = self.canvas_view.winfo_height()

        # Fallback robusto se a GUI ainda não tiver sido renderizada na tela
        if canvas_w <= 10 or canvas_h <= 10:
            window_w = max(self.winfo_width(), 800)
            window_h = max(self.winfo_height(), 600)
            max_allowed_w = max(window_w - 300, 400)
            max_allowed_h = max(window_h - 250, 300)
        else:
            max_allowed_w = canvas_w
            max_allowed_h = canvas_h

        # Calcula a escala exata mantendo o Aspect Ratio sem distorcer o vídeo/imagem
        ratio = min(max_allowed_w / w, max_allowed_h / h)
        new_w = max(1, int(w * ratio))
        new_h = max(1, int(h * ratio))
        new_size = (new_w, new_h)

        # ====================================================
        # RENDERIZAÇÃO NO CUSTOMTKINTER
        # ====================================================
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(frame_rgb)
        
        img_tk = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=new_size)
        
        self.canvas_view.configure(image=img_tk, text="")
        self.canvas_view.image = img_tk

    def on_mouse_move(self, event):
       # --- ADICIONE ESTA VERIFICAÇÃO NO INÍCIO DO MÉTODO ---
        if not getattr(self, 'zoom_hover_enabled', False) or self.img_result_original is None:
            return
        # -----------------------------------------------------

        # --- CÁLCULO DE COORDENADAS ABSOLUTAS (Para evitar o pisca-pisca) ---
        # Calculamos a posição do mouse em relação ao Canvas, não ao 'event'
        # Isso evita que o x,y mude quando o mouse entra na label do zoom
        mx = self.canvas_view.winfo_pointerx() - self.canvas_view.winfo_rootx()
        my = self.canvas_view.winfo_pointery() - self.canvas_view.winfo_rooty()

        img = self.img_result_original
        h_orig, w_orig = img.shape[:2]
        tw = self.canvas_view.winfo_width()
        th = self.canvas_view.winfo_height()

        # Mapeamento para a imagem original usando as coordenadas calculadas
        raw_x = int(mx * (w_orig / tw))
        raw_y = int(my * (h_orig / th))

        # Recorte (ROI)
        z_size = int(self.zoom_window_size / self.magnification)
        x1 = max(0, raw_x - z_size // 2)
        y1 = max(0, raw_y - z_size // 2)
        x2 = min(w_orig, x1 + z_size)
        y2 = min(h_orig, y1 + z_size)

        crop = img[y1:y2, x1:x2]
        if crop.size == 0: return
        
        crop_resiz = cv2.resize(crop, (self.zoom_window_size, self.zoom_window_size))
        crop_rgb = cv2.cvtColor(crop_resiz, cv2.COLOR_BGR2RGB)
        img_tk = ImageTk.PhotoImage(Image.fromarray(crop_rgb))

        if self.zoom_label is None:
            # Criamos a label vinculada ao canvas
            self.zoom_label = tk.Label(self.canvas_view, image=img_tk, bd=1, relief="solid")
            self.zoom_label.image = img_tk
            
            # --- SOLUÇÃO PARA NÃO SUMIR ---
            # Fazemos a própria label ignorar os eventos de mouse, 
            # ou repassar o movimento para esta mesma função
            self.zoom_label.bind("<Motion>", self.on_mouse_move)
        else:
            self.zoom_label.configure(image=img_tk)
            self.zoom_label.image = img_tk

        # Posicionamento centralizado
        offset = self.zoom_window_size // 2
        new_x = mx - offset
        new_y = my - offset

        # Move a janela
        self.zoom_label.place(x=new_x, y=new_y)
        
        # Garante que ela fique no topo mas não capture o foco
        self.zoom_label.lift()

    def hide_zoom_window(self, event=None):
        """Esconde a lupa apenas se o mouse realmente sair da área do Canvas."""
        if self.zoom_label:
            # Verifica se o mouse ainda está dentro dos limites do canvas_view
            mx = self.canvas_view.winfo_pointerx() - self.canvas_view.winfo_rootx()
            my = self.canvas_view.winfo_pointery() - self.canvas_view.winfo_rooty()
            tw = self.canvas_view.winfo_width()
            th = self.canvas_view.winfo_height()
            
            # Se o mouse ainda estiver dentro da área, não destrói a lupa
            if 0 <= mx <= tw and 0 <= my <= th:
                return
                
            self.zoom_label.destroy()
            self.zoom_label = None
