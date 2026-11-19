"""Hysteresis workflows with bounded frame and baseline selection previews."""

from ..compat import *
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip
from ..ui.branding import show_branded_preview, apply_highgui_icon
from ..ui.frame_picker import FramePicker, SEEK_EVENT
from ..ui.guidance import BASE_AUTO, FRAME_SELECT
from ..ui.roi_picker import select_guided_roi
from ..ui.navigation import frame_direction


class HysteresisMixin:
    def run_histerese_wls(self):
        """Inicializa a configuração de mídia e a seleção de base para o método WLS."""
        metodo_atual = "WCA_WLS_DINAMICO" 

        # 1. Limpa os dados residuais da tabela
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self.ultimo_metodo_selecionado = metodo_atual
        #self.usar_primeiro_frame_como_gota = False  # Garante o modo tradicional
        self.threshold_histerese = 200            # Padrão de 200 exigido
        # 2. Caixa de diálogo nativa para seleção do arquivo
        path = self.get_or_load_media(is_video=True)
        if not path: return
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
        
        idx = 0
        total = int(self.cap_histerese.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 3. Janela de Navegação Avançar/Recuar por Teclado
        frame_picker = FramePicker(self, "Config WLS: Frame", FRAME_SELECT)
        while True:
            self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = self.cap_histerese.read()
            if not ret:
                frame_picker.close()
                self.cap_histerese.release()
                messagebox.showerror("Video Error", "Unable to decode the selected frame.")
                return
            vis = frame.copy()
            frame_picker.set_frame_position(idx, total)
            frame_picker.set_status(f"Frame: {idx}/{total-1}")
            frame_picker.show(vis)
            k = frame_picker.wait_key()
            if k == SEEK_EVENT:
                idx = frame_picker.take_seek()
                continue
            if frame_direction(k) > 0: 
                idx = min(idx+1, total-1)
            elif frame_direction(k) < 0: 
                idx = max(idx-1, 0)
            elif k == 13: 
                self.histerese_frame_base = frame.copy()
                break
            elif k == 27:
                cv2.destroyAllWindows()
                if self.cap_histerese:
                    self.cap_histerese.release()
                return
                
        frame_picker.close()
        
        if self.histerese_frame_base is None:
            if self.cap_histerese:
                self.cap_histerese.release()
            return

        # 4. Callback para capturar os cliques do mouse na base
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN and len(self.histerese_pts_base) < 2:
                self.histerese_pts_base.append((x,y))
                cv2.circle(self.histerese_frame_base, (x,y), 1, (0,0,255), -1)
                base_picker.show(self.histerese_frame_base)
               
        base_picker = FramePicker(self, "Config WLS: Base", BASE_AUTO)
        base_picker.set_callback(click_ev)
        base_picker.show(self.histerese_frame_base)
        
        while len(self.histerese_pts_base) < 2:
            if base_picker.wait_key(1) == 27: 
                cv2.destroyAllWindows()
                if self.cap_histerese:
                    self.cap_histerese.release()
                return 
                
        cv2.destroyAllWindows()
        
        # Define a coordenada Y estável da base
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
                if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    apply_highgui_icon(window_name)
                show_branded_preview(window_name, self.ultimo_bin_img)
                cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                cv2.waitKey(1)
            else:
                # Se desmarcou o checkbox, fecha a janela do binário com segurança
                try:
                    cv2.destroyWindow("Binary Video WLS")
                except cv2.error:
                    pass
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            self.after(100, self.processar_proximo_frame_wls)
            return

        # --- FLUXO NORMAL DE ANÁLISE (Quando está rodando) ---
        ret, frame = self.cap_histerese.read()
        if not ret: 
            self.cap_histerese.release()
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="WLS Hysteresis Analysis Completed.")
            
            try:
                cv2.destroyWindow("Binary Video WLS")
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

        # --- EXIBIÇÃO CONDICIONAL BASEADA NO CHECKBOX E TOPMOST ---
        if bin_img is not None:
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video WLS"
                
                if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    apply_highgui_icon(window_name)
                show_branded_preview(window_name, bin_img)
                cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                cv2.waitKey(1)
            else:
                try:
                    cv2.destroyWindow("Binary Video WLS")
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
        self.after(10, self.processar_proximo_frame_wls)

    def run_histerese_wls_primeiro_frame(self):
        """
        Inicializa a configuração para análise WLS quando a gota JÁ ESTÁ
        presente no primeiro frame do vídeo (sem necessidade de background).
        """
        metodo_atual = "WCA_WLS_PRIMEIRO_FRAME" 

        # 1. Limpa os dados residuais da tabela
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self.ultimo_metodo_selecionado = metodo_atual
        self.usar_primeiro_frame_como_gota = True
        self.threshold_histerese = 0              # Padrão de 0 exigido
        # 2. Caixa de diálogo nativa para seleção do arquivo
       # path = filedialog.askopenfilename(filetypes=[("Vídeos", "*.avi *.mp4"), ("All", "*.*")])
       # if not path: 
       #     return
        # 2. Caixa de diálogo nativa para seleção do arquivo
        path = self.get_or_load_media(is_video=True)
        if not path: return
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
        
        idx = 0
        total = int(self.cap_histerese.get(cv2.CAP_PROP_FRAME_COUNT))
        
        
        # 3. Janela de Navegação Avançar/Recuar por Teclado
        frame_picker = FramePicker(self, "Config WLS: Frame", FRAME_SELECT)
        while True:
            self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = self.cap_histerese.read()
            if not ret:
                frame_picker.close()
                self.cap_histerese.release()
                messagebox.showerror("Video Error", "Unable to decode the selected frame.")
                return
            vis = frame.copy()
            frame_picker.set_frame_position(idx, total)
            frame_picker.set_status(f"Frame: {idx}/{total-1}")
            frame_picker.show(vis)
            k = frame_picker.wait_key()
            if k == SEEK_EVENT:
                idx = frame_picker.take_seek()
                continue
            if frame_direction(k) > 0: 
                idx = min(idx+1, total-1)
            elif frame_direction(k) < 0: 
                idx = max(idx-1, 0)
            elif k == 13: 
                self.histerese_frame_base = frame.copy()
                break
            elif k == 27:
                frame_picker.close()
                self.cap_histerese.release()
                return
                
        frame_picker.close()
        
        if self.histerese_frame_base is None:
            return
        
        # 4. Callback para capturar os cliques do mouse na base
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN and len(self.histerese_pts_base) < 2:
                self.histerese_pts_base.append((x,y))
                cv2.circle(self.histerese_frame_base, (x,y), 2, (0,0,255), -1)
                base_picker.show(self.histerese_frame_base)
               
        base_picker = FramePicker(self, "Config WLS: Base", BASE_AUTO)
        base_picker.set_callback(click_ev)
        base_picker.show(self.histerese_frame_base)
        
        while len(self.histerese_pts_base) < 2:
            if base_picker.wait_key(1) == 27: 
                cv2.destroyAllWindows()
                return 
                
        cv2.destroyAllWindows()
        
        # Define a coordenada Y estável da base
        self.histerese_y_base = max(self.histerese_pts_base[0][1], self.histerese_pts_base[1][1])

        # 5. Seleção da Região de Interesse (ROI) pelo usuário
        roi_box = select_guided_roi(self, "Select the Region of Interest (ROI)", self.histerese_frame_base)
        
        # Salva as coordenadas da ROI (x, y, w, h)
        if roi_box == (0, 0, 0, 0):
            self.cap_histerese.release()
            return
        self.histerese_roi = roi_box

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
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                        apply_highgui_icon(window_name)
                    show_branded_preview(window_name, self.ultimo_bin_img)
                    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                except cv2.error:
                    pass
            else:
                try:
                    cv2.destroyWindow("Binary Video WLS")
                except cv2.error:
                    pass
            self.after(100, self.processar_proximo_frame_wls_novo)
            return
        
        ret, frame = self.cap_histerese.read()
        if not ret: 
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="WLS Hysteresis Analysis Completed.")
            try:
                cv2.destroyWindow("Binary Video WLS")
            except cv2.error:
                pass
            self.cap_histerese.release()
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
                    cv2.destroyWindow("Binary Video WLS")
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
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video WLS"
                try:
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                        apply_highgui_icon(window_name)
                    show_branded_preview(window_name, bin_img)
                    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                except cv2.error:
                    pass
            else:
                # Se o usuário desmarcar, fecha a janela caso esteja aberta
                try:
                    cv2.destroyWindow("Binary Video WLS")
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
        self.after(10, self.processar_proximo_frame_wls_novo)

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
