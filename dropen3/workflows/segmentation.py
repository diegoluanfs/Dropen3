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
        """Open the modeless source-video panel using the shared export layout."""
        from .video_frames_panel import open_video_frames_panel
        return open_video_frames_panel(self)

    def gerar_imagens_do_video_com_mascara(self):
        """Open the modeless grid exporter; preserve the legacy impact mask."""
        # Unified impact masked panel v1
        from .impact_masked_panel import open_impact_masked_panel, PanelError

        def render_legacy(frames_para_extrair, crop_roi, selected_overlays=None):
            cap = cv2.VideoCapture(self.video_path)
            try:
                if not cap.isOpened():
                    raise PanelError('Could not open the selected video.')
                m_base = getattr(self, 'm_base', 0)
                c_base = getattr(self, 'c_base', 0)
                for idx in frames_para_extrair:
                    if not cap.set(cv2.CAP_PROP_POS_FRAMES, idx):
                        raise PanelError(f'Could not seek to frame {idx}.')
                    ret, frame = cap.read()
                    # Impact overlay recording v1
                    from .impact_overlay_layers import OverlayRecorder
                    _impact_overlays = OverlayRecorder(frame if ret else None)
                    if not ret:
                        raise PanelError(f'Could not read frame {idx}.')
                    # Impact frame overlay replay v2
                    from .impact_frame_overlays import METHODS, render_impact_overlays
                    if getattr(self, 'ultimo_metodo_selecionado', None) in METHODS:
                        frame = render_impact_overlays(self, idx, frame, selected_overlays)
                        if crop_roi:
                            ymin_c, ymax_c, xmin_c, xmax_c = crop_roi
                            frame = frame[ymin_c:ymax_c, xmin_c:xmax_c]
                        yield idx, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        continue
                    h_f, w_f = frame.shape[:2]

                    # 1. Draw extended yellow baseline across the entire frame
                    pt_inicio_base = (0, int(c_base))
                    pt_fim_base = (w_f, int(m_base * w_f + c_base))
                    _impact_overlays.draw('baseline', 'line', cv2.line, frame, pt_inicio_base, pt_fim_base, (0, 255, 255), 1)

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
                            _impact_overlays.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 255, 0), 2)

                        # Red line for Contact Diameter (thickness 3)
                        if p_esq is not None and p_dir is not None:
                            _impact_overlays.draw('base_diameter', 'line', cv2.line, frame, tuple(p_esq), tuple(p_dir), (0, 0, 255), 3)

                        # Magenta line for Height
                        if p_topo is not None and y_base_no_x_topo is not None:
                            _impact_overlays.draw('height', 'line', cv2.line, frame, tuple(p_topo), (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), 2)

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
                                _impact_overlays.draw('contour', 'drawContours', cv2.drawContours, frame, [hull], -1, (0, 255, 0), 2)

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
                                    _impact_overlays.draw('base_diameter', 'line', cv2.line, frame, p_esq, p_dir, (0, 0, 255), 3)  # Diameter line

                    # 3. Crop selected ROI after all drawings are applied to the frame
                    frame = _impact_overlays.render(frame, selected_overlays)
                    if crop_roi:
                        ymin_c, ymax_c, xmin_c, xmax_c = crop_roi
                        frame_crop = frame[ymin_c:ymax_c, xmin_c:xmax_c].copy()
                    else:
                        frame_crop = frame.copy()

                    frame_rgb = cv2.cvtColor(frame_crop, cv2.COLOR_BGR2RGB)
                    yield idx, frame_rgb
            finally:
                cap.release()

        return open_impact_masked_panel(self, render_legacy)

    def robust_segmentation(self, frame_gray, background):
        """Subtração de background e realce da gota em movimento."""
        diff = cv2.absdiff(background, frame_gray)
        blurred = cv2.medianBlur(diff, 5)
        _, mask = cv2.threshold(blurred, 30, 255, cv2.THRESH_BINARY)
        
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        return mask
