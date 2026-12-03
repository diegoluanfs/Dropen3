"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from ..ui.appearance import font, ui_label, ui_button, ui_entry, ui_checkbox, tk_label, tk_entry, tk_button, value, figure_size
from ..compat import *
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip
from ..ui.branding import configure_child_window, brand_plot_windows, position_child_window


from ..ui.roi_picker import select_guided_roi


class SegmentationMixin:
    def edge_detection(self):
        """Toggle a display-only edge overlay on the current *original* frame.

        The original Home video has an independent decoder and frame index.
        Never operate on img_result_original or _analysis_latest_frame: both
        may contain processed scientific imagery from Analysis Home.
        """
        path = getattr(self, '_original_path', None) or getattr(self, 'video_path', None)
        if not path:
            messagebox.showwarning('Warning', 'Upload an image or video first!')
            return
        # Prepare the independently decoded source before changing the toggle.
        self._remember_original_media(path)
        if not self._ensure_original_media():
            messagebox.showwarning('Warning', 'Unable to open the original media.')
            return
        if getattr(self, '_original_frame', None) is None:
            if not self._seek_original_frame(self._original_frame_idx):
                messagebox.showwarning('Warning', 'Unable to decode the original frame.')
                return
        self.show_edges = not getattr(self, 'show_edges', False)
        self._sync_edge_detection_button()
        # Edge Detection always targets Home, even if Analysis Home is selected.
        self.show_source_home_view()
        if self.show_edges:
            if getattr(self, '_source_edge_contour', None) is None:
                self.lbl_status.configure(text='Edge Detection ON: no contour found on original frame.')
            else:
                self.lbl_status.configure(text='Edge Detection ON: original Home frame.')
        else:
            self.lbl_status.configure(text='Edge Detection OFF: original Home frame.')

    def fitting(self):
        """
        Realiza o ajuste circular permitindo que o usuário selecione um ROI
        para isolar a gota de interferências como a agulha.
        """
        if self.img_result_original is None:
            from tkinter import messagebox
            messagebox.showwarning("Warning", "Upload an image first!")
            return

        # 1. Seleção do ROI via OpenCV
        # Abre uma janela para selecionar a área; aperte ENTER ou ESPAÇO para confirmar
        roi = select_guided_roi(self, "Select the Droplet Region (ROI)", self.img_result_original)
        
        x_roi, y_roi, w_roi, h_roi = roi
        
        # Se o usuário cancelar ou não selecionar nada, interrompe
        if w_roi == 0 or h_roi == 0:
            return

        # 2. Recorte e Processamento apenas no ROI
        # Criamos uma cópia apenas da área selecionada
        roi_img = self.img_result_original[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi]
        
        gray = cv2.cvtColor(roi_img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        
        if not contours:
            self.lbl_status.configure(text="Error: No outline in ROI.")
            return
            
        cnt = max(contours, key=cv2.contourArea)
        points = cnt.reshape(-1, 2)
        
        # Ajustamos os pontos para as coordenadas globais da imagem original
        x_data = (points[:, 0] + x_roi).astype(float)
        y_data = (points[:, 1] + y_roi).astype(float)

        # 3. Ajuste Circular (Mínimos Quadrados)
        x_m, y_m = np.mean(x_data), np.mean(y_data)
        
        def calc_R(xc, yc):
            return np.sqrt((x_data - xc)**2 + (y_data - yc)**2)

        def f_2(c):
            Ri = calc_R(*c)
            return Ri - Ri.mean()

        center_estimate = x_m, y_m
        center_2, _ = spopt.leastsq(f_2, center_estimate)
        xc, yc = center_2
        R = calc_R(*center_2).mean()

        # 4. Definição da Baseline
        y_base = np.max(y_data)
        x_min, x_max = np.min(x_data), np.max(x_data)
        
        xbas1, ybas1 = x_min - xc, y_base - yc
        xbas2, ybas2 = x_max - xc, y_base - yc
        dx, dy = xbas2 - xbas1, ybas2 - ybas1
        dr = np.sqrt(dx**2 + dy**2)
        D = xbas1*ybas2 - xbas2*ybas1
        
        discriminant = R**2 * dr**2 - D**2
        if discriminant < 0:
            self.lbl_status.configure(text="Error: Invalid intersection in ROI.")
            return

        delta_root = np.sqrt(discriminant)
        sign_dy = np.sign(dy) if dy != 0 else 1
        
        pt1_x = (D * dy + sign_dy * dx * delta_root) / dr**2 + xc
        pt2_x = (D * dy - sign_dy * dx * delta_root) / dr**2 + xc
        pt1_y = (-D * dx + abs(dy) * delta_root) / dr**2 + yc
        pt2_y = (-D * dx - abs(dy) * delta_root) / dr**2 + yc

        # 5. Cálculo dos Ângulos
        theta1 = abs(np.degrees(-np.pi/2 + np.arctan2((yc - pt1_y), (xc - pt1_x))))
        theta2 = abs(np.degrees(np.pi/2 + np.arctan2((yc - pt2_y), (xc - pt2_x))))

        # 6. Visualização
        vis_img = self.img_result_original.copy()
        
        # Desenha o retângulo do ROI para conferência (Verde)
        cv2.rectangle(vis_img, (x_roi, y_roi), (x_roi+w_roi, y_roi+h_roi), (0, 255, 0), 1)
        
        cv2.circle(vis_img, (int(xc), int(yc)), int(R), (255, 0, 0), 2)
        cv2.line(vis_img, (int(x_min), int(y_base)), (int(x_max), int(y_base)), (0, 255, 255), 2)
        cv2.circle(vis_img, (int(pt1_x), int(pt1_y)), 6, (0, 0, 255), -1)
        cv2.circle(vis_img, (int(pt2_x), int(pt2_y)), 6, (0, 0, 255), -1)
        
        self.display_frame(vis_img, update_original=False)
        self.lbl_status.configure(text=f"WCA (ROI): L={theta1:.2f}° | R={theta2:.2f}°")
        
        self.tree.insert("", "end", values=(len(self.tree.get_children())+1, 
                                            f"{theta1:.2f}", 
                                            f"{theta2:.2f}", 
                                            "Circle Fit (ROI)"))

    def gerar_imagens_do_video_test(self):
        """
        Opens the settings window to define extraction parameters
        and process the impact video.
        """
        # --- SELECTED VIDEO VERIFICATION ---
        if not hasattr(self, 'video_path') or not self.video_path or not os.path.exists(self.video_path):
            messagebox.showwarning("Warning", "No valid video has been loaded into the system!")
            return

        # --- SETTINGS WINDOW ---
        
        from ..ui.analyze_modeless import capture_session, require_current_session
        source_session = capture_session(self)
        config_win = ctk.CTkToplevel(self)
        configure_child_window(config_win, 400, 380)
        config_win.title("Frame Extraction Settings")
        position_child_window(config_win, self, 420, 640)
        # Analyze modeless windows v1: normal movable, non-modal window.
        config_win.attributes("-topmost", False)

        ui_label(config_win, text="Video Extraction Settings", font=font('panel_title', bold=True)).pack(pady=10)

        # Main form container
        form_frame = ctk.CTkFrame(config_win)
        form_frame.pack(fill="both", expand=True, padx=15, pady=5)

        # 1. Initial Contact Frame
        ui_label(form_frame, text="Initial Contact Frame (t = 0 ms):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        entry_frame_contato = ui_entry(form_frame)
        val_default_frame = getattr(self, 'frame_contato_inicial', 9)
        entry_frame_contato.insert(0, str(val_default_frame))
        entry_frame_contato.pack(fill="x", padx=10, pady=2)

        # 2. Target Times in ms
        ui_label(form_frame, text="Target Times (ms, separated by comma):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        entry_tempos = ui_entry(form_frame)
        entry_tempos.insert(0, "0.0, 0.2, 0.5, 1.0, 2.0, 4.0, 7.0, 10.0, 15.0")
        entry_tempos.pack(fill="x", padx=10, pady=2)

        # 3. FPS Settings (Recording and File)
        fps_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        fps_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        fps_grid.columnconfigure(0, weight=1)
        fps_grid.columnconfigure(1, weight=1)

        ui_label(fps_grid, text="Recording FPS:", font=font('body', bold=True)).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ui_label(fps_grid, text="File FPS:", font=font('body', bold=True)).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_fps_gravacao = ui_entry(fps_grid)
        entry_fps_gravacao.insert(0, "10000.0")
        entry_fps_gravacao.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_fps_arquivo = ui_entry(fps_grid)
        entry_fps_arquivo.insert(0, "30.0")
        entry_fps_arquivo.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 4. Panel Layout (Rows and Columns)
        layout_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        layout_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        layout_grid.columnconfigure(0, weight=1)
        layout_grid.columnconfigure(1, weight=1)

        ui_label(layout_grid, text="Panel Rows:", font=font('body', bold=True)).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ui_label(layout_grid, text="Panel Columns:", font=font('body', bold=True)).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_rows = ui_entry(layout_grid)
        entry_rows.insert(0, "1")
        entry_rows.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_cols = ui_entry(layout_grid)
        entry_cols.insert(0, "0")  # 0 or empty will automatically match the number of frames
        entry_cols.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 5. Region of Interest (Crop ROI)
        ui_label(form_frame, text="Crop ROI (ymin, ymax, xmin, xmax):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        
        roi_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        roi_grid.pack(fill="x", padx=10, pady=2)

        ui_label(roi_grid, text="ymin:").grid(row=0, column=0, padx=2, pady=2, sticky="e")
        entry_ymin = ui_entry(roi_grid, width=70)
        entry_ymin.insert(0, "0")
        entry_ymin.grid(row=0, column=1, padx=5, pady=2)

        ui_label(roi_grid, text="ymax:").grid(row=0, column=2, padx=2, pady=2, sticky="e")
        entry_ymax = ui_entry(roi_grid, width=70)
        entry_ymax.insert(0, "350")
        entry_ymax.grid(row=0, column=3, padx=5, pady=2)

        ui_label(roi_grid, text="xmin:").grid(row=1, column=0, padx=2, pady=2, sticky="e")
        entry_xmin = ui_entry(roi_grid, width=70)
        entry_xmin.insert(0, "100")
        entry_xmin.grid(row=1, column=1, padx=5, pady=2)

        ui_label(roi_grid, text="xmax:").grid(row=1, column=2, padx=2, pady=2, sticky="e")
        entry_xmax = ui_entry(roi_grid, width=70)
        entry_xmax.insert(0, "800")
        entry_xmax.grid(row=1, column=3, padx=5, pady=2)

        # --- EXECUTE EXTRACTION ---
        def executar_processamento():
            if not require_current_session(self, source_session, config_win):
                return
            try:
                # Validation of inserted parameters
                frame_contato_inicial = int(entry_frame_contato.get().strip())
                tempos_alvo_ms = [float(t.strip()) for t in entry_tempos.get().split(",") if t.strip()]
                
                fps_gravacao = float(entry_fps_gravacao.get().strip())
                fps_arquivo = float(entry_fps_arquivo.get().strip())
                
                panel_rows = int(entry_rows.get().strip() or 1)
                panel_cols = int(entry_cols.get().strip() or 0)

                ymin = int(entry_ymin.get().strip())
                ymax = int(entry_ymax.get().strip())
                xmin = int(entry_xmin.get().strip())
                xmax = int(entry_xmax.get().strip())

                crop_roi = [ymin, ymax, xmin, xmax]

            except ValueError:
                messagebox.showerror("Input Error", "Make sure to fill in all fields with valid numbers!")
                return

            # Updates class scope for state persistence
            self.frame_contato_inicial = frame_contato_inicial

            # Output file selection
            arquivo_saida = filedialog.asksaveasfilename(
                parent=config_win,
                title="Save Sequential Panel",
                defaultextension=".png",
                filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg"), ("All Files", "*.*")]
            )
            if not arquivo_saida:
                return

            # Closes the settings window
            if not require_current_session(self, source_session, config_win):
                return
            config_win.destroy()

            # --- VIDEO PROCESSING ---
            frames_para_extrair = []
            tempos_reais_ms = []

            for t_ms in tempos_alvo_ms:
                offset_frames_arquivo = int(round((t_ms / 1000.0) * fps_gravacao))
                idx_frame_arquivo = frame_contato_inicial + offset_frames_arquivo
                t_real = ((idx_frame_arquivo - frame_contato_inicial) / fps_gravacao) * 1000.0
                
                frames_para_extrair.append(idx_frame_arquivo)
                tempos_reais_ms.append(t_real)

            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                messagebox.showerror("Error", f"Could not open video:\n{self.video_path}")
                return

            imagens_extraidas = []

            for idx in frames_para_extrair:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, frame = cap.read()
                if not ret:
                    print(f"Warning: Could not read frame {idx}. End of video reached.")
                    break
                
                if len(frame.shape) == 3:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # ROI Crop
                if crop_roi:
                    ymin_c, ymax_c, xmin_c, xmax_c = crop_roi
                    frame = frame[ymin_c:ymax_c, xmin_c:xmax_c]
                    
                imagens_extraidas.append(frame)

            cap.release()

            if not imagens_extraidas:
                messagebox.showerror("Error", "No frames could be extracted from the video.")
                return

            # --- PANEL ASSEMBLY ---
            num_quadros = len(imagens_extraidas)
            
            # Calculate grid rows and columns if columns are not explicitly set (> 0)
            if panel_cols <= 0:
                cols = num_quadros
                rows = panel_rows
            else:
                cols = panel_cols
                rows = (num_quadros + cols - 1) // cols

            fig, axes = plt.subplots(rows, cols, figsize=(2 * cols, 2.5 * rows), dpi=int(value("charts", "export_dpi")))
            
            # Flatten axes array for easy iteration regardless of dimensions (1D or 2D)
            if rows == 1 and cols == 1:
                axes = np.array([axes])
            axes_flat = axes.flatten() if isinstance(axes, np.ndarray) else [axes]

            for i, (img, t_ms) in enumerate(zip(imagens_extraidas, tempos_reais_ms)):
                ax = axes_flat[i]
                if len(img.shape) == 2 or img.shape[2] == 1:
                    ax.imshow(img, cmap='gray')
                else:
                    ax.imshow(img)
                
                ax.text(
                    0.05, 0.90, f"{t_ms:.1f} ms",
                    transform=ax.transAxes,
                    color='white',
                    fontsize=int(value("charts", "frame_annotation")),
                    fontweight='bold',
                    fontfamily=value("charts", "family"),
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.6)
                )
                
                ax.axis('off')

            # Hide any unused subplots if the grid has more spaces than extracted images
            for j in range(num_quadros, len(axes_flat)):
                axes_flat[j].axis('off')

            plt.subplots_adjust(wspace=0.02, hspace=0.02)
            plt.tight_layout()
            plt.savefig(arquivo_saida, bbox_inches='tight', pad_inches=0.05)
            brand_plot_windows(plt, owner=self)
            plt.show(block=False)

            messagebox.showinfo("Success", f"Panel successfully saved to:\n{arquivo_saida}")

        # Confirm button inside the settings window
        ui_button(config_win, text="Generate Panel", command=executar_processamento, fg_color="#1f538d").pack(pady=15, padx=20, fill="x")

    def gerar_imagens_do_video_com_mascara(self):
        """
        Generates and saves the sequential overlaid frame panel with contours,
        diameter line (red), height, and baseline obtained specifically via Method 4.
        """
        if not hasattr(self, 'video_path') or not self.video_path or not os.path.exists(self.video_path):
            messagebox.showwarning("Warning", "No valid video was loaded into the system!")
            return

        # Modeless window to define panel parameters
        from ..ui.analyze_modeless import capture_session, require_current_session
        source_session = capture_session(self)
        # Spray panel export v1: use the exact frame produced by Spray & Secondary Droplets.
        from .spray_panel_cache import (SprayPanelError, current_spray_panel_cache,
                                       validate_spray_request)
        spray_mode = getattr(self, 'current_mode', None) == 'SPRAY_IMPACT'
        spray_cache = None
        if spray_mode:
            try:
                spray_cache = current_spray_panel_cache(self)
            except SprayPanelError as exc:
                messagebox.showwarning("Spray Panel", str(exc))
                return
        config_win = ctk.CTkToplevel(self)
        configure_child_window(config_win, 400, 380)
        config_win.title("Frame Panel - Drop Impact")
        position_child_window(config_win, self, 420, 680)
        # Analyze modeless windows v1: normal movable, non-modal window.
        config_win.attributes("-topmost", False)

        ui_label(config_win, text="Extraction with Mask", font=font('panel_title', bold=True)).pack(pady=10)

        form_frame = ctk.CTkFrame(config_win)
        form_frame.pack(fill="both", expand=True, padx=15, pady=5)

        # 1. Initial Contact Frame
        ui_label(form_frame, text="Initial Contact Frame (t = 0 ms):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        entry_frame_contato = ui_entry(form_frame)
        val_default_frame = getattr(self, 'frame_contato_inicial', 9)
        entry_frame_contato.insert(0, str(val_default_frame))
        entry_frame_contato.pack(fill="x", padx=10, pady=2)

        # 2. Target Times in ms
        ui_label(form_frame, text="Target Times (ms, comma-separated):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        entry_tempos = ui_entry(form_frame)
        entry_tempos.insert(0, "0.0, 0.2, 0.5, 1.0, 2.0, 4.0, 7.0, 10.0, 15.0")
        entry_tempos.pack(fill="x", padx=10, pady=2)

        # 3. FPS Settings (Recording and File)
        fps_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        fps_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        fps_grid.columnconfigure(0, weight=1)
        fps_grid.columnconfigure(1, weight=1)

        ui_label(fps_grid, text="Recording FPS:", font=font('body', bold=True)).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ui_label(fps_grid, text="File FPS:", font=font('body', bold=True)).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_fps_gravacao = ui_entry(fps_grid)
        entry_fps_gravacao.insert(0, "10000.0")
        entry_fps_gravacao.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_fps_arquivo = ui_entry(fps_grid)
        entry_fps_arquivo.insert(0, "30.0")
        entry_fps_arquivo.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 4. Panel Layout (Rows and Columns)
        layout_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        layout_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        layout_grid.columnconfigure(0, weight=1)
        layout_grid.columnconfigure(1, weight=1)

        ui_label(layout_grid, text="Panel Rows:", font=font('body', bold=True)).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ui_label(layout_grid, text="Panel Columns:", font=font('body', bold=True)).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_rows = ui_entry(layout_grid)
        entry_rows.insert(0, "1")
        entry_rows.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_cols = ui_entry(layout_grid)
        entry_cols.insert(0, "0")  # 0 or empty will automatically match the number of frames
        entry_cols.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 5. Region of Interest (Crop ROI)
        ui_label(form_frame, text="Crop ROI (ymin, ymax, xmin, xmax):", font=font('body', bold=True)).pack(anchor="w", padx=10, pady=(10, 2))
        
        roi_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        roi_grid.pack(fill="x", padx=10, pady=2)

        ui_label(roi_grid, text="ymin:").grid(row=0, column=0, padx=2, pady=2, sticky="e")
        entry_ymin = ui_entry(roi_grid, width=70)
        entry_ymin.insert(0, str(0 if spray_mode else getattr(self, 'crop_ymin', 0)))
        entry_ymin.grid(row=0, column=1, padx=5, pady=2)

        ui_label(roi_grid, text="ymax:").grid(row=0, column=2, padx=2, pady=2, sticky="e")
        entry_ymax = ui_entry(roi_grid, width=70)
        entry_ymax.insert(0, str(spray_cache.shape[0] if spray_mode else getattr(self, 'crop_ymax', 350)))
        entry_ymax.grid(row=0, column=3, padx=5, pady=2)

        ui_label(roi_grid, text="xmin:").grid(row=1, column=0, padx=2, pady=2, sticky="e")
        entry_xmin = ui_entry(roi_grid, width=70)
        entry_xmin.insert(0, str(0 if spray_mode else getattr(self, 'crop_xmin', 100)))
        entry_xmin.grid(row=1, column=1, padx=5, pady=2)

        ui_label(roi_grid, text="xmax:").grid(row=1, column=2, padx=2, pady=2, sticky="e")
        entry_xmax = ui_entry(roi_grid, width=70)
        entry_xmax.insert(0, str(spray_cache.shape[1] if spray_mode else getattr(self, 'crop_xmax', 800)))
        entry_xmax.grid(row=1, column=3, padx=5, pady=2)

        def processar_mascara_metodo4():
            if not require_current_session(self, source_session, config_win):
                return
            try:
                frame_contato_inicial = int(entry_frame_contato.get().strip())
                tempos_alvo_ms = [float(t.strip()) for t in entry_tempos.get().split(",") if t.strip()]
                
                fps_gravacao = float(entry_fps_gravacao.get().strip())
                fps_arquivo = float(entry_fps_arquivo.get().strip())
                
                panel_rows = int(entry_rows.get().strip() or 1)
                panel_cols = int(entry_cols.get().strip() or 0)

                ymin = int(entry_ymin.get().strip())
                ymax = int(entry_ymax.get().strip())
                xmin = int(entry_xmin.get().strip())
                xmax = int(entry_xmax.get().strip())
                crop_roi = [ymin, ymax, xmin, xmax]
            except ValueError:
                messagebox.showerror("Input Error", "Please fill all fields with valid numbers!")
                return

            if spray_mode:
                try:
                    validate_spray_request(self, spray_cache, frame_contato_inicial,
                                           tempos_alvo_ms, fps_gravacao, crop_roi)
                except SprayPanelError as exc:
                    messagebox.showwarning("Spray Panel", str(exc), parent=config_win)
                    return
            self.frame_contato_inicial = frame_contato_inicial
            if not spray_mode:
                self.crop_ymin, self.crop_ymax = ymin, ymax
                self.crop_xmin, self.crop_xmax = xmin, xmax

            arquivo_saida = filedialog.asksaveasfilename(
                parent=config_win,
                title="Save Panel with Mask",
                defaultextension=".png",
                filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg"), ("All Files", "*.*")]
            )
            if not arquivo_saida:
                return

            if not require_current_session(self, source_session, config_win):
                return
            if spray_mode:
                try:
                    validate_spray_request(self, spray_cache, frame_contato_inicial,
                                           tempos_alvo_ms, fps_gravacao, crop_roi)
                except SprayPanelError as exc:
                    messagebox.showwarning("Spray Panel", str(exc), parent=config_win)
                    return
            config_win.destroy()

            frames_para_extrair = []
            tempos_reais_ms = []

            for t_ms in tempos_alvo_ms:
                offset_frames = int(round((t_ms / 1000.0) * fps_gravacao))
                idx_frame = frame_contato_inicial + offset_frames
                t_real = ((idx_frame - frame_contato_inicial) / fps_gravacao) * 1000.0
                frames_para_extrair.append(idx_frame)
                tempos_reais_ms.append(t_real)

            cap = None
            if not spray_mode:
                cap = cv2.VideoCapture(self.video_path)
                if not cap.isOpened():
                    messagebox.showerror("Error", f"Could not open video:\n{self.video_path}")
                    return

            imagens_mascaradas = []

            # Baseline line parameters (y = m*x + c)
            m_base = getattr(self, 'm_base', 0)
            c_base = getattr(self, 'c_base', 0)

            for idx in frames_para_extrair:
                if spray_mode:
                    try:
                        imagens_mascaradas.append(spray_cache.read(idx, crop_roi))
                    except SprayPanelError as exc:
                        messagebox.showerror("Spray Panel", str(exc))
                        return
                    continue
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, frame = cap.read()
                if not ret:
                    continue

                h_f, w_f = frame.shape[:2]

                # 1. Draw extended yellow baseline across the entire frame
                pt_inicio_base = (0, int(c_base))
                pt_fim_base = (w_f, int(m_base * w_f + c_base))
                cv2.line(frame, pt_inicio_base, pt_fim_base, (0, 255, 255), 1)

                # 2. Check if real-time processing results exist (M4 Cache)
                if hasattr(self, 'm4_results_per_frame') and idx in self.m4_results_per_frame:
                    res_m4 = self.m4_results_per_frame[idx]
                    hull = res_m4.get('hull')
                    p_esq = res_m4.get('p_esq')
                    p_dir = res_m4.get('p_dir')
                    p_topo = res_m4.get('p_topo')
                    y_base_no_x_topo = res_m4.get('y_base_no_x_topo')

                    # Green contour
                    if hull is not None:
                        cv2.drawContours(frame, [hull], -1, (0, 255, 0), 2)

                    # Red line for Contact Diameter (thickness 3)
                    if p_esq is not None and p_dir is not None:
                        cv2.line(frame, tuple(p_esq), tuple(p_dir), (0, 0, 255), 3)

                    # Magenta line for Height
                    if p_topo is not None and y_base_no_x_topo is not None:
                        cv2.line(frame, tuple(p_topo), (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), 2)

                else:
                    # Fallback processing for frames without cache
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    if hasattr(self, 'background_gray') and self.background_gray is not None and gray.shape == self.background_gray.shape:
                        diff = cv2.absdiff(gray, self.background_gray)
                        clean = cv2.bilateralFilter(diff, 5, 75, 75)
                        _, mask = cv2.threshold(clean, 15, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    else:
                        clean = cv2.bilateralFilter(frame, 5, 75, 75)
                        gray_clean = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
                        _, mask = cv2.threshold(gray_clean, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

                    # Crop below baseline
                    for x in range(w_f):
                        y_limite = int(m_base * x + c_base)
                        if 0 <= y_limite < h_f:
                            mask[y_limite:, x] = 0

                    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    if cnts:
                        c = min(cnts, key=lambda ct: abs(cv2.moments(ct)["m10"]/(cv2.moments(ct)["m00"]+1e-5) - w_f/2))
                        min_area = self.params.get("min_area", 300) if hasattr(self, 'params') else 300
                        if cv2.contourArea(c) > min_area:
                            hull = cv2.convexHull(c)
                            cv2.drawContours(frame, [hull], -1, (0, 255, 0), 2)

                            # Find and draw red base line
                            pts_na_base = []
                            for pt in c:
                                px, py = pt[0][0], pt[0][1]
                                y_esperado = m_base * px + c_base
                                if abs(py - y_esperado) <= 3:
                                    pts_na_base.append((px, int(y_esperado)))

                            if len(pts_na_base) >= 2:
                                pts_na_base = sorted(pts_na_base, key=lambda p: p[0])
                                p_esq = pts_na_base[0]
                                p_dir = pts_na_base[-1]
                                cv2.line(frame, p_esq, p_dir, (0, 0, 255), 3)  # Diameter line

                # 3. Crop selected ROI after all drawings are applied to the frame
                if crop_roi:
                    ymin_c, ymax_c, xmin_c, xmax_c = crop_roi
                    frame_crop = frame[ymin_c:ymax_c, xmin_c:xmax_c].copy()
                else:
                    frame_crop = frame.copy()

                frame_rgb = cv2.cvtColor(frame_crop, cv2.COLOR_BGR2RGB)
                imagens_mascaradas.append(frame_rgb)

            if cap is not None:
                cap.release()

            if not imagens_mascaradas:
                messagebox.showerror("Error", "No frame could be processed.")
                return

            # Final panel rendering with rows and columns support
            num_quadros = len(imagens_mascaradas)
            
            if panel_cols <= 0:
                cols = num_quadros
                rows = panel_rows
            else:
                cols = panel_cols
                rows = (num_quadros + cols - 1) // cols

            fig, axes = plt.subplots(rows, cols, figsize=(3 * cols, 3.5 * rows), dpi=int(value("charts", "export_dpi")))
            
            if rows == 1 and cols == 1:
                axes = np.array([axes])
            axes_flat = axes.flatten() if isinstance(axes, np.ndarray) else [axes]

            for i, (img, t_ms) in enumerate(zip(imagens_mascaradas, tempos_reais_ms)):
                ax = axes_flat[i]
                if len(img.shape) == 2 or img.shape[2] == 1:
                    ax.imshow(img, cmap='gray')
                else:
                    ax.imshow(img)
                
                ax.text(
                    0.05, 0.90, f"{t_ms:.1f} ms",
                    transform=ax.transAxes,
                    color='white',
                    fontsize=int(value("charts", "frame_annotation")),
                    fontweight='bold',
                    fontfamily=value("charts", "family"),
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.6)
                )
                
                ax.axis('off')

            # Hide any unused subplots if the grid has more spaces than extracted images
            for j in range(num_quadros, len(axes_flat)):
                axes_flat[j].axis('off')

            plt.subplots_adjust(wspace=0.02, hspace=0.02)
            plt.tight_layout()
            plt.savefig(arquivo_saida, bbox_inches="tight", dpi=int(value("charts", "export_dpi")))
            plt.close(fig)

            messagebox.showinfo("Success", f"Panel saved at:\n{arquivo_saida}")

        ui_button(
            form_frame, 
            text="Generate Panel With Mask", 
            fg_color="#28a745", 
            hover_color="#218838",
            command=processar_mascara_metodo4
        ).pack(fill="x", padx=10, pady=15)

    def robust_segmentation(self, frame_gray, background):
        """Subtração de background e realce da gota em movimento."""
        diff = cv2.absdiff(background, frame_gray)
        blurred = cv2.medianBlur(diff, 5)
        _, mask = cv2.threshold(blurred, 30, 255, cv2.THRESH_BINARY)
        
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        return mask
