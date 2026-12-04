"""Hysteresis workflows with bounded frame and baseline selection previews."""

from ..compat import *
from ..science.legacy_methods import *
from ..ui.binary_viewer import (show_binary_preview, close_binary_preview,
                                close_all_binary_previews)
from ..ui.tooltip import Tooltip
from ..ui.branding import show_branded_preview, apply_highgui_icon
from ..ui.frame_picker import FramePicker, SEEK_EVENT
from ..ui.guidance import BASE_AUTO, FRAME_SELECT
from ..ui.roi_picker import select_guided_roi
from ..ui.navigation import frame_direction
from ..ui.stage_selection import select_video_setup
from ..ui.wls_diagnostics import clear_wls_history, record_wls_frame
from .wls_runtime import cancel_wls_scheduled_frame, schedule_wls_frame


class HysteresisMixin:
    def run_histerese_wls(self):
        """Inicializa a configuração de mídia e a seleção de base para o método WLS."""
        metodo_atual = "WCA_WLS_DINAMICO" 

        # Accept/validate media before clearing the previous measurements.
        # Cancel or invalid media must leave the previous session intact.
        path = self.get_or_load_media(is_video=True)
        if not path: return
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.ultimo_metodo_selecionado = metodo_atual
        self.threshold_histerese = 200
        if path is not True:
            self.video_path = path
        self.video_path = path    
        self.current_mode = "HIS"
        self.cap_histerese = cv2.VideoCapture(path)
        self.histerese_pts_base = []
        self.histerese_frame_base = None
        self.histerese_background = None
        
        # Inicialização das variáveis para os pontos fixos iniciais de avanço
        self.p_esq_inicial = None
        self.p_dir_inicial = None
        
        selected = select_video_setup(self, self.cap_histerese,
                                      background=False, confirm_baseline=False,
                                      with_roi=False)
        if selected is None:
            self.cap_histerese.release()
            return
        # Only reset diagnostics after selection succeeds (cancel leaves previous run intact).
        cancel_wls_scheduled_frame(self)
        clear_wls_history(self)
        idx, _reference_frame, self.histerese_frame_base, base_points, selected_roi = selected
        self.histerese_pts_base = list(base_points)

        self.histerese_y_base = max(self.histerese_pts_base[0][1], self.histerese_pts_base[1][1])
        self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, 0)
        # --- ADICIONAR ESTE BLOCO (Inicialização da Barra de Progresso) ---
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Starting hysteresis analysis...")
            if not hasattr(self, 'progress_bar'):
                parent_frame = self.lbl_status.master
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=5)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.set(0)
        
        # Abre o painel lateral gráfico da interface e dispara o loop contínuo
        #self.mostrar_ajustes_histerese()
        self.mostrar_ajustes_histerese(mostrar_otsu=False)
        # --- MODIFICAÇÃO: Ativa a flag para iniciar a análise automaticamente ---
        self.analysis_active = True
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="WLS analysis in progress...")
        self.processar_proximo_frame_wls()

    def processar_proximo_frame_wls(self):
        """Loop dinâmico tolerante a pausa, mantendo a janela binária ativa e interativa."""
        
        # Se a análise foi desativada (pausada)
        if not getattr(self, 'analysis_active', False):
            # Mantém a janela binária viva e atualizada se o usuário quiser inspecioná-la pausada
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get() and hasattr(self, 'ultimo_bin_img'):
                window_name = "Binary Video WLS"
                
                # Garante que a janela existe e exibe a última imagem salva
                show_binary_preview(self, window_name, self.ultimo_bin_img)
                
            else:
                # Se desmarcou o checkbox, fecha a janela do binário com segurança
                try:
                    close_binary_preview(self, "Binary Video WLS")
                except cv2.error:
                    pass
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            schedule_wls_frame(self, 100, self.processar_proximo_frame_wls)
            return

        # --- FLUXO NORMAL DE ANÁLISE (Quando está rodando) ---
        ret, frame = self.cap_histerese.read()
        # Binary panel recording v1
        if ret:
            from dropen3.workflows.binary_panel_cache import begin_binary_frame
            begin_binary_frame(self, self.cap_histerese, 1)
        if not ret: 
            self.cap_histerese.release()
            self.analysis_active = False
            self.vel_active = False
            self._analysis_paused = False
            self._sync_analysis_play_button()
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="WLS Hysteresis Analysis Completed.")
            
            try:
                close_binary_preview(self, "Binary Video WLS")
            except cv2.error:
                pass
            
            self.mostrar_ajustes_histerese()
            return
        
        # --- Atualização dinâmica do progresso ---
        total_frames = int(self.cap_histerese.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_idx = int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES))
        if total_frames > 0 and hasattr(self, 'progress_bar'):
            progresso = frame_idx / total_frames
            self.progress_bar.set(progresso)
            if hasattr(self, 'lbl_status') and frame_idx % 5 == 0:
                self.lbl_status.configure(text=f"Hysteresis analysis... {int(progresso * 100)}% (Frame: {frame_idx}/{total_frames})")
            self.update_idletasks()
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        fps = self.cap_histerese.get(cv2.CAP_PROP_FPS) or 30
        # WLS masked panel v1: capture export evidence without changing measurements.
        from dropen3.workflows.wls_panel_cache import discard_wls_panel_frame, remember_wls_panel_frame
        discard_wls_panel_frame(self, frame_idx)
        
        bin_img = None
        if self.histerese_background is None: 
            self.histerese_background = gray.copy()
        else:
            y_b = self.histerese_y_base
            gray[y_b:, :] = 255  
            
            diff = cv2.absdiff(gray, self.histerese_background)
            blur = cv2.GaussianBlur(diff[:y_b, :], (5, 5), 0)
            
            thresh_val = getattr(self, 'threshold_histerese', 45)
            _, bin_img = cv2.threshold(blur, thresh_val, 255, cv2.THRESH_BINARY)
            
            # --- APLICAR MORFOLOGIA NA HISTERESE ---
            bin_img = self.aplicar_morfologia(bin_img)
            
            # Salva o frame atual para o modo de pausa poder reutilizá-lo
            self.ultimo_bin_img = bin_img.copy()
            from dropen3.workflows.binary_panel_cache import remember_binary_mask
            remember_binary_mask(self, self.cap_histerese, self.ultimo_bin_img)

        # --- EXIBIÇÃO CONDICIONAL BASEADA NO CHECKBOX E TOPMOST ---
        if bin_img is not None:
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video WLS"
                
                show_binary_preview(self, window_name, bin_img)
                
            else:
                try:
                    close_binary_preview(self, "Binary Video WLS")
                except cv2.error:
                    pass

            cnts, _ = cv2.findContours(bin_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if cnts:
                cnt = max(cnts, key=cv2.contourArea)
                if cv2.contourArea(cnt) > 500:
                    n_tangente = getattr(self, 'n_pontos_tangente_val', 30)
                    min_pts = getattr(self, 'min_pontos_fit', 5)
                    ref_mode = getattr(self, 'base_ref_mode', 'y_base')
                    tol_val = getattr(self, 'base_pixel_tol', 2)
                    
                    res = angulo_interno_base_wls(cnt, y_b, margem_base=15, n_pontos_tangente=n_tangente, min_pontos=min_pts, app_ref=ref_mode, app_tol=tol_val)
                    ang_esq, ang_dir, p_esq, p_dir, viz_esq, viz_dir = res
                    # Capture the points and clean binary used for this measurement.
                    # Do not color or draw any additional tangents in the Binary Video.
                    record_wls_frame(
                        self, frame_idx=int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES)),
                        fps=fps, binary=bin_img,
                        left_points=viz_esq, right_points=viz_dir,
                        left_contact=p_esq, right_contact=p_dir,
                        left_angle=ang_esq, right_angle=ang_dir,
                        tangent_points_requested=n_tangente,
                    )
                    
                    _wls_export_raw = frame.copy()
                    diam_px, p1_d, p2_d = calcular_diametro(cnt, frame)
                    raio = diam_px / 2
                    area_base = math.pi * (raio**2)
                    frame_idx = int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES))
                    tempo_seg = frame_idx / fps

                    # --- CÁLCULOS DAS NOVAS VARIÁVEIS ---
                    if p_esq is not None and self.p_esq_inicial is None:
                        self.p_esq_inicial = p_esq[0]
                    if p_dir is not None and self.p_dir_inicial is None:
                        self.p_dir_inicial = p_dir[0]

                    if p_esq is not None and p_dir is not None:
                        diametro_base_px = abs(p_dir[0] - p_esq[0])
                    else:
                        diametro_base_px = 0.0

                    avanço_esq = abs(p_esq[0] - self.p_esq_inicial) if (p_esq is not None and self.p_esq_inicial is not None) else 0.0
                    avanço_dir = abs(p_dir[0] - self.p_dir_inicial) if (p_dir is not None and self.p_dir_inicial is not None) else 0.0
                    # ----------------------------------

                    # Renderizações na imagem
                    cv2.drawContours(frame, [cnt], -1, (0, 255, 0), 1)
                    cv2.line(frame, (0, int(y_b)), (frame.shape[1], int(y_b)), (255, 0, 0), 2)

                    if p_esq is not None and p_dir is not None:
                        cv2.line(frame, (p_esq[0], int(y_b)), (p_dir[0], int(y_b)), (0, 255, 255), 2)
                        cv2.putText(frame, f"Diam: {diametro_base_px:.1f}px", 
                                    (min(p_esq[0], p_dir[0]), int(y_b) - 8), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

                    if p_esq is not None and not np.isnan(ang_esq):
                        cv2.circle(frame, p_esq, 4, (0, 255, 0), -1)
                        rad_esq = math.radians(ang_esq)
                        cv2.line(frame, p_esq, (p_esq[0] + int(50 * math.cos(rad_esq)), p_esq[1] - int(50 * math.sin(rad_esq))), (0, 0, 255), 2)

                    if p_dir is not None and not np.isnan(ang_dir):
                        cv2.circle(frame, p_dir, 4, (0, 255, 0), -1)
                        rad_dir = math.radians(ang_dir)
                        cv2.line(frame, p_dir, (p_dir[0] - int(50 * math.cos(rad_dir)), p_dir[1] - int(50 * math.sin(rad_dir))), (0, 0, 255), 2)
                    
                    remember_wls_panel_frame(
                        self, frame_idx, _wls_export_raw, frame,
                        fps=fps, contour=cnt, baseline=y_b,
                        left=p_esq, right=p_dir, left_angle=ang_esq, right_angle=ang_dir,
                        base_diameter=diametro_base_px, diameter_points=(p1_d, p2_d),
                        diameter_roi=(0, 0, 0, 0),
                    )
                    histerese_inst = abs(ang_esq - ang_dir) if (not np.isnan(ang_esq) and not np.isnan(ang_dir)) else 0.0
                    
                    # --- RECONFIGURAÇÃO DA TREEVIEW ---
                    colunas_wls = ("frame", "tempo", "diametro", "diametro_base", "avanço_esq", "avanço_dir", "esq", "dir", "histerese", "area")
                    
                    if self.tree["columns"] != colunas_wls:
                        self.tree.configure(columns=colunas_wls)
                        self.tree.heading("#0", text="", anchor="center")
                        self.tree.heading("frame", text="Frame")
                        self.tree.heading("tempo", text="Time (s)")
                        self.tree.heading("diametro", text="Diameter (px)")
                        self.tree.heading("diametro_base", text="Base Diam. (px)")
                        self.tree.heading("avanço_esq", text="Left Adv. (px)")
                        self.tree.heading("avanço_dir", text="Right Adv. (px)")
                        self.tree.heading("esq", text="Left Ang. (°)")
                        self.tree.heading("dir", text="Right Ang. (°)")
                        self.tree.heading("histerese", text="Hysteresis (°)")
                        self.tree.heading("area", text="Base Area (px²)")
                        
                        self.tree.column("#0", width=0, stretch=tk.NO)
                        for col in colunas_wls:
                            self.tree.column(col, width=90, anchor="center")

                    self.tree.insert("", "end", values=(
                        frame_idx, 
                        f"{tempo_seg:.3f}",
                        f"{diam_px:.2f}",
                        f"{diametro_base_px:.2f}",
                        f"{avanço_esq:.2f}",
                        f"{avanço_dir:.2f}",
                        f"{ang_esq:.2f}" if not np.isnan(ang_esq) else "N/A", 
                        f"{ang_dir:.2f}" if not np.isnan(ang_dir) else "N/A", 
                        f"{histerese_inst:.2f}",
                        f"{area_base:.2f}"
                    ))

        self.display_frame(frame)
        schedule_wls_frame(self, 10, self.processar_proximo_frame_wls)

    def run_histerese_wls_primeiro_frame(self):
        """
        Inicializa a configuração para análise WLS quando a gota JÁ ESTÁ
        presente no primeiro frame do vídeo (sem necessidade de background).
        """
        metodo_atual = "WCA_WLS_PRIMEIRO_FRAME" 

        # Never mutate the active analysis on a canceled new-video dialog.
        path = self.get_or_load_media(is_video=True)
        if not path: return
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.ultimo_metodo_selecionado = metodo_atual
        self.usar_primeiro_frame_como_gota = True
        self.threshold_histerese = 0
        if path is not True:
            self.video_path = path
        self.video_path = path    
        self.current_mode = "HIS"
        self.cap_histerese = cv2.VideoCapture(path)
        self.histerese_pts_base = []
        self.histerese_frame_base = None
        
        # Modo 'Sem Background' ativado
        self.histerese_background = None 
        self.usar_primeiro_frame_como_gota = True
        
        # Inicialização das variáveis para os pontos fixos iniciais de avanço
        self.p_esq_inicial = None
        self.p_dir_inicial = None
        
        selected = select_video_setup(self, self.cap_histerese,
                                      background=False, confirm_baseline=False,
                                      with_roi=True)
        if selected is None:
            self.cap_histerese.release()
            return
        # Only reset diagnostics after selection succeeds (cancel leaves previous run intact).
        cancel_wls_scheduled_frame(self)
        clear_wls_history(self)
        idx, _reference_frame, self.histerese_frame_base, base_points, selected_roi = selected
        self.histerese_pts_base = list(base_points)

        self.histerese_y_base = max(self.histerese_pts_base[0][1], self.histerese_pts_base[1][1])

        self.histerese_roi = selected_roi

        self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, 0)
        # --- ADICIONAR ESTE BLOCO (Inicialização da Barra de Progresso) ---
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Starting hysteresis analysis...")
            if not hasattr(self, 'progress_bar'):
                parent_frame = self.lbl_status.master
                self.progress_bar = ctk.CTkProgressBar(parent_frame)
                self.progress_bar.pack(side="top", fill="x", padx=10, pady=5)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.set(0)
        # ------------------------------------------------------------------
        # Abre o painel lateral gráfico e dispara o processamento
        #self.mostrar_ajustes_histerese()
        self.mostrar_ajustes_histerese(mostrar_otsu=True)
        self.analysis_active = True
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="WLS Analysis (Initial Drop) in progress...")
        self.processar_proximo_frame_wls_novo()

    def processar_proximo_frame_wls_novo(self):
        """Loop dinâmico compatível com subtração de fundo ou detecção direta na base."""
        if not getattr(self, 'analysis_active', False):
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get() and hasattr(self, 'ultimo_bin_img'):
                window_name = "Binary Video WLS"
                try:
                    show_binary_preview(self, window_name, self.ultimo_bin_img)
                    
                except cv2.error:
                    pass
            else:
                try:
                    close_binary_preview(self, "Binary Video WLS")
                except cv2.error:
                    pass
            schedule_wls_frame(self, 100, self.processar_proximo_frame_wls_novo)
            return
        
        ret, frame = self.cap_histerese.read()
        # Binary panel recording v1
        if ret:
            from dropen3.workflows.binary_panel_cache import begin_binary_frame
            begin_binary_frame(self, self.cap_histerese, 1)
        if not ret: 
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="WLS Hysteresis Analysis Completed.")
            try:
                close_binary_preview(self, "Binary Video WLS")
            except cv2.error:
                pass
            self.cap_histerese.release()
            self.analysis_active = False
            self.vel_active = False
            self._analysis_paused = False
            self._sync_analysis_play_button()
            return

        # Aplica o recorte da ROI selecionada, se houver
        rx, ry, rw, rh = getattr(self, 'histerese_roi', (0, 0, 0, 0))
        if rw > 0 and rh > 0:
            frame_analise = frame[ry:ry+rh, rx:rx+rw]
            # Ajusta a coordenada y_base relativa à ROI
            y_b = self.histerese_y_base - ry
        else:
            frame_analise = frame
            y_b = self.histerese_y_base
        
        # --- ADICIONAR ESTE BLOCO (Fim do vídeo / 100%) ---
        if not ret: 
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Hysteresis Analysis Completed.")
                try:
                    close_binary_preview(self, "Binary Video WLS")
                except cv2.error:
                    pass
            # ------------------------------------------
            self.cap_histerese.release()
            return
        
        # --- ADICIONAR ESTE BLOCO (Atualização dinâmica do progresso) ---
        total_frames = int(self.cap_histerese.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_idx = int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES))
        if total_frames > 0 and hasattr(self, 'progress_bar'):
            progresso = frame_idx / total_frames
            self.progress_bar.set(progresso)
            if hasattr(self, 'lbl_status') and frame_idx % 5 == 0:
                self.lbl_status.configure(text=f"Hysteresis analysis... {int(progresso * 100)}% (Frame: {frame_idx}/{total_frames})")
            self.update_idletasks()
        # ----------------------------------------------------------------
        gray = cv2.cvtColor(frame_analise, cv2.COLOR_BGR2GRAY)
        fps = self.cap_histerese.get(cv2.CAP_PROP_FPS) or 30
        # WLS masked panel v1: capture export evidence without changing measurements.
        from dropen3.workflows.wls_panel_cache import discard_wls_panel_frame, remember_wls_panel_frame
        discard_wls_panel_frame(self, frame_idx)
        
        if getattr(self, 'usar_primeiro_frame_como_gota', False):
            # Processamento direto para quando a gota já está presente no vídeo
            roi = gray[:y_b, :]
            blur = cv2.GaussianBlur(roi, (5, 5), 0)
            
            usar_otsu = True
            if hasattr(self, 'use_otsu_var'):
                usar_otsu = self.use_otsu_var.get()
            
            if usar_otsu:
                # 1. Otsu calcula o limiar base automático
                ret_otsu, _ = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                
                # 2. Adiciona tolerância utilizando a variável existente 'base_pixel_tol' para reter tons mais claros
                tolerancia_cinza = getattr(self, 'threshold_histerese', 2) * 3
                limiar_ajustado = min(255, int(ret_otsu + tolerancia_cinza))
            else:
                limiar_ajustado = getattr(self, 'threshold_histerese', 200)
            
            _, bin_img = cv2.threshold(blur, limiar_ajustado, 255, cv2.THRESH_BINARY_INV)
            
            # --- APLICAR MORFOLOGIA NA HISTERESE ---
            bin_img = self.aplicar_morfologia(bin_img)
        else:
            # Lógica tradicional via Subtração de Background
            if self.histerese_background is None: 
                self.histerese_background = gray.copy()
                bin_img = None
            else:
                gray[y_b:, :] = 255  
                diff = cv2.absdiff(gray, self.histerese_background)
                blur = cv2.GaussianBlur(diff[:y_b, :], (5, 5), 0)
                thresh_val = getattr(self, 'threshold_histerese', 45)
                _, bin_img = cv2.threshold(blur, thresh_val, 255, cv2.THRESH_BINARY)
                # --- APLICAR MORFOLOGIA NA HISTERESE ---
                bin_img = self.aplicar_morfologia(bin_img)

        # Salva o frame atual no cache e gerencia a exibição condicional da janela binária
        if bin_img is not None:
            self.ultimo_bin_img = bin_img.copy()
            from dropen3.workflows.binary_panel_cache import remember_binary_mask
            remember_binary_mask(self, self.cap_histerese, self.ultimo_bin_img)
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video WLS"
                try:
                    show_binary_preview(self, window_name, bin_img)
                    
                except cv2.error:
                    pass
            else:
                # Se o usuário desmarcar, fecha a janela caso esteja aberta
                try:
                    close_binary_preview(self, "Binary Video WLS")
                except cv2.error:
                    pass

            cnts, _ = cv2.findContours(bin_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if cnts:
                cnt = max(cnts, key=cv2.contourArea)
                if cv2.contourArea(cnt) > 500:
                    n_tangente = getattr(self, 'n_pontos_tangente_val', 30)
                    min_pts = getattr(self, 'min_pontos_fit', 5)
                    ref_mode = getattr(self, 'base_ref_mode', 'y_base')
                    tol_val = getattr(self, 'base_pixel_tol', 2)
                    # Cálculo dos Ângulos por WLS
                    res = angulo_interno_base_wls(cnt, y_b, margem_base=15, n_pontos_tangente=n_tangente, min_pontos=min_pts, app_ref=ref_mode, app_tol=tol_val)
                    ang_esq, ang_dir, p_esq, p_dir, viz_esq, viz_dir = res
                    # ROI-local coordinates are retained for the binary diagnostic;
                    # the reporting module records global coordinates separately.
                    record_wls_frame(
                        self, frame_idx=int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES)),
                        fps=fps, binary=bin_img,
                        left_points=viz_esq, right_points=viz_dir,
                        left_contact=p_esq, right_contact=p_dir,
                        left_angle=ang_esq, right_angle=ang_dir,
                        tangent_points_requested=n_tangente,
                        offset_x=rx if rw > 0 and rh > 0 else 0,
                        offset_y=ry if rw > 0 and rh > 0 else 0,
                    )
                    
                    _wls_export_raw = frame.copy()
                    diam_px, p1_d, p2_d = calcular_diametro(cnt, frame_analise)
                    raio = diam_px / 2
                    area_base = math.pi * (raio**2)
                    frame_idx = int(self.cap_histerese.get(cv2.CAP_PROP_POS_FRAMES))
                    tempo_seg = frame_idx / fps

                    # Ajusta os pontos encontrados de volta ao sistema de coordenadas do frame original (caso haja ROI)
                    if rw > 0 and rh > 0:
                        if p_esq is not None: p_esq = (p_esq[0] + rx, p_esq[1] + ry)
                        if p_dir is not None: p_dir = (p_dir[0] + rx, p_dir[1] + ry)
                        # Ajusta o contorno para desenhar corretamente no frame completo
                        cnt = cnt + np.array([rx, ry])

                    # Ponto fixo inicial de contato
                    if p_esq is not None and self.p_esq_inicial is None:
                        self.p_esq_inicial = p_esq[0]
                    if p_dir is not None and self.p_dir_inicial is None:
                        self.p_dir_inicial = p_dir[0]

                    # Diâmetro de contato na linha da base
                    if p_esq is not None and p_dir is not None:
                        diametro_base_px = abs(p_dir[0] - p_esq[0])
                    else:
                        diametro_base_px = 0.0

                    # Deslocamentos horizontais de avanço
                    avanço_esq = abs(p_esq[0] - self.p_esq_inicial) if (p_esq is not None and self.p_esq_inicial is not None) else 0.0
                    avanço_dir = abs(p_dir[0] - self.p_dir_inicial) if (p_dir is not None and self.p_dir_inicial is not None) else 0.0

                    # Desenhos de visualização (no frame completo)
                    y_b_original = self.histerese_y_base
                    cv2.drawContours(frame, [cnt], -1, (0, 255, 0), 1)
                    cv2.line(frame, (0, int(y_b_original)), (frame.shape[1], int(y_b_original)), (255, 0, 0), 2)

                    if p_esq is not None and p_dir is not None:
                        cv2.line(frame, (p_esq[0], int(y_b_original)), (p_dir[0], int(y_b_original)), (0, 255, 255), 2)
                        cv2.putText(frame, f"Diam: {diametro_base_px:.1f}px", 
                                    (min(p_esq[0], p_dir[0]), int(y_b_original) - 8), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                    
                    if p_esq is not None and not np.isnan(ang_esq):
                        cv2.circle(frame, p_esq, 4, (0, 255, 0), -1)
                        rad_esq = math.radians(ang_esq)
                        cv2.line(frame, p_esq, (p_esq[0] + int(50 * math.cos(rad_esq)), p_esq[1] - int(50 * math.sin(rad_esq))), (0, 0, 255), 2)

                    if p_dir is not None and not np.isnan(ang_dir):
                        cv2.circle(frame, p_dir, 4, (0, 255, 0), -1)
                        rad_dir = math.radians(ang_dir)
                        cv2.line(frame, p_dir, (p_dir[0] - int(50 * math.cos(rad_dir)), p_dir[1] - int(50 * math.sin(rad_dir))), (0, 0, 255), 2)
                    
                    remember_wls_panel_frame(
                        self, frame_idx, _wls_export_raw, frame,
                        fps=fps, contour=cnt, baseline=y_b_original,
                        left=p_esq, right=p_dir, left_angle=ang_esq, right_angle=ang_dir,
                        base_diameter=diametro_base_px, diameter_points=(p1_d, p2_d),
                        diameter_roi=(rx, ry, rw, rh),
                    )
                    histerese_inst = abs(ang_esq - ang_dir) if (not np.isnan(ang_esq) and not np.isnan(ang_dir)) else 0.0
                    
                    # Atualiza/Garante as colunas da Treeview
                    colunas_wls = ("frame", "tempo", "diametro", "diametro_base", "avanço_esq", "avanço_dir", "esq", "dir", "histerese", "area")
                    
                    if self.tree["columns"] != colunas_wls:
                        self.tree.configure(columns=colunas_wls)
                        self.tree.heading("#0", text="", anchor="center")
                        self.tree.heading("frame", text="Frame")
                        self.tree.heading("tempo", text="Time (s)")
                        self.tree.heading("diametro", text="Diameter (px)")
                        self.tree.heading("diametro_base", text="Base Diam. (px)")
                        self.tree.heading("avanço_esq", text="Left Adv. (px)")
                        self.tree.heading("avanço_dir", text="Right Adv. (px)")
                        self.tree.heading("esq", text="Left Ang. (°)")
                        self.tree.heading("dir", text="Right Ang. (°)")
                        self.tree.heading("histerese", text="Hysteresis (°)")
                        self.tree.heading("area", text="Base Area (px²)")
                    
                        self.tree.column("#0", width=0, stretch=tk.NO)
                        for col in colunas_wls:
                            self.tree.column(col, width=90, anchor="center")

                    # Inserção de dados
                    self.tree.insert("", "end", values=(
                        frame_idx, 
                        f"{tempo_seg:.3f}",
                        f"{diam_px:.2f}",
                        f"{diametro_base_px:.2f}",
                        f"{avanço_esq:.2f}",
                        f"{avanço_dir:.2f}",
                        f"{ang_esq:.2f}" if not np.isnan(ang_esq) else "N/A", 
                        f"{ang_dir:.2f}" if not np.isnan(ang_dir) else "N/A", 
                        f"{histerese_inst:.2f}",
                        f"{area_base:.2f}"
                    ))

        self.display_frame(frame)
        schedule_wls_frame(self, 10, self.processar_proximo_frame_wls_novo)

    def calcular_angulo_quadratico(self, pontos, lado):
        """
        Calcula a tangente no ponto de contato usando ajuste polinomial de grau 2.
        Reduz a flutuação ao considerar a curvatura da gota.
        """
        if len(pontos) < 15:  # Necessário um mínimo de pontos para estabilidade
            return 0.0
        
        try:
            x = pontos[:, 0].astype(float)
            y = pontos[:, 1].astype(float)
            
            # Ajuste: y = ax² + bx + c
            coef = np.polyfit(x, y, 2)
            polinômio = np.poly1d(coef)
            derivada = np.polyder(polinômio)
            
            # Ponto de contato é o X mais externo na base
            x_contato = np.min(x) if lado == "esq" else np.max(x)
            m = derivada(x_contato) # Coeficiente angular da tangente
            
            angulo_rad = math.atan(abs(m))
            angulo_deg = math.degrees(angulo_rad)
            
            # Lógica de quadrante para ângulos avançantes/recuantes
            if lado == "esq":
                return (180 - angulo_deg) if m > 0 else angulo_deg
            else:
                return (180 - angulo_deg) if m < 0 else angulo_deg
        except Exception as e:
            print(f"Calculation error: {e}")
            return 0.0
