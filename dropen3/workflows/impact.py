"""Impact workflows with bounded frame and baseline selection previews."""
from ..ui.appearance import font, tk_label, tk_button, tk_entry

from ..compat import *
from ..science.legacy_methods import *
from ..ui.binary_viewer import (show_binary_preview, close_binary_preview,
                                close_all_binary_previews)
from ..ui.tooltip import Tooltip
from ..ui.branding import show_branded_preview, apply_highgui_icon, configure_child_window, position_child_window
from .spray_tracking import associate_global_droplets
from .wls_runtime import schedule_workflow_frame
from ..ui.frame_picker import FramePicker, SEEK_EVENT
from ..ui.guidance import BASE_CONFIRM, BACKGROUND, MANUAL_BASE
from ..ui.navigation import frame_direction, step_index
from ..ui.stage_selection import select_video_setup


class ImpactMixin:
    def run_analise_impacto_tres(self):
        """Método 3 com seleção manual de frame de referência, baseline e barra de progresso."""
        metodo_atual = "DROP_TERCEIRO" 
        if self.ultimo_metodo_selecionado != metodo_atual:
            for item in self.tree.get_children(): self.tree.delete(item)
            self.ultimo_metodo_selecionado = metodo_atual
        
       # path = filedialog.askopenfilename(filetypes=[("Vídeos", "*.avi *.mp4"), ("Todos", "*.*")])
       # if not path: return
       # self.video_path = path
        
        path = self.get_or_load_media(is_video=True)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        # --- CARREGA PARÂMETROS FÍSICOS ---
        self.params = self.configurar_parametros_velocidade()
        
        cap_config = cv2.VideoCapture(path)
        total = int(cap_config.get(cv2.CAP_PROP_FRAME_COUNT))
        selected = select_video_setup(self, cap_config,
                                      background=True, confirm_baseline=True,
                                      scrub_baseline=True, extend_line=False)
        if selected is None:
            cap_config.release()
            return
        idx, reference_frame, frame_ref, base_points, _selected_roi = selected
        self.background_gray = cv2.cvtColor(reference_frame, cv2.COLOR_BGR2GRAY)
        self.pts_base = list(base_points)

        self.limite_y_base = (self.pts_base[0][1] + self.pts_base[1][1]) / 2
        close_all_binary_previews(self)
        cv2.destroyAllWindows()
        cap_config.release()

        # --- 3. Inicialização do Processamento ---
        self.cap_vel = cv2.VideoCapture(path)
        self.current_mode = "DROP"
        self.params.update({
            "min_area": 300,
            "fps_real": self.params.get("fps_real", 10000)
        })
        
        self.data = {
            "history_pos": [], 
            "diam_pre": 1.0, 
            "tempos": [], 
            "posicoes": [], 
            "areas_queda": [],
            "last_diam_val": None,
            "max_w_px": 0
        }
        self.frame_id = 0
        self.impacto_detectado = False
        self.vel_active = True
        self.analysis_active = True
        
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Baseline defined. Starting Third Method analysis...")
            if not hasattr(self, 'progress_bar'):
                parent_frame = self.lbl_status.master 
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=10)

        if hasattr(self, 'progress_bar'):
            self.progress_bar.set(0)

        self.update_idletasks()
        self.processar_frame_impacto_tres()

    def processar_frame_impacto_tres(self):
        """Loop de processamento do Método 3 com barra de progresso e cálculo de velocidade idêntico ao Método 4."""
        
        if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
                     
            # Mantém a janela binária viva e atualizada se o usuário quiser inspecioná-la pausada
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get() and hasattr(self, 'ultimo_bin_img'):
                window_name = "Binary Video Impact"
                # VERIFICAÇÃO DE SEGURANÇA: Garante que a imagem não é None e tem tamanho válido
                if self.ultimo_bin_img is not None and self.ultimo_bin_img.size > 0:
                    h_bin, w_bin = self.ultimo_bin_img.shape[:2]
                    if w_bin > 0 and h_bin > 0:
                        try:
                            show_binary_preview(self, window_name, self.ultimo_bin_img)
                            
                        except cv2.error:
                            pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact")
                except cv2.error:
                    pass
                        
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            schedule_workflow_frame(self, 100, self.processar_frame_impacto_tres)
            return
        
        #if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
         #   return

        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Impact analysis in progress...")
            if not hasattr(self, 'progress_bar'):
                parent_frame = self.lbl_status.master
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=5)

        p, d = self.params, self.data
        ret, frame = self.cap_vel.read()
        # Binary panel recording v1
        if ret:
            from dropen3.workflows.binary_panel_cache import begin_binary_frame
            begin_binary_frame(self, self.cap_vel, 0)
        # Impact frame overlay replay v2
        from .impact_overlay_layers import OverlayRecorder
        from .impact_frame_overlays import remember_impact_overlays
        _panel_recorder = OverlayRecorder(frame if ret else None)
        
        if not ret:
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Impact analysis completed!")
            # --- ADICIONE ESTE BLOCO PARA FECHAR A JANELA AO TÉRMINO ---
            try:
                close_binary_preview(self, "Binary Video Impact")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
            self._analysis_paused = False
            self._sync_analysis_play_button()
            # ------------------------------------------------------------
            if len(d["posicoes"]) > 2:
                tempos = np.array(d["tempos"])
                pos_m = (np.array(d["posicoes"]) * p["escala"]) / 1000.0
                n_frames_impacto = min(8, len(pos_m))
                tempos_fim = tempos[-n_frames_impacto:]
                pos_m_fim = pos_m[-n_frames_impacto:]
                v_impacto, _ = np.polyfit(tempos_fim, pos_m_fim, 1)
                v_abs = abs(v_impacto)
                d_medio_mm = d["diam_pre"] if d["diam_pre"] > 0 else 1.0
                d_m = d_medio_mm / 1000.0
                
                re = (p["densidade"] * v_abs * d_m) / p["viscosidade"]
                we = (p["densidade"] * (v_abs**2) * d_m) / p["tensao"]
                oh = p["viscosidade"] / np.sqrt(p["densidade"] * p["tensao"] * d_m)
                area_med_px2 = sum(d["areas_queda"]) / len(d["areas_queda"]) if d["areas_queda"] else 0
                
                self.mostrar_resultados_adimensionais(v_abs, d_medio_mm, re, we, oh, area_med_px2)

            self.cap_vel.release()
            self.vel_active = False
            return

        total_frames = int(self.cap_vel.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames > 0 and hasattr(self, 'progress_bar'):
            progresso = self.frame_id / total_frames
            self.progress_bar.set(progresso)

            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(
                    text=f"Impact analysis in progress... {int(progresso * 100)}%"
                )

            if self.frame_id % 5 == 0 or self.frame_id == total_frames:
                self.update_idletasks()

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mask = self.robust_segmentation(gray, self.background_gray)
        mask[int(self.limite_y_base):, :] = 0
        
        # --- ADICIONE ESTE BLOCO PARA EXIBIR O VÍDEO BINÁRIO ---
        if mask is not None:
            self.ultimo_bin_img = mask.copy()
            from dropen3.workflows.binary_panel_cache import remember_binary_mask
            remember_binary_mask(self, self.cap_vel, self.ultimo_bin_img)
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact"
                try:
                    show_binary_preview(self, window_name, mask)
                    
                except cv2.error:
                    pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact")
                except cv2.error:
                    pass
        # -------------------------------------------------------
        
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if cnts:
            w_img = frame.shape[1]
            c = min(cnts, key=lambda ct: abs(cv2.moments(ct)["m10"]/(cv2.moments(ct)["m00"]+1e-5) - w_img/2))
            
            area_atual_px = cv2.contourArea(c) 
            if area_atual_px > p["min_area"]:
                M = cv2.moments(c)
                if M["m00"] > 0:
                    yc = M["m01"] / M["m00"]
                    xc = M["m10"] / M["m00"]
                else:
                    x_box, y_box, w_box, h_box = cv2.boundingRect(c)
                    yc = y_box + h_box / 2.0
                    xc = x_box + w_box / 2.0

                _, y_topo_box, _, h_box = cv2.boundingRect(c)
                y_base_gota_box = y_topo_box + h_box
                
                thick_cnt = getattr(self, 'thick_impact_contour', 2)
                thick_base = getattr(self, 'thick_impact_baseline', 2)
                thick_hgt = getattr(self, 'thick_impact_height', 2)
                _panel_recorder.draw('baseline', 'line', cv2.line, frame, (0, int(self.limite_y_base)), (w_img, int(self.limite_y_base)), (0, 255, 255), thick_base)

                if not self.impacto_detectado:
                    d["areas_queda"].append(area_atual_px)
                    d["tempos"].append(self.frame_id * p["dt"])
                    d["posicoes"].append(yc)
                    
                    if len(c) >= 5:
                        ellipse = cv2.fitEllipse(c)
                        d["diam_pre"] = ((ellipse[1][0] + ellipse[1][1]) / 2) * p["escala"]
                        _panel_recorder.draw('other', 'ellipse', cv2.ellipse, frame, ellipse, (255, 0, 0), 2)
                    
                    _panel_recorder.draw('other', 'circle', cv2.circle, frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

                    if abs(y_base_gota_box - self.limite_y_base) < 5:
                        self.impacto_detectado = True
                else:
                    hull = cv2.convexHull(c)
                    p_esq = tuple(hull[hull[:, :, 0].argmin()][0])
                    p_dir = tuple(hull[hull[:, :, 0].argmax()][0])
                    
                    diam_pixel = p_dir[0] - p_esq[0]
                    diam_mm = diam_pixel * p["escala"]
                    beta = diam_mm / d["diam_pre"] if d["diam_pre"] > 0 else 0
                    area_mm2 = area_atual_px * (p["escala"]**2)
                    tempo_atual = self.frame_id * p["dt"]

                    p_topo = tuple(hull[hull[:, :, 1].argmin()][0])
                    p_base = tuple(hull[hull[:, :, 1].argmax()][0])
                    
                    altura_pixel = p_base[1] - p_topo[1]
                    altura_mm = altura_pixel * p["escala"]

                    last_d = d.get("last_diam_val")
                    dd_dt = (diam_mm - last_d) / p["dt"] if last_d is not None else 0.0
                    d["last_diam_val"] = diam_mm 

                    _panel_recorder.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 255, 0), thick_cnt)
                    _panel_recorder.draw('base_diameter', 'line', cv2.line, frame, p_esq, p_dir, (0, 0, 255), thick_base)
                    p1_alt = (p_topo[0], p_topo[1])
                    p2_alt = (p_topo[0], p_base[1]) 
                    _panel_recorder.draw('height', 'line', cv2.line, frame, p1_alt, p2_alt, (255, 0, 255), thick_hgt)
                    
                    self.tree.insert("", "end", values=(
                        f"{tempo_atual:.5f}", "-", f"{diam_mm:.3f}", 
                        f"{beta:.3f}", f"{altura_mm:.3f}", 
                        f"{area_mm2:.3f}", f"{dd_dt:.3f}"
                    ))

        remember_impact_overlays(self, self.frame_id, frame, _panel_recorder)
        self.display_frame(frame)
        self.frame_id += 1
        schedule_workflow_frame(self, 1, self.processar_frame_impacto_tres)

    def run_drop_impact_analysis(self):
        """
        Método 4: Análise de impacto sobre a linha de base (sem ROI).
        Aplica as configurações e o fluxo de parâmetros/tabela do Third Method.
        Mede o diâmetro da gota exatamente sobre a linha do chão utilizando segmentação PCO.
        """
        metodo_atual = "DROP_QUARTO" 
        if self.ultimo_metodo_selecionado != metodo_atual:
            for item in self.tree.get_children(): 
                self.tree.delete(item)
            self.ultimo_metodo_selecionado = metodo_atual
        
       # path = filedialog.askopenfilename(filetypes=[("Vídeos", "*.avi *.mp4 *.tif"), ("Todos", "*.*")])
       # if not path: return
       # self.video_path = path
        
        path = self.get_or_load_media(is_video=True)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        # --- CARREGA PARÂMETROS FÍSICOS (Usa a janela nativa do Third Method) ---
        self.params = self.configurar_parametros_velocidade()
        
        cap_config = cv2.VideoCapture(path)
        total = int(cap_config.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0: return
        selected = select_video_setup(self, cap_config,
                                      background=True, confirm_baseline=True,
                                      scrub_baseline=True, extend_line=True)
        if selected is None:
            cap_config.release()
            return
        idx, reference_frame, frame_ref, base_points, _selected_roi = selected
        self.background_gray = cv2.cvtColor(reference_frame, cv2.COLOR_BGR2GRAY)
        self.pts_base = list(base_points)

        x1, y1 = self.pts_base[0]
        x2, y2 = self.pts_base[1]
        if x2 - x1 != 0:
            self.m_base = (y2 - y1) / (x2 - x1)
            self.c_base = y1 - self.m_base * x1
        else:
            self.m_base = 0
            self.c_base = y1 # Fallback para horizontal se os pontos forem iguais no X

        close_all_binary_previews(self)
        cv2.destroyAllWindows()
        cap_config.release()

        # --- 3. Inicialização do Processamento ---
        self.cap_vel = cv2.VideoCapture(path)
        self.current_mode = "DROP"
        
        self.params.update({
            "min_area": 300,
            "fps_real": self.params.get("fps_real", 10000)
        })
        
        self.data = {
            "history_pos": [], 
            "diam_pre": 1.0, 
            "tempos": [], 
            "posicoes": [], 
            "areas_queda": [],
            "last_diam_val": None,
            "max_w_px": 0
        }
        
        self.frame_id = 0
        self.impacto_detectado = False
        self.vel_active = True
        
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Baseline defined. Starting Fourth Method analysis...")
        self.analysis_active = True
        self.vel_active = True
        
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Impact analysis in progress...")    
            # Se a barra de progresso ainda não existir no layout, cria ela agora
            if not hasattr(self, 'progress_bar'):
                # Pega o mesmo container (parent) onde o lbl_status está posicionado
                parent_frame = self.lbl_status.master 
        
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=10)

        # 2. Reseta a barra para 0%
        if hasattr(self, 'progress_bar'):
            self.progress_bar.set(0)

        self.update_idletasks()
        self.processar_frame_impacto_quatro()

    def processar_frame_impacto_quatro(self):
        """Loop de processamento frame a frame sem ROI coletando o diâmetro na base."""
       # if not self.vel_active or self.cap_vel is None: return
        
        if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
            # Mantém a janela binária viva e atualizada se o usuário quiser inspecioná-la pausada
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get() and hasattr(self, 'ultimo_bin_img'):
                window_name = "Binary Video Impact WLS"
                # VERIFICAÇÃO DE SEGURANÇA: Garante que a imagem não é None e tem tamanho válido
                if self.ultimo_bin_img is not None and self.ultimo_bin_img.size > 0:
                    h_bin, w_bin = self.ultimo_bin_img.shape[:2]
                    if w_bin > 0 and h_bin > 0:
                        try:
                            show_binary_preview(self, window_name, self.ultimo_bin_img)
                            
                        except cv2.error:
                            pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact WLS")
                except cv2.error:
                    pass
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            schedule_workflow_frame(self, 100, self.processar_frame_impacto_quatro)
            return
        
        #if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
           # return

        # =========================================================================
        # 1. INICIALIZAÇÃO DA BARRA DE PROGRESSO E STATUS (SE NÃO EXISTIREM)
        # =========================================================================
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Impact analysis in progress...")
            if not hasattr(self, 'progress_bar'):
                parent_frame = self.lbl_status.master
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=5)

        p, d = self.params, self.data
        ret, frame = self.cap_vel.read()
        # Binary panel recording v1
        if ret:
            from dropen3.workflows.binary_panel_cache import begin_binary_frame
            begin_binary_frame(self, self.cap_vel, 0)
        # Impact frame overlay replay v2
        from .impact_overlay_layers import OverlayRecorder
        from .impact_frame_overlays import remember_impact_overlays
        _panel_recorder = OverlayRecorder(frame if ret else None)
        
        if not ret:
            # =====================================================================
            # 2. FIM DO VÍDEO: PREENCHE A BARRA EM 100% E ATUALIZA STATUS
            # =====================================================================
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Impact analysis completed!")
            # --- ADICIONE ESTE BLOCO PARA FECHAR A JANELA AO TÉRMINO ---
            try:
                close_binary_preview(self, "Binary Video Impact WLS")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
            self._analysis_paused = False
            self._sync_analysis_play_button()
            # ------------------------------------------------------------
            if len(d["posicoes"]) > 2:
                tempos = np.array(d["tempos"])
                
                # CORREÇÃO 1: Conversão correta de pixels para metros
                # p["escala"] está em mm/px -> multiplicamos para obter mm, depois dividimos por 1000 para metros.
                pos_m = (np.array(d["posicoes"]) * p["escala"]) / 1000.0
                
                # CORREÇÃO 2: Considera apenas os últimos N frames (ex: últimos 5 a 10 frames) 
                # imediatamente antes do impacto para capturar a velocidade instantânea terminal/de queda.
                n_frames_impacto = min(8, len(pos_m))
                tempos_fim = tempos[-n_frames_impacto:]
                pos_m_fim = pos_m[-n_frames_impacto:]
                
                # Ajuste linear dy/dt nos instantes finais pré-impacto (m/s)
                v_impacto, _ = np.polyfit(tempos_fim, pos_m_fim, 1)
                v_abs = abs(v_impacto)
                
                d_medio_mm = d["diam_pre"] if d["diam_pre"] > 0 else 1.0
                d_m = d_medio_mm / 1000.0
                
                re = (p["densidade"] * v_abs * d_m) / p["viscosidade"]
                we = (p["densidade"] * (v_abs**2) * d_m) / p["tensao"]
                oh = p["viscosidade"] / np.sqrt(p["densidade"] * p["tensao"] * d_m)
                area_med_px2 = sum(d["areas_queda"]) / len(d["areas_queda"]) if d["areas_queda"] else 0
                
                self.mostrar_resultados_adimensionais(v_abs, d_medio_mm, re, we, oh, area_med_px2)

            self.cap_vel.release()
            self.vel_active = False
            return

        # =========================================================================
        # 3. ATUALIZAÇÃO RECORRENTE DA BARRA E STATUS A CADA FRAME
        # =========================================================================
        total_frames = int(self.cap_vel.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames > 0 and hasattr(self, 'progress_bar'):
            progresso = self.frame_id / total_frames
            self.progress_bar.set(progresso)

            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(
                    text=f"Impact analysis in progress... {int(progresso * 100)}% (Frame: {self.frame_id}/{total_frames})"
                )

            # Redesenha a GUI a cada 5 frames para manter o visual fluido sem perder desempenho
            if self.frame_id % 5 == 0 or self.frame_id == total_frames:
                self.update_idletasks()
        # =========================================================================

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        if hasattr(self, 'background_gray') and self.background_gray is not None:
            if gray.shape == self.background_gray.shape:
                diff = cv2.absdiff(gray, self.background_gray)
                clean = cv2.bilateralFilter(diff, 5, 75, 75)
                
                limiar_atual = getattr(self, 'threshold_impact', 30)
                
                # --- VERIFICA SE O OTSU ESTÁ HABILITADO NO MENU ---
                usar_otsu = True
                if hasattr(self, 'use_otsu_var'):
                    usar_otsu = self.use_otsu_var.get()
                    
                if usar_otsu:
                    # Com Otsu (o valor do slider serve de base/limite e o OpenCV otimiza)
                    _, mask = cv2.threshold(clean, limiar_atual, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                else:
                    # Apenas o limiar manual puro do slider (sem Otsu)
                    _, mask = cv2.threshold(clean, limiar_atual, 255, cv2.THRESH_BINARY)
                # --- APLICA A MORFOLOGIA AQUI (Com Background) ---
                if hasattr(self, 'aplicar_morfologia'):
                    mask = self.aplicar_morfologia(mask)    
            else:
                clean = cv2.bilateralFilter(frame, 5, 75, 75)
                gray_clean = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
                _, mask = cv2.threshold(gray_clean, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # --- APLICA A MORFOLOGIA AQUI (Fallback de Formato) ---
                if hasattr(self, 'aplicar_morfologia'):
                    mask = self.aplicar_morfologia(mask)
        else:
            clean = cv2.bilateralFilter(frame, 5, 75, 75)
            gray_clean = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
            _, mask = cv2.threshold(gray_clean, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # --- APLICA A MORFOLOGIA AQUI (Sem Background) ---
            if hasattr(self, 'aplicar_morfologia'):
                mask = self.aplicar_morfologia(mask)
        # --- CORREÇÃO: Remove objetos abaixo da linha inclinada gerando uma máscara dinâmica ---
        h_img, w_img = frame.shape[:2]
        for x in range(w_img):
            y_limite = int(self.m_base * x + self.c_base)
            if 0 <= y_limite < h_img:
                mask[y_limite:, x] = 0
        # --- ADICIONE ESTE BLOCO PARA EXIBIR O VÍDEO BINÁRIO ---
        if mask is not None:
            self.ultimo_bin_img = mask.copy()
            from dropen3.workflows.binary_panel_cache import remember_binary_mask
            remember_binary_mask(self, self.cap_vel, self.ultimo_bin_img)
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact WLS"
                try:
                    show_binary_preview(self, window_name, mask)
                    
                except cv2.error:
                    pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact WLS")
                except cv2.error:
                    pass
        # -------------------------------------------------------
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        thick_cnt = getattr(self, 'thick_impact_contour', 2)
        thick_base = getattr(self, 'thick_impact_baseline', 2)
        thick_hgt = getattr(self, 'thick_impact_height', 2)
        # --- CORREÇÃO: Desenhar a linha inclinada estendida de referência ---
        pt_inicio = (0, int(self.c_base))
        pt_fim = (w_img, int(self.m_base * w_img + self.c_base))
        _panel_recorder.draw('baseline', 'line', cv2.line, frame, pt_inicio, pt_fim, (0, 255, 255), thick_base)

        if cnts:
            c = min(cnts, key=lambda ct: abs(cv2.moments(ct)["m10"]/(cv2.moments(ct)["m00"]+1e-5) - w_img/2))
            area_atual_px = cv2.contourArea(c) 
            
            if area_atual_px > p["min_area"]:
                # Cálculo do centro de massa (centroide) via Momentos da imagem
                M = cv2.moments(c)
                if M["m00"] > 0:
                    yc = M["m01"] / M["m00"]
                    xc = M["m10"] / M["m00"]
                else:
                    x_box, y_box, w_box, h_box = cv2.boundingRect(c)
                    yc = y_box + h_box / 2.0
                    xc = x_box + w_box / 2.0

                x_box, y_topo_box, w_box, h_box = cv2.boundingRect(c)
                y_base_gota_box = y_topo_box + h_box
                
                hull = cv2.convexHull(c)
                
                # Para saber a distância até a reta inclinada no centro do bounding box
                x_centro_box = x_box + w_box // 2
                y_limite_centro = self.m_base * x_centro_box + self.c_base

                # 1. --- FASE ANTES DO TOQUE (QUEDA LIVRE) ---
                if not self.impacto_detectado:
                    d["areas_queda"].append(area_atual_px)
                    d["tempos"].append(self.frame_id * p["dt"])
                    # CORREÇÃO: Armazena o Centro de Massa (yc) em pixels para posterior derivação precisa
                    d["posicoes"].append(yc)
                    
                    if len(c) >= 5:
                        ellipse = cv2.fitEllipse(c)
                        d["diam_pre"] = ((ellipse[1][0] + ellipse[1][1]) / 2) * p["escala"]
                        _panel_recorder.draw('other', 'ellipse', cv2.ellipse, frame, ellipse, (255, 0, 0), 2)
                    
                    # Desenha o Centroide na imagem durante a queda livre
                    _panel_recorder.draw('other', 'circle', cv2.circle, frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

                    # Se aproximou da reta inclinada, muda o estado
                    if abs(y_base_gota_box - y_limite_centro) < 5:
                        self.impacto_detectado = True
                        
                # 2. --- FASE DE IMPACTO E ESPALHAMENTO ---
                else:
                    
                    hull = cv2.convexHull(c)

                    # 1. Pega os extremos absolutos da esquerda e direita do hull (largura máxima)
                    p_esq_hull = tuple(hull[hull[:, :, 0].argmin()][0])
                    p_dir_hull = tuple(hull[hull[:, :, 0].argmax()][0])

                    # 2. Verifica se a gota está efetivamente tocando a linha de base
                    # Pegamos o ponto mais baixo (y máximo) do hull
                    p_baixo_hull = tuple(hull[hull[:, :, 1].argmax()][0])
                    y_esperado_base = self.m_base * p_baixo_hull[0] + self.c_base

                    # Condição de contato: A parte inferior do hull deve estar próxima da linha de base (ex: tolerância <= 15 pixels)
                    esta_tocando = abs(p_baixo_hull[1] - y_esperado_base) <= 15

                    # 3. Só captura e desenha se estiver tocando a base
                    if esta_tocando:
                        # Distância Euclidiana real entre os extremos do hull
                        diam_pixel_hull = np.sqrt((p_dir_hull[0] - p_esq_hull[0])**2 + (p_dir_hull[1] - p_esq_hull[1])**2)
                        diam_mm_hull = diam_pixel_hull * p["escala"]
                        beta_hull = diam_mm_hull / d["diam_pre"] if d["diam_pre"] > 0 else 0
                        
                        # Desenha a linha azul conectando os extremos reais da gota na altura natural deles
                        _panel_recorder.draw('envelope_diameter', 'line', cv2.line, frame, p_esq_hull, p_dir_hull, (255, 0, 0), 2)
                    else:
                        # Se não estiver tocando a base (ex: ainda caindo ou rebatendo para cima), reseta/ignora
                        diam_mm_hull = 0.0
                        beta_hull = 0.0
                    
                    # --- CORREÇÃO: Filtra pontos que estão próximos à reta inclinada (distância vertical <= 3px) ---
                    pts_na_base = []
                    for pt in c:
                        px, py = pt[0][0], pt[0][1]
                        y_esperado = self.m_base * px + self.c_base
                        if abs(py - y_esperado) <= 3:
                            pts_na_base.append((px, int(y_esperado)))
                    
                    if len(pts_na_base) >= 2:
                        # Ordena pelo eixo X para pegar as extremidades esquerda e direita
                        pts_na_base = sorted(pts_na_base, key=lambda pt: pt[0])
                        p_esq = pts_na_base[0]
                        p_dir = pts_na_base[-1]
                        
                        # Distância Euclidiana real entre os dois pontos da reta inclinada
                        diam_pixel = np.sqrt((p_dir[0] - p_esq[0])**2 + (p_dir[1] - p_esq[1])**2)
                        
                        diam_mm = diam_pixel * p["escala"]
                        beta = diam_mm / d["diam_pre"] if d["diam_pre"] > 0 else 0
                        area_mm2 = area_atual_px * (p["escala"]**2)
                        tempo_atual = self.frame_id * p["dt"]

                        # Altura Vertical Intrínseca (Distância do topo até a reta base)
                        p_topo = tuple(hull[hull[:, :, 1].argmin()][0])
                        y_base_no_x_topo = self.m_base * p_topo[0] + self.c_base
                        altura_pixel = abs(y_base_no_x_topo - p_topo[1])
                        altura_mm = altura_pixel * p["escala"]

                        last_d = d.get("last_diam_val")
                        dd_dt = (diam_mm - last_d) / p["dt"] if last_d is not None else 0.0
                        d["last_diam_val"] = diam_mm 

                        if diam_pixel > d["max_w_px"]:
                            d["max_w_px"] = diam_pixel

                        # Desenhos dinâmicos ajustados para inclinação
                        _panel_recorder.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 255, 0), thick_cnt)
                        _panel_recorder.draw('base_diameter', 'line', cv2.line, frame, p_esq, p_dir, (0, 0, 255), thick_base)  # Linha de contato real (Vermelha)
                        _panel_recorder.draw('height', 'line', cv2.line, frame, p_topo, (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), thick_hgt) # Altura perpendicular/vertical (Magenta)
                        
                        self.tree.insert("", "end", values=(
                            f"{tempo_atual:.5f}", 
                            "-", 
                            f"{diam_mm:.3f}", 
                            f"{beta:.3f}", 
                            f"{altura_mm:.3f}", 
                            f"{diam_mm_hull:.3f}", 
                            f"{dd_dt:.3f}"
                        ))
                    else:
                        diam_mm = 0.0
                        beta = 0.0
                        tempo_atual = self.frame_id * p["dt"]
                        d["last_diam_val"] = None

                        _panel_recorder.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 0, 255), 1)
                        
                        self.tree.insert("", "end", values=(
                            f"{tempo_atual:.5f}", 
                            "-", 
                            "0.000", 
                            "0.000", 
                            "-", 
                            "-", 
                            "-"
                        ))

        remember_impact_overlays(self, self.frame_id, frame, _panel_recorder)
        self.display_frame(frame, update_original=True)
        self.frame_id += 1
        schedule_workflow_frame(self, 1, self.processar_frame_impacto_quatro)

    def run_spray_and_impact_analysis(self):
        """
        Inicia a análise simultânea focada no spray/cone abaixo da baseline (com rastreamento único de gotas)
        e na análise de impacto sobre a linha de base (espalhamento, diâmetro de contato e parâmetros adimensionais).
        """
        metodo_atual = "SPRAY_E_IMPACTO" 
        if self.ultimo_metodo_selecionado != metodo_atual:
            for item in self.tree.get_children(): 
                self.tree.delete(item)
            self.ultimo_metodo_selecionado = metodo_atual
        
       # path = filedialog.askopenfilename(filetypes=[("Vídeos", "*.avi *.mp4 *.tif"), ("Todos", "*.*")])
       # if not path: 
       #     return
       # self.video_path = path
        
        path = self.get_or_load_media(is_video=True)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        self.params = self.configurar_parametros_velocidade()
        
        cap_config = cv2.VideoCapture(path)
        total = int(cap_config.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0: 
            cap_config.release()
            return
        selected = select_video_setup(self, cap_config,
                                      background=True, confirm_baseline=True,
                                      scrub_baseline=True, extend_line=True)
        if selected is None:
            cap_config.release()
            return
        idx, reference_frame, frame_ref, base_points, _selected_roi = selected
        self.background_gray = cv2.cvtColor(reference_frame, cv2.COLOR_BGR2GRAY)
        self.pts_base = list(base_points)

        x1, y1 = self.pts_base[0]
        x2, y2 = self.pts_base[1]
        if x2 - x1 != 0:
            self.m_base = (y2 - y1) / (x2 - x1)
            self.c_base = y1 - self.m_base * x1
        else:
            self.m_base = 0
            self.c_base = y1

        close_all_binary_previews(self)
        cv2.destroyAllWindows()
        cap_config.release()

        # --- 3. Configuração das Colunas da Tabela (Unificadas) ---
        colunas_integradas = (
            "frame", "tempo", "gotas_antes", "gotas_depois", "total_gotas", 
            "diam_medio_px", "cone_angulo", "diam_impacto_mm", "fator_espalhamento", 
            "altura_mm", "area_mm2", "taxa_deformacao"
        )
        self.tree.configure(columns=colunas_integradas)
        for col in colunas_integradas:
            self.tree.heading(col, text=col.replace("_", " ").title())
            self.tree.column(col, width=100, anchor="center")

        # Atualiza parâmetros físicos para o impacto
        self.params.update({
            "min_area": 300,
            "fps_real": self.params.get("fps_real", 10000)
        })

        self.cap_vel = cv2.VideoCapture(path)
        self.current_mode = "SPRAY_IMPACT"
        
        # Dicionário de dados unificado para ambas as análises
        self.data = {
            "tempos": [], 
            "spray_angles": [], 
            "droplet_counts": [],
            "size_distributions": [],
            "history_pos": [], 
            "diam_pre": 1.0, 
            "posicoes": [], 
            "areas_queda": [],
            "last_diam_val": None,
            "max_w_px": 0
        }
        
        # Inicialização do Rastreador de Gotas Abaixo da Baseline
        self.next_droplet_id = 0
        self.active_droplets = {}      
        self.counted_droplet_ids = set() 

        self.frame_id = 0
        self.impacto_detectado = False
        self.analysis_active = True
        self.vel_active = True
        
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Baseline set. Running simultaneous spray and impact analysis...")
            
        # Barra de progresso
        parent_frame = self.lbl_status.master if hasattr(self, 'lbl_status') else self
        if not hasattr(self, 'progress_bar'):
            self.progress_bar = ctk.CTkProgressBar(parent_frame)
            self.progress_bar.pack(side="top", fill="x", padx=10, pady=5)
        self.progress_bar.set(0)

        self.update_idletasks()
        self.processar_frame_simultaneo()

    def processar_frame_simultaneo(self):
        """Processa a análise simultânea de spray (contagem única/cone) e impacto de gota sobre a baseline."""
        
        if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
            # Mantém a janela binária viva e atualizada se o usuário quiser inspecioná-la pausada
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get() and hasattr(self, 'ultimo_bin_img'):
                window_name = "Binary Video Impact Spray"
                # VERIFICAÇÃO DE SEGURANÇA: Garante que a imagem não é None e tem tamanho válido
                if self.ultimo_bin_img is not None and self.ultimo_bin_img.size > 0:
                    h_bin, w_bin = self.ultimo_bin_img.shape[:2]
                    if w_bin > 0 and h_bin > 0:
                        try:
                            show_binary_preview(self, window_name, self.ultimo_bin_img)
                            
                        except cv2.error:
                            pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact Spray")
                except cv2.error:
                    pass
            
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            schedule_workflow_frame(self, 100, self.processar_frame_simultaneo)
            return
        
        
        
        #if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
          #  return

        p, d = self.params, self.data
        ret, frame = self.cap_vel.read()
        # Binary panel recording v1
        if ret:
            from dropen3.workflows.binary_panel_cache import begin_binary_frame
            begin_binary_frame(self, self.cap_vel, 0)
        # Impact overlay recording v1
        from .impact_overlay_layers import OverlayRecorder, store_spray_layers
        _impact_overlays = OverlayRecorder(frame if ret else None)
        
        total_frames = int(self.cap_vel.get(cv2.CAP_PROP_FRAME_COUNT)) if self.cap_vel else 0
        if not ret:
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Simultaneous spray and impact analysis completed!")
            # --- ADICIONE ESTE BLOCO PARA FECHAR A JANELA AO TÉRMINO ---
            try:
                close_binary_preview(self, "Binary Video Impact Spray")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
            self._analysis_paused = False
            self._sync_analysis_play_button()
            # ------------------------------------------------------------
            # Cálculo final da velocidade e adimensionais de impacto se aplicável
            if len(d["posicoes"]) > 2:
                tempos = np.array(d["tempos"])
                pos_m = (np.array(d["posicoes"]) * p["escala"]) / 1000.0
                n_frames_impacto = min(8, len(pos_m))
                tempos_fim = tempos[-n_frames_impacto:]
                pos_m_fim = pos_m[-n_frames_impacto:]
                
                v_impacto, _ = np.polyfit(tempos_fim, pos_m_fim, 1)
                v_abs = abs(v_impacto)
                
                d_medio_mm = d["diam_pre"] if d["diam_pre"] > 0 else 1.0
                d_m = d_medio_mm / 1000.0
                
                re = (p["densidade"] * v_abs * d_m) / p["viscosidade"]
                we = (p["densidade"] * (v_abs**2) * d_m) / p["tensao"]
                oh = p["viscosidade"] / np.sqrt(p["densidade"] * p["tensao"] * d_m)
                area_med_px2 = sum(d["areas_queda"]) / len(d["areas_queda"]) if d["areas_queda"] else 0
                
                self.mostrar_resultados_adimensionais(v_abs, d_medio_mm, re, we, oh, area_med_px2)

            self.cap_vel.release()
            self.vel_active = False
            return

        # Atualização da barra de progresso
        if total_frames > 0 and hasattr(self, 'progress_bar'):
            progresso = self.frame_id / total_frames
            self.progress_bar.set(progresso)
            if hasattr(self, 'lbl_status') and self.frame_id % 5 == 0:
                self.lbl_status.configure(text=f"Simultaneous analysis in progress... {int(progresso * 100)}% (Frame: {self.frame_id}/{total_frames})")

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        h_img, w_img = frame.shape[:2]
        
        # --- Processamento Spray (Com suporte ao controle de Threshold e Otsu) ---
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        limiar_atual = getattr(self, 'threshold_impact', 30)
        
        usar_otsu = True
        if hasattr(self, 'use_otsu_var'):
            usar_otsu = self.use_otsu_var.get()

        if usar_otsu:
            _, mask_otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
           
            if hasattr(self, 'aplicar_morfologia'):
                mask_otsu = self.aplicar_morfologia(mask_otsu)
        else:
            _, mask_otsu = cv2.threshold(blur, limiar_atual, 255, cv2.THRESH_BINARY_INV)
           
            if hasattr(self, 'aplicar_morfologia'):
                mask_otsu = self.aplicar_morfologia(mask_otsu)

        thresh_val = max(50, int(limiar_atual * 2))
        _, mask_fixed = cv2.threshold(blur, thresh_val, 255, cv2.THRESH_BINARY_INV)
        mask_spray = cv2.bitwise_or(mask_otsu, mask_fixed)

        m_base = getattr(self, 'm_base', 0)
        c_base = getattr(self, 'c_base', 0)
        pt_inicio = (0, int(c_base))
        pt_fim = (w_img, int(m_base * w_img + c_base))
        _impact_overlays.draw('baseline', 'line', cv2.line, frame, pt_inicio, pt_fim, (0, 255, 255), 2)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask_spray = cv2.morphologyEx(mask_spray, cv2.MORPH_OPEN, kernel, iterations=1)
        
        cnts_spray, _ = cv2.findContours(mask_spray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        gotas_antes = 0  
        diâmetros_gotas = []
        current_centroids_abaixo = []
        
        # --- ETAPA 4: Lista estruturada auxiliar para armazenar dados detalhados das gotas abaixo da baseline ---
        current_detected_droplets = []

        gotas_abaixo_todos = []

        min_area_gota = 3  
        max_area_gota = 3000

        for c in cnts_spray:
            area = cv2.contourArea(c)
            if min_area_gota < area < max_area_gota:
                M = cv2.moments(c)
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                else:
                    x_b, y_b, w_b, h_b = cv2.boundingRect(c)
                    cx, cy = x_b + w_b // 2, y_b + h_b // 2

                y_baseline_no_x = m_base * cx + c_base
                diam_eq = 2.0 * math.sqrt(area / math.pi)
                diâmetros_gotas.append(diam_eq)

                if cy < y_baseline_no_x:
                    gotas_antes += 1
                    _impact_overlays.draw('secondary_above', 'drawContours', cv2.drawContours, frame, [c], -1, (0, 255, 0), 1)
                else:
                    _impact_overlays.draw('secondary_below', 'drawContours', cv2.drawContours, frame, [c], -1, (0, 0, 255), 1)
                    current_centroids_abaixo.append((cx, cy))
                    
                    # --- ETAPA 4: Coleta e cálculo do diâmetro em pixels e milímetros para a segunda aba ---
                    diam_px_sec = diam_eq
                    diam_mm_sec = diam_px_sec * p["escala"]
                    current_detected_droplets.append({
                        'pos': (cx, cy),
                        'diam_px': diam_px_sec,
                        'diam_mm': diam_mm_sec
                    })
                    
                    for pt_c in c:
                        gotas_abaixo_todos.append((pt_c[0][0], pt_c[0][1]))

                _impact_overlays.draw('secondary_centers', 'circle', cv2.circle, frame, (cx, cy), 1, (255, 0, 0), -1)

        use_global = getattr(self, 'spray_global_matching', None)
        if use_global is None or use_global.get():
            # Collaborator's global Hungarian association is now the default.
            # This can change persistent IDs and downstream plots.
            self.active_droplets, self.next_droplet_id = associate_global_droplets(
                self.active_droplets, current_detected_droplets, self.next_droplet_id,
                max_distance=45.0)
        else:
            # Historical greedy association remains available for comparison.
            max_dist_matching = 45  
            updated_active_droplets = {}
            matched_current_indices = set()

            for drop_id, prev_data in self.active_droplets.items():
                # Compatibilidade caso active_droplets guarde tupla antiga ou dicionário novo da etapa 4
                prev_pt = prev_data['pos'] if isinstance(prev_data, dict) else prev_data
            
                best_idx = -1
                min_dist = float('inf')
                for idx_c, curr_data in enumerate(current_detected_droplets):
                    if idx_c in matched_current_indices:
                        continue
                    curr_pt = curr_data['pos']
                    dist = math.hypot(curr_pt[0] - prev_pt[0], curr_pt[1] - prev_pt[1])
                    if dist < min_dist and dist < max_dist_matching:
                        min_dist = dist
                        best_idx = idx_c
            
                if best_idx != -1:
                    updated_active_droplets[drop_id] = current_detected_droplets[best_idx]
                    matched_current_indices.add(best_idx)

            for idx_c, curr_data in enumerate(current_detected_droplets):
                if idx_c not in matched_current_indices:
                    new_id = self.next_droplet_id
                    self.next_droplet_id += 1
                    updated_active_droplets[new_id] = curr_data

            self.active_droplets = updated_active_droplets
        gotas_depois = len(self.active_droplets)  
        total_gotas = gotas_antes + gotas_depois

        cone_angulo = 0.0
        if gotas_abaixo_todos:
            pts_array = np.array(gotas_abaixo_todos, dtype=np.int32)
            hull_spray = cv2.convexHull(pts_array)
            _impact_overlays.draw('spray_hull', 'polylines', cv2.polylines, frame, [hull_spray], isClosed=True, color=(255, 0, 255), thickness=2)
        
        cone_angulo = 0.0
        if gotas_abaixo_todos:
            x_min_geral = min(pt[0] for pt in gotas_abaixo_todos)
            x_max_geral = max(pt[0] for pt in gotas_abaixo_todos)
            y_max_geral = max(pt[1] for pt in gotas_abaixo_todos)
            
            centro_x = (x_min_geral + x_max_geral) / 2
            largura_superior_inicial = max(25, (x_max_geral - x_min_geral) * 0.2)
            
            sup_esq_x = int(centro_x - largura_superior_inicial / 2)
            sup_esq_y = int(m_base * sup_esq_x + c_base)
            sup_dir_x = int(centro_x + largura_superior_inicial / 2)
            sup_dir_y = int(m_base * sup_dir_x + c_base)

            base_esq_x = x_min_geral
            base_esq_y = int(m_base * base_esq_x + c_base)
            base_dir_x = x_max_geral
            base_dir_y = int(m_base * base_dir_x + c_base)

            ponto_inf_esq = (base_esq_x, max(base_esq_y, y_max_geral))
            ponto_inf_dir = (base_dir_x, max(base_dir_y, y_max_geral))

            _impact_overlays.draw('base_diameter', 'line', cv2.line, frame, (sup_esq_x, sup_esq_y), (sup_dir_x, sup_dir_y), (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, (sup_esq_x, sup_esq_y), ponto_inf_esq, (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, (sup_dir_x, sup_dir_y), ponto_inf_dir, (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, ponto_inf_esq, ponto_inf_dir, (255, 0, 255), 2)

            v_esq = (ponto_inf_esq[0] - sup_esq_x, ponto_inf_esq[1] - sup_esq_y)
            v_dir = (ponto_inf_dir[0] - sup_dir_x, ponto_inf_dir[1] - sup_dir_y)

            ang_esq = math.atan2(v_esq[1], v_esq[0]) * 180.0 / math.pi
            ang_dir = math.atan2(v_dir[1], v_dir[0]) * 180.0 / math.pi
            cone_angulo = abs(ang_dir - ang_esq)
            if cone_angulo > 180:
                cone_angulo = 360 - cone_angulo

            deg_esq = abs(math.degrees(math.atan2(v_esq[1], v_esq[0])))
            deg_dir = abs(math.degrees(math.atan2(v_dir[1], v_dir[0])))
                        
            if deg_esq < 0:
                deg_esq += 360
            if deg_dir < 0:
                deg_dir += 360

            _impact_overlays.draw('spray_angles', 'ellipse', cv2.ellipse, frame, (sup_esq_x, sup_esq_y), (20, 20), 0, 0, int(deg_esq), (0, 255, 255), 2)
            _impact_overlays.draw('spray_angles', 'ellipse', cv2.ellipse, frame, (sup_dir_x, sup_dir_y), (20, 20), 0, int(deg_dir), 180, (0, 255, 255), 2)

        diam_medio_px = np.mean(diâmetros_gotas) if diâmetros_gotas else 0.0
        tempo_atual = self.frame_id * p["dt"]
        
        cone_angulo_2 = 0.0
        if gotas_abaixo_todos:
            # Encontra os limites extremos absolutos (mínimo e máximo de X e Y) de todas as gotas detectadas abaixo da baseline
            x_min_geral = min(pt[0] for pt in gotas_abaixo_todos)
            x_max_geral = max(pt[0] for pt in gotas_abaixo_todos)
            y_max_geral = max(pt[1] for pt in gotas_abaixo_todos)
            
            # Base superior flexível na linha de base variando de acordo com os extremos reais das gotas para englobar 100% delas
            sup_esq_x = x_min_geral
            sup_esq_y = int(m_base * sup_esq_x + c_base)
            sup_dir_x = x_max_geral
            sup_dir_y = int(m_base * sup_dir_x + c_base)

            # Base inferior do trunco de cone expandida para englobar totalmente as gotas mais externas e profundas
            base_esq_x = x_min_geral
            base_esq_y = int(m_base * base_esq_x + c_base)
            base_dir_x = x_max_geral
            base_dir_y = int(m_base * base_dir_x + c_base)

            ponto_inf_esq = (base_esq_x, max(base_esq_y, y_max_geral))
            ponto_inf_dir = (base_dir_x, max(base_dir_y, y_max_geral))

            # Desenha o trunco de cone abrangendo absolutamente todas as gotas identificadas
            _impact_overlays.draw('base_diameter', 'line', cv2.line, frame, (sup_esq_x, sup_esq_y), (sup_dir_x, sup_dir_y), (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, (sup_esq_x, sup_esq_y), ponto_inf_esq, (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, (sup_dir_x, sup_dir_y), ponto_inf_dir, (255, 0, 255), 2)
            _impact_overlays.draw('spray_cone', 'line', cv2.line, frame, ponto_inf_esq, ponto_inf_dir, (255, 0, 255), 2)

            v_esq = (ponto_inf_esq[0] - sup_esq_x, ponto_inf_esq[1] - sup_esq_y)
            v_dir = (ponto_inf_dir[0] - sup_dir_x, ponto_inf_dir[1] - sup_dir_y)

            ang_esq = math.atan2(v_esq[1], v_esq[0]) * 180.0 / math.pi
            ang_dir = math.atan2(v_dir[1], v_dir[0]) * 180.0 / math.pi
            cone_angulo_2 = abs(ang_dir - ang_esq)
            if cone_angulo_2 > 180:
                cone_angulo_2 = 360 - cone_angulo_2
        diam_medio_px = np.mean(diâmetros_gotas) if diâmetros_gotas else 0.0
        tempo_atual = self.frame_id * p["dt"]

        # --- Processamento Impacto (Com suporte ao controle de Threshold e Otsu) ---
        if hasattr(self, 'background_gray') and self.background_gray is not None:
            if gray.shape == self.background_gray.shape:
                diff = cv2.absdiff(gray, self.background_gray)
                clean = cv2.bilateralFilter(diff, 5, 75, 75)
                
                if usar_otsu:
                    _, mask_impact = cv2.threshold(clean, limiar_atual, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                else:
                    _, mask_impact = cv2.threshold(clean, limiar_atual, 255, cv2.THRESH_BINARY)
                    
                # --- APLICA A MORFOLOGIA AQUI (Com Background) ---
                if hasattr(self, 'aplicar_morfologia'):
                    mask_impact = self.aplicar_morfologia(mask_impact)
            else:
                clean = cv2.bilateralFilter(frame, 5, 75, 75)
                gray_clean = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
                _, mask_impact = cv2.threshold(gray_clean, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                # --- APLICA A MORFOLOGIA AQUI (Sem Background) ---
                if hasattr(self, 'aplicar_morfologia'):
                    mask_impact = self.aplicar_morfologia(mask_impact)
        else:
            clean = cv2.bilateralFilter(frame, 5, 75, 75)
            gray_clean = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
            _, mask_impact = cv2.threshold(gray_clean, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # --- APLICA A MORFOLOGIA AQUI (Com Background) ---
            if hasattr(self, 'aplicar_morfologia'):
                mask_impact = self.aplicar_morfologia(mask_impact)
        for x in range(w_img):
            y_limite = int(self.m_base * x + self.c_base)
            if 0 <= y_limite < h_img:
                mask_impact[y_limite:, x] = 0
        
        
        # --- ADICIONE ESTE BLOCO PARA EXIBIR O VÍDEO BINÁRIO ---
        # 2. Cria uma máscara combinada para exibir tanto o impacto quanto as gotas secundárias abaixo da base
        mask_bin_vis = mask_impact.copy()
        for x in range(w_img):
            y_limite = int(self.m_base * x + self.c_base)
            if 0 <= y_limite < h_img:
                # Restaura os pixels do spray/gotas secundárias na região abaixo da linha de base
                mask_bin_vis[y_limite:, x] = mask_spray[y_limite:, x]

        # 3. Atualiza o binário visual com a máscara completa
        if mask_bin_vis is not None:
            self.ultimo_bin_img = mask_bin_vis.copy()
            from dropen3.workflows.binary_panel_cache import remember_binary_mask
            remember_binary_mask(self, self.cap_vel, self.ultimo_bin_img)
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact Spray"
                try:
                    show_binary_preview(self, window_name, mask_bin_vis)
                    
                except cv2.error:
                    pass
            else:
                try:
                    close_binary_preview(self, "Binary Video Impact Spray")
                except cv2.error:
                    pass
        # -------------------------------------------------------
        cnts_impact, _ = cv2.findContours(mask_impact, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        thick_cnt = getattr(self, 'thick_impact_contour', 2)
        thick_base = getattr(self, 'thick_impact_baseline', 2)
        thick_hgt = getattr(self, 'thick_impact_height', 2)

        diam_mm_str, beta_str, altura_mm_str, diam_mm_hull_str, dd_dt_str = "-", "-", "-", "-", "-"

        if cnts_impact:
            c_imp = min(cnts_impact, key=lambda ct: abs(cv2.moments(ct)["m10"]/(cv2.moments(ct)["m00"]+1e-5) - w_img/2))
            area_atual_px = cv2.contourArea(c_imp) 
            
            if area_atual_px > p["min_area"]:
                M = cv2.moments(c_imp)
                if M["m00"] > 0:
                    yc = M["m01"] / M["m00"]
                    xc = M["m10"] / M["m00"]
                else:
                    x_box, y_box, w_box, h_box = cv2.boundingRect(c_imp)
                    yc = y_box + h_box / 2.0
                    xc = x_box + w_box / 2.0

                x_box, y_topo_box, w_box, h_box = cv2.boundingRect(c_imp)
                y_base_gota_box = y_topo_box + h_box
                hull = cv2.convexHull(c_imp)
                
                x_centro_box = x_box + w_box // 2
                y_limite_centro = self.m_base * x_centro_box + self.c_base

                if not self.impacto_detectado:
                    d["areas_queda"].append(area_atual_px)
                    d["tempos"].append(tempo_atual)
                    d["posicoes"].append(yc)
                    
                    if len(c_imp) >= 5:
                        ellipse = cv2.fitEllipse(c_imp)
                        d["diam_pre"] = ((ellipse[1][0] + ellipse[1][1]) / 2) * p["escala"]
                        _impact_overlays.draw('preimpact_ellipse', 'ellipse', cv2.ellipse, frame, ellipse, (255, 0, 0), 2)
                    
                    _impact_overlays.draw('primary_centroid', 'circle', cv2.circle, frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

                    if abs(y_base_gota_box - y_limite_centro) < 5:
                        self.impacto_detectado = True
                else:
                    # Cálculo do diâmetro do Hull (substituindo a área)
                    p_esq_hull = tuple(hull[hull[:, :, 0].argmin()][0])
                    p_dir_hull = tuple(hull[hull[:, :, 0].argmax()][0])
                    p_baixo_hull = tuple(hull[hull[:, :, 1].argmax()][0])
                    y_esperado_base = self.m_base * p_baixo_hull[0] + self.c_base

                    esta_tocando = abs(p_baixo_hull[1] - y_esperado_base) <= 15

                    if esta_tocando:
                        diam_pixel_hull = np.sqrt((p_dir_hull[0] - p_esq_hull[0])**2 + (p_dir_hull[1] - p_esq_hull[1])**2)
                        diam_mm_hull = diam_pixel_hull * p["escala"]
                        _impact_overlays.draw('envelope_diameter', 'line', cv2.line, frame, p_esq_hull, p_dir_hull, (255, 0, 0), 2)
                    else:
                        diam_mm_hull = 0.0

                    pts_na_base = []
                    for pt in c_imp:
                        px, py = pt[0][0], pt[0][1]
                        y_esperado = self.m_base * px + self.c_base
                        if abs(py - y_esperado) <= 3:
                            pts_na_base.append((px, int(y_esperado)))
                    
                    if len(pts_na_base) >= 2:
                        pts_na_base = sorted(pts_na_base, key=lambda pt: pt[0])
                        p_esq = pts_na_base[0]
                        p_dir = pts_na_base[-1]
                        
                        diam_pixel = np.sqrt((p_dir[0] - p_esq[0])**2 + (p_dir[1] - p_esq[1])**2)
                        diam_mm = diam_pixel * p["escala"]
                        beta = diam_mm / d["diam_pre"] if d["diam_pre"] > 0 else 0

                        p_topo = tuple(hull[hull[:, :, 1].argmin()][0])
                        y_base_no_x_topo = self.m_base * p_topo[0] + self.c_base
                        altura_pixel = abs(y_base_no_x_topo - p_topo[1])
                        altura_mm = altura_pixel * p["escala"]

                        last_d = d.get("last_diam_val")
                        dd_dt = (diam_mm - last_d) / p["dt"] if last_d is not None else 0.0
                        d["last_diam_val"] = diam_mm 

                        if diam_pixel > d["max_w_px"]:
                            d["max_w_px"] = diam_pixel

                        _impact_overlays.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 255, 0), thick_cnt)
                        _impact_overlays.draw('base_diameter', 'line', cv2.line, frame, p_esq, p_dir, (0, 0, 255), thick_base)
                        _impact_overlays.draw('height', 'line', cv2.line, frame, p_topo, (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), thick_hgt)
                        
                        diam_mm_str = f"{diam_mm:.3f}"
                        beta_str = f"{beta:.3f}"
                        altura_mm_str = f"{altura_mm:.3f}"
                        diam_mm_hull_str = f"{diam_mm_hull:.3f}"
                        dd_dt_str = f"{dd_dt:.3f}"
                    else:
                        d["last_diam_val"] = None
                        _impact_overlays.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 0, 255), 1)
                        diam_mm_str = "0.000"
                        beta_str = "0.000"

        # Salva todos os dados combinados na tabela unificada principal
        self.tree.insert("", "end", values=(
            self.frame_id,
            f"{tempo_atual:.5f}",
            gotas_antes,
            gotas_depois,
            total_gotas,
            f"{diam_medio_px:.2f}",
            f"{cone_angulo:.2f}",
            diam_mm_str,
            beta_str,
            altura_mm_str,
            diam_mm_hull_str,
            dd_dt_str
        ))

        # --- ETAPA 4: Salva os dados de cada gota secundária ativa na segunda aba da tabela ---
        for drop_id, data_drop in self.active_droplets.items():
            cx, cy = data_drop['pos']
            self.tree_secondary.insert("", "end", values=(
                self.frame_id,
                f"{tempo_atual:.5f}",
                drop_id,
                f"{data_drop['diam_px']:.2f}",
                f"{data_drop['diam_mm']:.3f}",
                cx,
                cy
            ))

        # Spray panel export v1: preserve the final scientific overlays.
        from .spray_panel_cache import remember_spray_panel_frame
        remember_spray_panel_frame(self, self.frame_id, frame)
        store_spray_layers(self, self.frame_id, frame, _impact_overlays)
        self.display_frame(frame, update_original=True)
        self.frame_id += 1
        schedule_workflow_frame(self, 10, self.processar_frame_simultaneo)

    def configurar_parametros_velocidade(self):
        """Collect impact settings in a modal with a permanently visible confirm button.

        The parameter rows may scroll on small/high-DPI screens, but the footer
        is fixed outside the scrolled area.  Native minimum size prevents the
        dialog from being resized until the confirmation button disappears.
        """
        display_names = {
            "fps_real": "Real Frames Per Second (FPS)",
            "escala": "Scale (mm/pixel)",
            "area_min_queda": "Minimum Falling Area (px²)",
            "area_min_pos": "Minimum Post-Impact Area (px²)",
            "dt": "Time Delta (dt)",
            "frames_antes": "Reference Frames Before Impact",
            "tolerancia": "Base Line Tolerance (px)",
            "gray_thresh": "Grayscale Threshold",
            "densidade": "Fluid Density (kg/m³)",
            "viscosidade": "Dynamic Viscosity (Pa·s)",
            "tensao": "Surface Tension (N/m)"
        }
        default_values = {
            "fps_real": 10000.0, "escala": 0.01, "area_min_queda": 20.0,
            "area_min_pos": 50.0, "dt": 1/10000.0, "frames_antes": 3,
            "tolerancia": 3.0, "gray_thresh": 5.0, "densidade": 1000.0,
            "viscosidade": 0.001, "tensao": 0.072
        }

        dialog = tk.Toplevel(self)
        configure_child_window(dialog, 520, 440)
        dialog.title("Analysis Parameters Configuration")
        dialog.transient(self)

        # Pack the footer FIRST so the scrollable content can never push it
        # below the dialog's visible bounds, even with a larger Windows DPI.
        footer = tk.Frame(dialog)
        footer.pack(side="bottom", fill="x", padx=12, pady=(5, 12))
        body = tk.Frame(dialog)
        body.pack(side="top", fill="both", expand=True, padx=12, pady=(12, 0))

        scrollbar = tk.Scrollbar(body, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0,
                           yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=canvas.yview)
        form = tk.Frame(canvas)
        canvas_item = canvas.create_window((0, 0), window=form, anchor="nw")
        form.grid_columnconfigure(1, weight=1)

        def update_scrollregion(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def sync_canvas_width(event):
            canvas.itemconfigure(canvas_item, width=event.width)

        form.bind("<Configure>", update_scrollregion)
        canvas.bind("<Configure>", sync_canvas_width)

        tk_label(form, text="Enter the experimental parameters, then confirm.",
                 fg="#16803c", wraplength=440).grid(
            row=0, column=0, columnspan=2, pady=(4, 12), sticky="w")
        entries = {}
        for i, (key, value) in enumerate(default_values.items(), start=1):
            tk_label(form, text=f"{display_names[key]}:").grid(
                row=i, column=0, padx=(8, 14), pady=5, sticky="e")
            entry = tk_entry(form, width=18)
            entry.insert(0, str(value))
            entry.grid(row=i, column=1, padx=(0, 8), pady=5, sticky="ew")
            entries[key] = entry

        # The scrollbar is always available; scrolling must not change any
        # parameter value or interact with the host's video controls.
        def scroll_parameters(event):
            if event.delta:
                canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
                return "break"

        for child in form.winfo_children():
            child.bind("<MouseWheel>", scroll_parameters)
        form.bind("<MouseWheel>", scroll_parameters)

        params = {}

        def confirmar():
            try:
                parsed = {key: float(entries[key].get()) for key in default_values}
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numeric values.", parent=dialog)
                return
            params.update(parsed)
            dialog.destroy()

        confirm_button = tk_button(footer, text="Confirm and Continue",
                                   command=confirmar, height=2, width=22)
        confirm_button.pack(pady=(4, 2))

        # Compute window size from the actual widget/font requirements.  The
        # initial height fits the form when possible; on smaller displays the
        # form scrolls while the footer remains visible and non-resizable away.
        dialog.update_idletasks()
        available_w = max(320, dialog.winfo_screenwidth() - 64)
        available_h = max(300, dialog.winfo_screenheight() - 120)
        min_w = min(available_w, max(520, form.winfo_reqwidth() +
                                      scrollbar.winfo_reqwidth() + 36))
        min_h = min(available_h, max(440, footer.winfo_reqheight() + 260))
        initial_h = min(available_h, max(min_h, form.winfo_reqheight() +
                                           footer.winfo_reqheight() + 36))
        dialog.minsize(min_w, min_h)
        position_child_window(dialog, self, min_w, initial_h)
        dialog.grab_set()
        self.wait_window(dialog)

        # Preserve the original cancel behavior and scientific defaults.
        return params if params else default_values

    def mostrar_resultados_adimensionais(self, v, d_medio, re, we, oh, area_pre):
        """
        Exibe uma janela com os resultados dos cálculos físicos.
        """
        result_win = tk.Toplevel(self)
        configure_child_window(result_win, 340, 340)
        result_win.title("Physical Analysis Results")
        position_child_window(result_win, self, 350, 380)
        
        # --- CORREÇÃO: Aguarda a janela renderizar antes de capturar o foco ---
        result_win.update_idletasks()     # Força o processamento de eventos pendentes na interface
        result_win.wait_visibility()      # Trava a execução até a janela estar fisicamente visível
        result_win.grab_set()             # Agora sim, captura o foco com segurança
        # ------------------------------------------------------------------------

        results = [
            ("Impact Velocity (v):", f"{v:.4f} m/s"),
            ("Mean Pre-impact Diameter (D):", f"{d_medio:.4f} mm"),
            ("Reynolds Number (Re):", f"{re:.2f}"),
            ("Weber Number (We):", f"{we:.2f}"),
            ("Ohnesorge Number (Oh):", f"{oh:.4f}"),
            ("Mean Pre-Impact Area:", f"{area_pre:.2f} mm²\n")
        ]

        tk_label(result_win, text="Physical measurements", font=font("body", bold=True)).grid(row=0, column=0, columnspan=2, pady=(8, 4))
        for i, (label, val) in enumerate(results, start=1):
            tk_label(result_win, text=label, font=font("caption", bold=True)).grid(row=i, column=0, padx=20, pady=10, sticky="e")
            tk_label(result_win, text=val, font=font("caption")).grid(row=i, column=1, padx=20, pady=10, sticky="w")

        tk_button(result_win, text="Close", command=result_win.destroy, width=15).grid(row=7, columnspan=2, pady=15)

    def selecionar_chao_manual(self, path_video):
        """
        Abre uma janela para selecionar o frame (A/D) e definir a linha de base inclinada (2 cliques).
        """
        cap = cv2.VideoCapture(path_video)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_atual_idx = 0
        pontos = [] 
        line_params = {"p1": (0, 300), "p2": (1000, 300)} 
        nome_janela = "A/D or Left/Right: Frame | 2 Clicks | ENTER: Confirm"

        def get_frame(idx):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            return frame if ret else None

        frame_exemplo = get_frame(frame_atual_idx)
        temp_img = frame_exemplo.copy()

        def click_event(event, x, y, flags, param):
            nonlocal temp_img, pontos
            if event == cv2.EVENT_LBUTTONDOWN:
                pontos.append((x, y))
                cv2.circle(temp_img, (x, y), 4, (0, 255, 0), -1)
                if len(pontos) == 2:
                    temp_img = frame_exemplo.copy()
                    cv2.line(temp_img, pontos[0], pontos[1], (0, 0, 255), 2)
                    line_params["p1"], line_params["p2"] = pontos[0], pontos[1]
                    pontos = [] 
                manual_picker.show(temp_img)

        manual_picker = FramePicker(self, nome_janela, MANUAL_BASE)
        manual_picker.set_callback(click_event)
        
        while True:
            display_img = temp_img.copy()
            manual_picker.set_frame_position(frame_atual_idx, total_frames)
            manual_picker.set_status(f"Frame: {frame_atual_idx}/{total_frames-1}")
            manual_picker.show(display_img)
            key = manual_picker.wait_key()
            if key == SEEK_EVENT or frame_direction(key):
                new_idx = manual_picker.take_seek() if key == SEEK_EVENT else step_index(frame_atual_idx, total_frames, frame_direction(key))
                if new_idx == frame_atual_idx:
                    continue
                candidate = get_frame(new_idx)
                if candidate is None:
                    messagebox.showerror("Video Error", "Unable to decode the selected frame.")
                    continue
                frame_atual_idx = new_idx
                pontos = []
                frame_exemplo = candidate
                temp_img = frame_exemplo.copy()
                cv2.line(temp_img, line_params["p1"], line_params["p2"], (0, 0, 255), 2)
            elif key == 13 or key == 27:
                break
        
        cap.release()
        manual_picker.close()
        return line_params
