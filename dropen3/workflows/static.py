"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from ..compat import *
from ..science.legacy_methods import *
from ..ui.tooltip import Tooltip


class StaticMixin:
    def run_analise_normal(self):
# Define o método atual (exemplo para a função run_analise_normal)

        metodo_atual = "WCA_NORMAL" 

        # Verifica se o método mudou
        if self.ultimo_metodo_selecionado != metodo_atual:
            # Se for um método diferente, limpa a tabela
            for item in self.tree.get_children():
                self.tree.delete(item)
            # Atualiza o registro para o novo método
            self.ultimo_metodo_selecionado = metodo_atual
        
        # Se o método for o mesmo, ele ignora o 'if' e os dados novos serão 
        # acumulados com os anteriores via self.tree.insert
        
        #path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.png *.jpeg"), ("All", "*.*")])
        path = self.get_or_load_media(is_video=False)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        
        nome_arquivo = os.path.basename(self.video_path)
        img = cv2.imread(self.video_path)
        if img is None: return
        if not path: return
        self.video_path = path
        # --- EXTRAÇÃO DO NOME DO ARQUIVO ---
        nome_arquivo = os.path.basename(path) # Pega apenas 'foto.jpg' em vez do caminho todo
        img = cv2.imread(path)
        if img is None: return
        self.current_mode = "WCA"
        orig = img.copy()
        # --- LOOP DA JANELA DE ROI COM OPÇÃO DE RETORNO ---
        while True:
            # Abre a janela de seleção
            r = cv2.selectROI("Select ROI - [Enter] Confirm | [ESC] Cancel", img, showCrosshair=True)
            cv2.destroyWindow("Select ROI - [Enter] Confirm | [ESC] Cancel")
            
            x_roi, y_roi, w_roi, h_roi = r
            
            # Se o usuário apertar ESC ou fechar a janela sem selecionar, o 'w' ou 'h' será 0
            if w_roi == 0 or h_roi == 0:
                # Pergunta ao usuário se quer tentar selecionar novamente ou cancelar
                resposta = messagebox.askyesno("Invalid ROI", "No region was selected.\nDo you want to try selecting the ROI again?")
                if resposta:  # Se sim, o loop continua e abre a janela de novo
                    continue
                else:         # Se não, cancela a operação e retorna
                    return
            
            # Se chegou aqui, a ROI é válida. Vamos confirmar visualmente?
            # Se quiser dar a opção de refazer direto na imagem, fazemos um preview rápido:
            roi_preview = img[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi].copy()
            cv2.putText(roi_preview, "Confirm? [Y]-Yes | [R]-Redo ROI", (10, 20), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            
            cv2.imshow("Confirm ROI", roi_preview)
            key = cv2.waitKey(0)
            cv2.destroyWindow("Confirm ROI")
            
            if key == ord('r') or key == ord('R'):
                continue # Volta para o início do 'while True' e abre o selectROI novamente
            else:
                break # Sai do loop e continua o código normalmente

        # --- FIM DO LOOP DE RETORNO ---
        roi = img[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi]
        pontos_base = []
        roi_vis = roi.copy()
        cv2.imshow("Select Base", roi_vis)
        cv2.setMouseCallback("Select Base", selecionar_ponto_callback, param=[pontos_base, roi_vis, "Select Base"])
        while len(pontos_base) < 2:
            if cv2.waitKey(1) == 27: cv2.destroyAllWindows(); return
        cv2.destroyWindow("Select Base")
        p1, p2 = pontos_base
        y_base = max(p1[1], p2[1])
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        #gray = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(gray, 30, 150)
        edges = self.aplicar_morfologia(edges)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        #contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        # Validação de segurança contra travamentos caso nenhum contorno válido seja retornado
        if not contours:
            messagebox.showwarning("Warning", "Nenhum contorno válido foi encontrado após a morfologia.")
            return
            
        # Pega o maior contorno com base na área, garantindo um filtro mínimo contra ruídos
        c_max = max(contours, key=cv2.contourArea)
        if cv2.contourArea(c_max) < 50:
            messagebox.showwarning("Warning", "O contorno detectado é muito pequeno. Ajuste os parâmetros ou a morfologia.")
            return
        if not contours: return
        contorno = max(contours, key=cv2.contourArea).reshape(-1, 2)
        pontos = pontos_proximos_base(contorno, y_base, self.tangent_static) #self.tangent_static=altura=10 #ajustar aqui o ponto próximos para calcular a tangente
        
        # =========================================
        # VERIFICAÇÃO DA IMAGEM BINÁRIA (NOVO)
        # =========================================
        cv2.imshow("Debug - Imagem Binaria (Edges)", edges)
        cv2.waitKey(0)
        cv2.destroyWindow("Debug - Imagem Binaria (Edges)")
        
        # =========================
        # PASSO 3 — DEBUG VISUAL
         # =========================
        roi_debug = roi.copy()

        for (x, y) in pontos:
            cv2.circle(roi_debug, (x, y), 1, (255, 0, 0), -1)

        cv2.imshow("Selected Points", roi_debug)
        cv2.waitKey(0)
        cv2.destroyWindow("Selected Points")

# =========================
        esq, direi = separar_lados(pontos)
        esq, direi = esq[:40], direi[:40]
        try:
            ang_esq, slope_esq = calcular_angulo_dropy(esq, "esq")
            ang_dir, slope_dir = calcular_angulo_dropy(direi, "dir")
            ang_medio = (ang_esq + ang_dir) / 2
            cv2.drawContours(orig, [contorno + [x_roi, y_roi]], -1, (0, 255, 0), self.thick_static_contour)
            # --- ADICIONE ESTA LINHA AQUI (A BASE VERMELHA) ---
            cv2.line(orig, (x_roi + p1[0], y_roi + p1[1]), (x_roi + p2[0], y_roi + p2[1]), (0, 0, 255), self.thick_static_baseline)
# --------------------------------------------------
            for p, slope in zip([p1, p2], [slope_esq, slope_dir]):
                dx = 40
                dy = int(slope * dx)
                cv2.line(orig, (x_roi+int(p[0]-dx), y_roi+int(p[1]-dy)), (x_roi+int(p[0]+dx), y_roi+int(p[1]+dy)), (0, 255, 255), self.thick_static_tangent)
            desenhar_arco_angulo(orig, (x_roi+p1[0], y_roi+p1[1]), ang_esq, "esq")
            desenhar_arco_angulo(orig, (x_roi+p2[0], y_roi+p2[1]), ang_dir, "dir")
            cv2.putText(orig, f"Left: {ang_esq:.2f}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.putText(orig, f"Right: {ang_dir:.2f}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            cv2.putText(orig, f"Average: {ang_medio:.2f}", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

            self.display_frame(orig)
            self.lbl_status.configure(text=f"Analysis Completed: Average {ang_medio:.2f}°")
            self.tree.insert("", "end", values=(nome_arquivo, f"{ang_esq:.2f}", f"{ang_dir:.2f}", f"{ang_medio:.2f}"))
        except Exception as e: messagebox.showerror("Erro", str(e))

    def desenhar_curva_ajuste(self, img, coef, pts_y, offset_x, offset_y, cor=(255, 255, 0)):
        """Desenha a parábola resultante do ajuste polinomial x = ay² + by + c"""
        # Criamos um intervalo de Y para desenhar a curva (do ponto de contato para cima)
        y_min = int(min(pts_y))
        y_max = int(max(pts_y))
        
        curva_pts = []
        for y_val in range(y_min, y_max + 1):
            # Calcula x usando a fórmula do polinômio: x = ay² + by + c
            x_val = coef[0] * (y_val**2) + coef[1] * y_val + coef[2]
            curva_pts.append([int(x_val + offset_x), int(y_val + offset_y)])
        
        if len(curva_pts) > 1:
            pts_array = np.array(curva_pts, np.int32).reshape((-1, 1, 2))
            cv2.polylines(img, [pts_array], False, cor, 1)

    def desenhar_tangente(self, img, ponto_base, slope_dx_dy, lado, cor=(255, 0, 255)):
        x0, y0 = ponto_base
        length = 50 # Tamanho da linha visual
        
        # O slope que calculamos no polyfit é dx/dy (horizontal/vertical)
        # Para desenhar no OpenCV, precisamos converter isso em coordenadas (x, y)
        if lado == "esq":
            # No lado esquerdo, queremos que a linha suba e vá para a esquerda
            dy = -length 
            dx = dy * slope_dx_dy
        else:
            # No lado direito, queremos que a linha suba e vá para a direita
            dy = -length
            dx = dy * slope_dx_dy

        p2 = (int(x0 + dx), int(y0 + dy))
        thick_tan = getattr(self, 'thick_static_tangent', 1)
        cv2.line(img, (int(x0), int(y0)), p2, cor, thick_tan)

    def desenhar_arco_angulo(self, img, centro, angulo_valor, lado, cor=(0, 255, 0)):
        """Desenha um arco representando o ângulo de contato."""
        raio = 30  # Tamanho do arco
        espessura = 1
        
        # No OpenCV, os ângulos para a elipse começam no eixo X positivo (0°)
        # e seguem o sentido horário.
        if lado == "esq":
            # Lado esquerdo: o arco vai de 0° até -angulo (sentido anti-horário)
            start_angle = 0
            end_angle = -angulo_valor
        else:
            # Lado direito: o arco vai de 180° até 180 + angulo
            start_angle = 180
            end_angle = 180 + angulo_valor

        cv2.ellipse(img, centro, (raio, raio), 0, start_angle, end_angle, cor, espessura)

    def run_analise_avancada(self):
        metodo_atual = "WCA_AVANCADO"

        if self.ultimo_metodo_selecionado != metodo_atual:
            for item in self.tree.get_children():
                self.tree.delete(item)
            self.ultimo_metodo_selecionado = metodo_atual

        #path = self.get_or_load_media(is_video=False)
        #if not path: return
        #self.video_path = path
        path = self.get_or_load_media(is_video=False)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        
        nome_arquivo = os.path.basename(self.video_path)
        img = cv2.imread(self.video_path)
        if img is None: return
       # path = filedialog.askopenfilename(
         #   filetypes=[("Imagens", "*.jpg *.png *.jpeg"), ("All", "*.*")]
       # )
        if not path:
            return
        self.video_path = path
        nome_arquivo = os.path.basename(path)
        img = cv2.imread(path)
        if img is None:
            return

        orig = img.copy()

        # -----------------------------
        # ROI
        # -----------------------------
        r = cv2.selectROI("Selecione ROI", img, showCrosshair=True)
        cv2.destroyWindow("Selecione ROI")
        x_roi, y_roi, w_roi, h_roi = r
        if w_roi == 0 or h_roi == 0:
            return

        roi = img[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi]

        # -----------------------------
        # BASE
        # -----------------------------
        pontos_base = []
        roi_vis = roi.copy()
        cv2.imshow("Selecione Base", roi_vis)
        cv2.setMouseCallback("Selecione Base", selecionar_ponto_callback,
                            param=[pontos_base, roi_vis, "Selecione Base"])

        while len(pontos_base) < 2:
            if cv2.waitKey(1) == 27:
                cv2.destroyAllWindows()
                return

        cv2.destroyWindow("Selecione Base")

        p1, p2 = pontos_base
        y_base = max(p1[1], p2[1])

        # -----------------------------
        # PRÉ-PROCESSAMENTO (AGORA ADAPTATIVO)
        # -----------------------------
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Calcula limiares automáticos baseados na mediana da imagem
        v = np.median(gray)
        sigma = 0.33
        lower = int(max(0, (1.0 - sigma) * v))
        upper = int(min(255, (1.0 + sigma) * v))
        edges = cv2.Canny(gray, lower, upper)

        # Exclui tudo o que estiver abaixo da linha de base
        edges[int(y_base):, :] = 0

        # -----------------------------
        # CONTORNO (CORRIGIDO CONTRA REFLEXOS)
        # -----------------------------
        # RETR_EXTERNAL teoricamente ignora o que está dentro, 
        # mas reflexos muito fortes conectados à borda podem burlar isso.
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            return

        # Nova estratégia: Filtra contornos que tenham tamanho mínimo 
        # e escolhe aquele com a maior amplitude no eixo X (largura real da gota)
        contornos_validos = []
        for c in contours:
            pts = c.reshape(-1, 2)
            if len(pts) > 50: # descarta pequenos ruídos
                largura = np.max(pts[:, 0]) - np.min(pts[:, 0])
                contornos_validos.append((largura, pts))

        if not contornos_validos:
            return

        # Seleciona o contorno com maior largura horizontal (a silhueta da gota)
        contorno = max(contornos_validos, key=lambda item: item[0])[1]

        # -----------------------------
        # FILTRAR REGIÃO PRÓXIMA DA BASE (DINÂMICO)
        # -----------------------------
        # Começa com o valor configurado pelo sistema
        tolerancia_altura = self.tangent_static_pol
        minimo_pontos_obrigatorio = max(10, self.tangent_static_base_points)
        
        # LOOP DINÂMICO: Se não achar pontos, ele alarga a janela de busca até 3 vezes mais
        for tentativa in range(3):
            lista_pontos = [p for p in contorno if abs(p[1] - y_base) < tolerancia_altura]
            
            # Se achamos pontos suficientes, podemos sair do loop
            if len(lista_pontos) >= minimo_pontos_obrigatorio:
                break
                
            # Se não achou, aumenta a tolerância vertical em 50% para a próxima tentativa
            tolerancia_altura = int(tolerancia_altura * 1.5)

        # Validação final de segurança
        if len(lista_pontos) < minimo_pontos_obrigatorio:
            messagebox.showerror(
                "Erro de Detecção", 
                f"Poucos pontos próximos à base ({len(lista_pontos)} encontrados).\n\n"
                "Dicas:\n"
                "1. Melhore o contraste/iluminação da foto.\n"
                "2. Selecione a base exatamente onde a gota toca a superfície.\n"
                "3. Aumente o valor de 'tangent_static_pol' nas configurações."
            )
            return

        # Conversão segura para o array NumPy 2D
        pontos = np.array(lista_pontos)
        
        # O resto do código (x_med = np.mean...) segue igual daqui para baixo
        x_med = np.mean(pontos[:, 0])
        esq = pontos[pontos[:, 0] < x_med]
        dirr = pontos[pontos[:, 0] >= x_med]

        esq = esq[np.argsort(esq[:, 1])]
        dirr = dirr[np.argsort(dirr[:, 1])]

        def suavizar(p):
            if len(p) < 11: return p
            x = savgol_filter(p[:, 0], 11, 3)
            y = savgol_filter(p[:, 1], 11, 3)
            return np.column_stack((x, y))

        esq = suavizar(esq)
        dirr = suavizar(dirr)

        # -----------------------------
        # AJUSTE LOCAL (POLINÔMIO)
        # -----------------------------
        def calcular_angulo(pontos, lado):
            n = min(30, len(pontos))
            pts = pontos[np.argsort(pontos[:, 1])][:n]
            x = pts[:, 0]
            y = pts[:, 1]

            coef = np.polyfit(y, x, 2)
            y_contato = np.max(y)
            x_contato = coef[0] * (y_contato**2) + coef[1] * y_contato + coef[2]
            dx_dy = 2 * coef[0] * y_contato + coef[1]

            if dx_dy != 0:
                slope_v = 1 / abs(dx_dy)
                ang_base = np.degrees(np.arctan(slope_v))
            else:
                ang_base = 90.0

            if lado == "esq":
                ang = 180 - ang_base if dx_dy > 0 else ang_base
            else:
                ang = 180 - ang_base if dx_dy < 0 else ang_base
            return ang, dx_dy, (x_contato, y_contato), coef, y

        ang_esq, slope_esq, pt_esq, coef_esq, y_esq = calcular_angulo(esq, "esq")
        ang_dir, slope_dir, pt_dir, coef_dir, y_dir = calcular_angulo(dirr, "dir")
        ang_medio = (ang_esq + ang_dir) / 2

        # -----------------------------
        # DESENHO DAS TANGENTES E RESULTADOS
        # -----------------------------
        cv2.drawContours(orig, [contorno + [x_roi, y_roi]], -1, (0, 255, 0), self.thick_static_contour)
        cv2.line(orig, (x_roi+p1[0], y_roi+p1[1]), (x_roi+p2[0], y_roi+p2[1]), (0, 0, 255), self.thick_static_baseline)
        
        self.desenhar_curva_ajuste(orig, coef_esq, y_esq, x_roi, y_roi, (255, 255, 0))
        self.desenhar_curva_ajuste(orig, coef_dir, y_dir, x_roi, y_roi, (255, 255, 0))
        
        pt_esq_global = (pt_esq[0] + x_roi, pt_esq[1] + y_roi)
        pt_dir_global = (pt_dir[0] + x_roi, pt_dir[1] + y_roi)
        
        ponto_base_esq = (int(pt_esq[0] + x_roi), int(pt_esq[1] + y_roi))
        ponto_base_dir = (int(pt_dir[0] + x_roi), int(pt_dir[1] + y_roi))

        self.desenhar_arco_angulo(orig, ponto_base_esq, ang_esq, "esq")
        self.desenhar_arco_angulo(orig, ponto_base_dir, ang_dir, "dir")  

        self.desenhar_tangente(orig, ponto_base_esq, slope_esq, "esq")
        self.desenhar_tangente(orig, ponto_base_dir, slope_dir, "dir")
 
        cv2.putText(orig, f"Left: {ang_esq:.2f}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
        cv2.putText(orig, f"Right: {ang_dir:.2f}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
        cv2.putText(orig, f"Average: {ang_medio:.2f}", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)

        # -----------------------------
        # NOVO: DEBUG VISUAL DO PIPELINE
        # -----------------------------
        # 1. Cria uma versão colorida das bordas (Canny) para empilhar lado a lado
        edges_bgr = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        
        # Desenha a linha de corte da base nas bordas para conferência visual
        cv2.line(edges_bgr, (p1[0], int(y_base)), (p2[0], int(y_base)), (0, 0, 255), 2)
        
        # 2. Recorta a região correspondente na imagem final 'orig' para comparar lado a lado
        roi_final_desenhada = orig[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi]
        
        # 3. Junta as duas visões da ROI (Bordas Detectadas vs Resultado do Ajuste)
        debug_horizontal = np.hstack((edges_bgr, roi_final_desenhada))
        
        # Adiciona instruções na tela de debug
        cv2.putText(debug_horizontal, "[ENTER]: Confirmar | [ESC]: Cancelar", (10, 25), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)

        # 4. Mostra a janela de debug e aguarda ação do usuário
        cv2.imshow("Debug Visual - Pipeline de Analise", debug_horizontal)
        key = cv2.waitKey(0) & 0xFF
        cv2.destroyWindow("Debug Visual - Pipeline de Analise")

        # Se o usuário apertar ESC (27), cancela e não salva na tabela
        if key == 27:
            return

        # -----------------------------
        # FINALIZAÇÃO
        # -----------------------------
        self.display_frame(orig)

        self.tree.insert("", "end", values=(nome_arquivo, f"{ang_esq:.2f}", f"{ang_dir:.2f}", f"{ang_medio:.2f}", "N/A"))

    def select_three_points(self, img_roi):
        """
        Allows selection of 3 points with real-time elastic lines.
        Returns a list with the 3 points [(x1,y1), (x2,y2), (x3,y3)]
        """
        points = []
        temp_img = img_roi.copy()
        window_name = "Select 3 Points (Base 1, Base 2, Angle)"
        
        # State to track the mouse position for the elastic line
        mouse_pos = [0, 0]

        def click_callback(event, x, y, flags, param):
            nonlocal mouse_pos
            if event == cv2.EVENT_LBUTTONDOWN:
                points.append((x, y))
            elif event == cv2.EVENT_MOUSEMOVE:
                mouse_pos[0], mouse_pos[1] = x, y

        cv2.imshow(window_name, temp_img)
        cv2.setMouseCallback(window_name, click_callback)

        while len(points) < 3:
            viz_img = temp_img.copy()
            
            if len(points) > 0:
                # Draws circles on the confirmed points
                for p in points:
                    cv2.circle(viz_img, p, 1, (0, 0, 255), -1)
                
                # Elastic lines logic (yellow)
                if len(points) == 1:
                    # Line from the 1st point to the mouse cursor
                    cv2.line(viz_img, points[0], (mouse_pos[0], mouse_pos[1]), (0, 255, 255), 1)
                
                elif len(points) == 2:
                    # Fixed base line (red)
                    cv2.line(viz_img, points[0], points[1], (0, 0, 255), 2)
                    # Line from the 2nd point (vertex) to the mouse cursor
                    cv2.line(viz_img, points[1], (mouse_pos[0], mouse_pos[1]), (0, 255, 255), 1)

            cv2.imshow(window_name, viz_img)
            # ESC key to cancel the operation
            if cv2.waitKey(1) & 0xFF == 27:
                break

        cv2.destroyWindow(window_name)
        return points if len(points) == 3 else None

    def run_manual_analysis(self):
        """
        Executes the analysis based on manual selection of 3 points.
        """
        # 1. First, open the file selector and load the image
        path = self.get_or_load_media(is_video=False)
        if not path: return
        if path is not True:  # Se escolheu um novo arquivo, atualiza o path
            self.video_path = path
        
        nome_arquivo = os.path.basename(self.video_path)
        img = cv2.imread(self.video_path)
        if img is None: return
        #path = filedialog.askopenfilename(
        #    filetypes=[("Images", "*.jpg *.png *.jpeg"), ("All", "*.*")]
        #)
        if not path:
            return
        self.video_path = path
        file_name = os.path.basename(path)
        img = cv2.imread(path)
        if img is None:
            return

        orig = img.copy()

        # 2. ROI Selection (Necessary to define the variable 'roi')
        r = cv2.selectROI("Select the Droplet Region", img, showCrosshair=True)
        cv2.destroyWindow("Select the Droplet Region")
        
        x_roi, y_roi, w_roi, h_roi = r
        if w_roi == 0 or h_roi == 0:
            return

        # ROI VARIABLE DEFINITION
        roi = img[y_roi:y_roi+h_roi, x_roi:x_roi+w_roi]

        # 3. Call the point selection method passing the roi defined above
        pts = self.select_three_points(roi)
        
        if pts:
            p1, p2, p3 = pts # P2 is the common vertex where the angle will be measured
            
            # Calculation of vectors from the vertex (P2)
            v_base = np.array([p1[0] - p2[0], p1[1] - p2[1]])
            v_face = np.array([p3[0] - p2[0], p3[1] - p2[1]])
            
            # Normalization and angle calculation via Dot Product
            norm_b = np.linalg.norm(v_base)
            norm_f = np.linalg.norm(v_face)
            
            if norm_b > 0 and norm_f > 0:
                cos_theta = np.dot(v_base, v_face) / (norm_b * norm_f)
                angle_rad = np.arccos(np.clip(cos_theta, -1.0, 1.0))
                angle_deg = np.degrees(angle_rad)
                
                # --- Side Identification Logic ---
                # If vertex (p2) has X smaller than base point (p1), it's the left side
                # If vertex (p2) has X larger than base point (p1), it's the right side
                angle_left = "N/A"
                angle_right = "N/A"
                angle_mean = "N/A"

                if p2[0] < p1[0]:
                    angle_left = angle_deg
                    side_label = "Left"
                else:
                    angle_right = angle_deg
                    side_label = "Right"
                # Insertion in Table (Treeview)
                # Note: angle_mean here is set to N/A or the individual value, 
                # since manual measurement is made one side at a time.
                self.tree.insert("", "end", values=(
                    file_name, 
                    f"{angle_left:.2f}" if isinstance(angle_left, float) else angle_left, 
                    f"{angle_right:.2f}" if isinstance(angle_right, float) else angle_right, 
                    "Manual"
                ))
                # Adjustment of coordinates for drawing on the original image
                p1_g = (p1[0] + x_roi, p1[1] + y_roi)
                p2_g = (p2[0] + x_roi, p2[1] + y_roi)
                p3_g = (p3[0] + x_roi, p3[1] + y_roi)
                
                # Desenha final lines utilizando as variáveis da instância
                thick_base = getattr(self, 'thick_static_baseline', 2)
                thick_tan = getattr(self, 'thick_static_tangent', 1)
                
                # Draw final lines
                cv2.line(orig, p1_g, p2_g, (0, 0, 255), thick_base)      # Base
                cv2.line(orig, p2_g, p3_g, (255, 0, 255), thick_tan)    # Tangent
                
                # Text insertion
                text = f"Ang: {angle_deg:.2f} deg"
                # Put text on top-left corner
                cv2.putText(orig, text, (10, 30), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                
                # Update the interface
                self.display_frame(orig)
