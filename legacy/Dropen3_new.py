# =======================================================================================================================
# PROJECT TITLE: Dropen3 - AUTOMATED WETTABILITY AND CONTACT ANGLE ANALYSIS SYSTEM
# =======================================================================================================================
# Authors: Lucas Luís Bergonzi Barcellos, Carlo Antonini, Marcos José Leite Santos.
# Institution: Federal University of Rio Grande do Sul
# Department: [Nome do Departamento - ex: Engenharia Mecânica / Física / Química]
# Contact: [seu_email@instituicao.org]
# Date: June 2026
# Version: 1.0.0
# License: [Open Source / MIT / Proprietary - Conforme a política do seu laboratório]
#
# -----------------------------------------------------------------------------------------------------------------------
# SCIENTIFIC ABSTRACT & PURPOSE:
# This software provides a high-throughput computational framework for automated Contact Angle (CA) and hysteresis 
# measurements in surface wettability characterization. By processing static images and high-speed video streams, 
# the algorithm evaluates droplet geometry, base diameter, and dynamic contact angles (advancing and receding) 
# to quantify solid-liquid-gas interfacial properties under diverse experimental conditions.
#
# -----------------------------------------------------------------------------------------------------------------------
# METHODOLOGICAL REFERENCES & ALGORITHMIC FOUNDATIONS:
# The mathematical and computer vision core of this architecture is built upon the following established scientific works:
#
# 1. Edge Detection & Contour Extraction:
#    - Canny, J. (1986). A Computational Approach to Edge Detection. IEEE Transactions on Pattern Analysis and Machine 
#      Intelligence, PAMI-8(6), 679-698.
#    - Suzuki, S., & Abe, K. (1985). Topological structural analysis of digitized binary images by border following. 
#      Computer Vision, Graphics, and Image Processing, 30(1), 32-46.
#
# 2. Polynomial Fitting & Local Gradient Analysis (DroPy Logic Variant):
#    - Bateni, A., et al. (2003). Complex optimization of contact angle measurement using polynomial fitting. 
#      Journal of Colloid and Interface Science.
#    - Incorporates specialized geometric formulations derived from standard Axisymmetric Drop Shape Analysis (ADSA).
#
# 3. Weighted Least Squares (WLS) Optimization for Contact Angles:
#    - Cleveland, W. S. (1979). Robust Locally Weighted Regression and Smoothing Scatterplots. Journal of the American 
#      Statistical Association, 74(368), 829-836. (Adapted here for spatial point proximity weighting near the three-phase contact line).
#
# 4. Signal Smoothing (Dynamic Video Analysis):
#    - Savitzky, A., & Golay, M. J. (1964). Smoothing and Differentiation of Data by Simplified Least Squares Procedures. 
#      Analytical Chemistry, 36(8), 1627-1639. (Implemented via Savitzky-Golay filtering for temporal hysteresis curves).
#
# -----------------------------------------------------------------------------------------------------------------------
# AI-ASSISTED PROGRAMMING DECLARATION:
# In compliance with international publishing standards on research integrity (e.g., COPE, Elsevier, and IEEE guidelines 
# regarding generative AI tools):
# Large Language Models (LLMs), specifically Google Gemini, were utilized as an assistive technology during the 
# development of this source code. The AI was strictly employed for structural code refactoring, translation of 
# internal user interfaces from Portuguese to English, optimization of graphical layout rendering via CustomTkinter, 
# and implementation of documentation headers. 
# All scientific logic, mathematical equations, data interpretation routines, and final code validations were exclusively 
# designed, reviewed, and approved by the human authors.
# =======================================================================================================================


import cv2
import os
import numpy as np
import tkinter as tk
import matplotlib.pyplot as plt
import scipy.optimize as spopt
import scipy.integrate as spint
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
from PIL import Image, ImageTk
import math
import pandas as pd
from scipy.signal import savgol_filter
from matplotlib import pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PIL import Image, ImageTk
import io
# Appearance Settings
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# --- Auxiliary Calculation Functions (DroPy Logic) ---
def selecionar_ponto_callback(event, x, y, flags, param):
    pontos, img, nome_janela = param
    if event == cv2.EVENT_LBUTTONDOWN:
        pontos.append((x, y))
        cv2.circle(img, (x, y), 1, (0, 0, 255), -1)
        cv2.imshow(nome_janela, img)

#def pontos_proximos_base(contorno, y_base, altura=30):
#    pontos = [p for p in contorno if abs(p[1] - y_base) < altura]
 #   return np.array(pontos)
def pontos_proximos_base(contorno, y_base, altura=40):
    pontos_validos = []

    for (x, y) in contorno:
        # Only points ABOVE the base and within the range.
        if (y_base - altura) <= y <= y_base:
            pontos_validos.append((x, y))

    return np.array(pontos_validos)
def separar_lados(pontos):
    # If 'points' is empty (0 lines), it avoids the index error.
    if pontos.size == 0:
        return np.array([]), np.array([])
        
    centro = np.mean(pontos[:, 0])
    esq = pontos[pontos[:, 0] < centro]
    dir = pontos[pontos[:, 0] >= centro]
    return esq, dir

def calcular_angulo_dropy(pontos, lado):
    x = pontos[:, 0]
    y = pontos[:, 1]
    coef = np.polyfit(x, y, 2)
    p = np.poly1d(coef)
    dp = np.polyder(p)
    
    idx = np.argmax(y)
    x0 = x[idx]
    slope = dp(x0)
    ang_base = math.degrees(math.atan(abs(slope)))

    if lado == "esq":
        ang = (180 - ang_base) if slope > 0 else ang_base
    else:
        ang = (180 - ang_base) if slope < 0 else ang_base
    return ang, slope
# to draw the tangents in the hysteresis calculation
def desenhar_tangentes(frame,p_esq,p_dir,viz_esq,viz_dir):

    h,w = frame.shape[:2]

    if viz_esq is not None and p_esq is not None:

        a,b = np.polyfit(viz_esq[:,0],viz_esq[:,1],1)

        x0,x1 = max(int(p_esq[0]-20),0),min(int(p_esq[0]+20),w-1)

        y0,y1 = a*x0+b , a*x1+b

        cv2.line(frame,(int(x0),int(y0)),(int(x1),int(y1)),(0,0,255),1)

        cv2.circle(frame,p_esq,1,(0,0,255),-1)

    if viz_dir is not None and p_dir is not None:

        a,b = np.polyfit(viz_dir[:,0],viz_dir[:,1],1)

        x0,x1 = max(int(p_dir[0]-20),0),min(int(p_dir[0]+20),w-1)

        y0,y1 = a*x0+b , a*x1+b

        cv2.line(frame,(int(x0),int(y0)),(int(x1),int(y1)),(255,0,255),1)

        cv2.circle(frame,p_dir,1,(255,0,255),-1)

    return frame
# ----------------------------
# Calculate diameter
# ----------------------------

def calcular_diametro(contorno,frame):

    coords = contorno.reshape(-1,2)

    x_min = coords[:,0].min()
    x_max = coords[:,0].max()

    diametro = x_max - x_min

    y_med = int(coords[:,1].mean())

    p1 = (x_min,y_med)
    p2 = (x_max,y_med)

    cv2.line(frame,p1,p2,(0,0,255),2)

    return diametro,p1,p2
# ----------------------------
# Internal angle
# ----------------------------

def angulo_interno_base(contorno, y_base, margem_base=5, n_pontos_tangente=15, min_pontos=4): # n_pontos_tangente deve ser ajustado

    coords = contorno.reshape(-1, 2)

    faixa = coords[np.abs(coords[:,1]-y_base) <= margem_base]

    if len(faixa) < min_pontos:
        return np.nan,np.nan,None,None,None,None

    x_min = faixa[:,0].min()
    x_max = faixa[:,0].max()

    esq = faixa[faixa[:,0] <= x_min + n_pontos_tangente]
    dir_ = faixa[faixa[:,0] >= x_max - n_pontos_tangente]

    try:

        a_esq,_ = np.polyfit(esq[:,0],esq[:,1],1)

        ang_esq = 180 - math.degrees(math.atan(a_esq))

        p_esq = (int(esq[:,0].mean()),int(esq[:,1].mean()))

        viz_esq = esq

    except:

        ang_esq = np.nan
        p_esq = None
        viz_esq = None

    try:

        a_dir,_ = np.polyfit(dir_[:,0],dir_[:,1],1)

        ang_dir = 180 + math.degrees(math.atan(a_dir))

        p_dir = (int(dir_[:,0].mean()),int(dir_[:,1].mean()))

        viz_dir = dir_

    except:

        ang_dir = np.nan
        p_dir = None
        viz_dir = None

    return ang_esq,ang_dir,p_esq,p_dir,viz_esq,viz_dir




def angulo_interno_base_wls(contorno,
                            y_base,
                            margem_base=15,
                            n_pontos_tangente=30,
                            min_pontos=5,
                            app_ref="y_base",
                            app_tol=2):
    """
      Calculation of the contact angle using
     Weighted Least Squares (WLS).

    Corrected and more robust version.
    """

    pts = contorno.reshape(-1, 2).astype(float)

    # -----------------------------
    # Region close to the baseline
    # -----------------------------
    janela_vertical = pts[
        np.abs(pts[:, 1] - y_base) <= margem_base
    ]

    if len(janela_vertical) < min_pontos:

        janela_vertical = pts[
            np.abs(pts[:, 1] - y_base) <= (margem_base + 15)
        ]

        if len(janela_vertical) < min_pontos:
            return np.nan, np.nan, None, None, None, None

    #x_min = np.min(janela_vertical[:, 0])
   # x_max = np.max(janela_vertical[:, 0])
    
    # --- APLICAÇÃO DOS NOVOS PARÂMETROS DINÂMICOS ---
    if app_ref == "x_contato":
        # Se o modo escolhido for x_contato, filtra considerando a proximidade horizontal com os extremos
        x_janela_min = np.min(janela_vertical[:, 0])
        x_janela_max = np.max(janela_vertical[:, 0])
        pts_na_base = pts[
            (np.abs(pts[:, 1] - y_base) <= app_tol) & 
            ((pts[:, 0] <= x_janela_min + app_tol*2) | (pts[:, 0] >= x_janela_max - app_tol*2))
        ]
    else:
        # Modo padrão y_base (filtra verticalmente com base nos pixels de correção definidos)
        pts_na_base = pts[np.abs(pts[:, 1] - y_base) <= app_tol]
    
    if len(pts_na_base) > 0:
        x_min = np.min(pts_na_base[:, 0])
        x_max = np.max(pts_na_base[:, 0])
    else:
        x_min = np.min(janela_vertical[:, 0])
        x_max = np.max(janela_vertical[:, 0])
    # -----------------------------------------------

    # -----------------------------
    # Initial selection of points
    # -----------------------------
    pts_esq = pts[
        (pts[:, 0] <= (x_min + n_pontos_tangente))
        &
        (np.abs(pts[:, 1] - y_base) <= (margem_base + 20))
    ]

    pts_dir = pts[
        (pts[:, 0] >= (x_max - n_pontos_tangente))
        &
        (np.abs(pts[:, 1] - y_base) <= (margem_base + 20))
    ]

    # -----------------------------
    # It only keeps the points closest to the point of contact.
    # -----------------------------
    if len(pts_esq) > n_pontos_tangente:

        dist_esq = np.sqrt(
            (pts_esq[:, 0] - x_min) ** 2 +
            (pts_esq[:, 1] - y_base) ** 2
        )

        idx = np.argsort(dist_esq)
        pts_esq = pts_esq[idx[:n_pontos_tangente]]

    if len(pts_dir) > n_pontos_tangente:

        dist_dir = np.sqrt(
            (pts_dir[:, 0] - x_max) ** 2 +
            (pts_dir[:, 1] - y_base) ** 2
        )

        idx = np.argsort(dist_dir)
        pts_dir = pts_dir[idx[:n_pontos_tangente]]

    def ajustar_tangente_individual(
        pontos,
        x_contato,
        lado="esq"
    ):

        if len(pontos) < 3:
            return np.nan, None

        try:

            x = pontos[:, 0]
            y = pontos[:, 1]

            distancias = np.abs(x - x_contato)

            max_dist = np.max(distancias)

            if max_dist == 0:
                max_dist = 1.0

            pesos = np.exp(
                -distancias / max_dist
            )

            grau = 2 if len(pontos) >= 6 else 1

            coeffs = np.polyfit(
                x,
                y,
                grau,
                w=pesos
            )

            p = np.poly1d(coeffs)

            derivada = p.deriv()

            m = float(
                derivada(x_contato)
            )

            angulo_rad = math.atan(abs(m))
            angulo_deg = math.degrees(angulo_rad)

            # -------------------------
            # Correção de quadrante
            # -------------------------
            if lado == "esq":

                ang_final = (
                    180 - angulo_deg
                    if m > 0
                    else angulo_deg
                )

            else:

                ang_final = (
                    180 - angulo_deg
                    if m < 0
                    else angulo_deg
                )

            # -------------------------------------------------------------
            # MODIFICAÇÃO: Alterna a coordenada Y do ponto visual com base 
            # na escolha feita no menu (y_base ou x_contato / polinômio)
            # -------------------------------------------------------------
            if app_ref == "y_base":
                ponto_visual = (
                    int(x_contato),
                    int(y_base)
                )
            else:
                ponto_visual = (
                    int(x_contato),
                    int(p(x_contato))
                )

            return ang_final, ponto_visual
           # ponto_visual = (
            ##    int(x_contato),
               # int(p(x_contato))
            #)
            #ponto_visual = (
             #   int(x_contato),
             #   int(y_base)
           # )

            #return ang_final, ponto_visual

        except Exception as e:

            print(
                f"Erro WLS ({lado}): {e}"
            )

            return np.nan, None

    ang_esq, p_esq = ajustar_tangente_individual(
        pts_esq,
        x_min,
        lado="esq"
    )

    ang_dir, p_dir = ajustar_tangente_individual(
        pts_dir,
        x_max,
        lado="dir"
    )

    return (
        ang_esq,
        ang_dir,
        p_esq,
        p_dir,
        pts_esq,
        pts_dir
    )

# ----------------------------
# Internal angle (new) to improve hysteresis analysis.
# ----------------------------

def angulo_interno_base_polinomial(contorno, y_base, margem_base=10, n_pontos_tangente=15, min_pontos=4):
    """
    Calculate the contact angle using a 4th-order polynomial fit. 
    according to the method of Bachmann et al. (Langmuir 2013).
    """
    coords = contorno.reshape(-1, 2)
    
    # We increased the base margin slightly to capture the initial curvature of the drop.
    faixa = coords[np.abs(coords[:,1] - y_base) <= margem_base]

    if len(faixa) < min_pontos:
        return np.nan, np.nan, None, None, None, None

    x_min = faixa[:,0].min()
    x_max = faixa[:,0].max()

    # Selection of points near the extremities.
    esq = faixa[faixa[:,0] <= x_min + n_pontos_tangente]
    dir_ = faixa[faixa[:,0] >= x_max - n_pontos_tangente]

    def calcular_angulo_polinomio(pontos, x_contato, lado='esq'):
        if len(pontos) < 5:  # Grau 4 exige no mínimo 5 pontos
            return np.nan, None
        
        # 4th Order Polynomial Fitting: y = a4*x^4 + a3*x^3 + a2*x^2 + a1*x + a0
        coeffs = np.polyfit(pontos[:,0], pontos[:,1], 4)
        p = np.poly1d(coeffs)
        
        # Derivative at the point of contact: f'(x) = 4*a4*x^3 + 3*a3*x^2 + 2*a2*x + a1
        derivada = p.deriv()
        m = derivada(x_contato)
        
        # Calculating the angle in degrees.
        # The adjustment depends on the image orientation (y increases downwards in OpenCV).
        angulo_rad = math.atan(m)
        angulo_deg = math.degrees(angulo_rad)
        
        if lado == 'esq':
            # To the left, the tangent is usually negative.
            # Correcting for the inner angle of the drop
            return abs(angulo_deg), (int(x_contato), int(p(x_contato)))
        else:
            # To the right, the tangent is usually positive.
            return abs(angulo_deg), (int(x_contato), int(p(x_contato)))

    # Left-Side Processing
    try:
        ang_esq, p_esq = calcular_angulo_polinomio(esq, x_min, lado='esq')
    except:
        ang_esq, p_esq = np.nan, None

    # Right-Side Processing
    try:
        ang_dir, p_dir = calcular_angulo_polinomio(dir_, x_max, lado='dir')
    except:
        ang_dir, p_dir = np.nan, None

    return ang_esq, ang_dir, p_esq, p_dir, esq, dir_
# ----------------------------
# Internal angle to improve hysteresis analysis.
# ----------------------------
def calcular_angulo_wls(pontos, lado):
    """
    Calculate the contact angle using Weighted Least Squares (WLS)..
    It gives more weight to points near the solid-liquid interface..
    """
    if len(pontos) < 5:
        return 0.0
    
    x = pontos[:, 0].astype(float)
    y = pontos[:, 1].astype(float)
    
    # O ponto de contato é o extremo X (mín para esq, máx para dir)
    x_contato = np.min(x) if lado == "esq" else np.max(x)
    
    # Define pesos: quanto mais longe do x_contato, menor o peso
    distancias = np.abs(x - x_contato)
    pesos = np.exp(-distancias / (np.max(distancias) + 1e-5)) # Decaimento exponencial

    # Ajuste polinomial de 2º grau pesado: y = ax² + bx + c
    # Usamos np.polyfit com o parâmetro 'w' para pesos
    try:
        coef = np.polyfit(x, y, 2, w=pesos)
        p = np.poly1d(coef)
        dp = np.polyder(p)
        
        slope = dp(x_contato)
        ang_rad = math.atan(abs(slope))
        ang_deg = math.degrees(ang_rad)
        
        # Ajuste de quadrante baseado na inclinação
        if lado == "esq":
            return (180 - ang_deg) if slope > 0 else ang_deg
        else:
            return (180 - ang_deg) if slope < 0 else ang_deg
    except:
        return 0.0

   
def desenhar_arco_angulo(img, ponto_base, angulo, lado="esq", raio=15, cor=(255, 0, 0)):
    x0, y0 = ponto_base
    if lado == "esq":
        start, end = 360 - angulo, 360
    else:
        start, end = 180, 180 + angulo
    cv2.ellipse(img, (int(x0), int(y0)), (raio, raio), 0, start, end, cor, 2)
class Tooltip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.widget.bind("<Enter>", self.show_tip)
        self.widget.bind("<Leave>", self.hide_tip)
    def render_latex(self, text):
        fig = plt.figure(figsize=(0.01, 0.01))
        fig.text(0, 0, text)
        
        canvas = FigureCanvasAgg(fig)
        buf = io.BytesIO()
        canvas.print_png(buf)
        plt.close(fig)
        
        buf.seek(0)
        img = Image.open(buf)
        return ImageTk.PhotoImage(img)
    def show_tip(self, event=None):
        if self.tip_window or not self.text:
            return
        x, y, _cx, cy = self.widget.bbox("insert")
        x = x + self.widget.winfo_rootx() + 25
        y = y + cy + self.widget.winfo_rooty() + 25
        
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True) # Remove bordas da janela
        tw.wm_geometry(f"+{x}+{y}")
        img = self.render_latex(self.text)
        label = tk.Label(tw, text=self.text, justify='left',
                         background="#ffffe0", relief='solid', borderwidth=1,
                         font=("tahoma", "9", "normal"), padx=5, pady=2)
        label.pack(ipadx=1)

    def hide_tip(self, event=None):
        tw = self.tip_window
        self.tip_window = None
        if tw:
            tw.destroy()
class Dropen3App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Dropen3 - Wettability Analysis")
        self.geometry("1280x900")

        self.cap = None
        self.video_playing = False
        self.analysis_active = False
        self.current_frame_idx = 0
        self.total_frames = 0
        self.after_id = None
       # self.current_mode = "WCA" # Modo padrão inicial
        self.show_edges = False
        # Variáveis de Zoom para Análise Estática
        self.zoom_factor = 1.0
        self.img_result_original = None
        self.roi_zoom = None 
        self.dragging = False
        self.start_x = 0
        self.start_y = 0

        # No __init__:
        self.zoom_window_size = 150  # Tamanho da janelinha de zoom (quadrada)
        self.magnification = 5.0     # Nível de ampliação da lupa
        self.zoom_label = None       # Widget da lupa
        self.ultimo_metodo_selecionado = None
        # Variáveis para a nova análise de Velocidade
        # --- ADICIONE ESTA LINHA AQUI ---
        self.zoom_hover_enabled = False # Estado inicial desativado
        self.cap_vel = None
        self.vel_active = False
        
        self.setup_ui()
        # No final do __init__ (após self.setup_ui())
        self.threshold_histerese = 200  # Valor padrão
        self.threshold_impact = 30  # Valor padrão
        self.tangent_static = 40  # Valor padrão
        self.tangent_static_pol = 15
        self.tangent_static_base_points = 20
        self.n_pontos_tangente_val = 15  # Novo valor padrão
        self.min_pontos_fit = 4  # Valor inicial padrão para a trava de segurança
        # --- ADIÇÃO: Variáveis unificadas de espessura para Static, Histerese e Impacto ---
        self.thick_static_contour = 2
        self.thick_static_baseline = 2
        self.thick_static_tangent = 1

        self.thick_his_contour = 1
        self.thick_his_baseline = 2
        self.thick_his_tangent = 1

        self.thick_impact_contour = 2
        self.thick_impact_baseline = 2
        self.thick_impact_height = 2
        # --------------------------------------------------------------------------------
        self.ajustes_container = None    # Referência para o frame dinâmico
        # AGORA você desativa a propagação
        self.view_container.grid_propagate(False)
        self.view_container.pack_propagate(False)
    def setup_ui(self):
        # A criação de self.menu_bar foi completamente eliminada daqui.

        self.main_layout = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.main_layout.pack(fill="both", expand=True)

        self.sidebar = ctk.CTkFrame(self.main_layout, width=220, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        # --- NOVO BLOCO PARA INSERIR LOGO ---
        try:
            img_logo_path = "logo-1.png" 
            img_logo_pil = Image.open(img_logo_path)
            self.logo_image = ctk.CTkImage(light_image=img_logo_pil, 
                                           dark_image=img_logo_pil, 
                                           size=(100, 100))
            
            self.logo_label = ctk.CTkLabel(self.sidebar, image=self.logo_image, text="")
            self.logo_label.pack(pady=(0, 0))
        except Exception as e:
            print(f"Error loading logo: {e}")
        # ------------------------------------

        # O label do título já existente (ajustei o pady para ficar logo abaixo da imagem)
        ctk.CTkLabel(self.sidebar, text="Dropen3", font=("Roboto", 20, "bold")).pack(pady=(10, 30))
        #ctk.CTkLabel(self.sidebar, text="TRINITY", font=("Roboto", 24, "bold")).pack(pady=30)
        self.menu_container = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.menu_container.pack(fill="x", padx=10)
        self.create_main_menu()

        self.view_container = ctk.CTkFrame(self.main_layout, corner_radius=15)
        self.view_container.pack(side="right", fill="both", expand=True, padx=20, pady=10)
            
        # --- NOVO MENU SUPERIOR ---
        self.top_toolbar = ctk.CTkFrame(self.view_container, height=40, fg_color="#222", corner_radius=10)
        self.top_toolbar.pack(fill="x", padx=15, pady=(15, 0))
        
        btn_home = ctk.CTkButton(self.top_toolbar, text="Home", width=80, fg_color="#1f538d", command=self.show_home_view)
        btn_home.pack(side="left", padx=5, pady=5)
        Tooltip(btn_home, "Return to the main dashboard and reset the current view.")
        #ctk.CTkButton(self.top_toolbar, text="Import", width=100, command=self.load_media).pack(side="left", padx=5, pady=5)
        btn_import = ctk.CTkButton(self.top_toolbar, text="Import", width=100, command=self.load_media)
        btn_import.pack(side="left", padx=5, pady=5)
        Tooltip(btn_import, "Load image or video files from your computer for analysis.") # Adicione esta linha
        btn_Edge = ctk.CTkButton(self.top_toolbar, text="Edge detection", width=100, command=self.edge_detection)
        btn_Edge.pack(side="left", padx=10, pady=5)
        Tooltip(btn_Edge, "Toggle the silhouette detection to highlight the droplet's boundaries.")
        #btn_fitting = ctk.CTkButton(self.top_toolbar, text="Fitting", width=100, fg_color="#28a745", command=self.fitting)
       # btn_fitting.pack(side="left", padx=5, pady=5)
        # Separador visual sutil idêntico ao solicitado
    
        separator = ctk.CTkLabel(self.top_toolbar, text=" | ", text_color="#555555")
        separator.pack(side="left", padx=5, pady=5)
        #Tooltip(btn_fitting, "Apply a circular regression to calculate the contact angle within a selected area.")
        btn_analyze = ctk.CTkButton(self.top_toolbar, text="Analyze", width=100, command=self.show_analyze_options)
        btn_analyze.pack(side="left", padx=10, pady=5)
        Tooltip(btn_analyze, "Open the menu to generate evolution graphs and statistical distributions.")
        btn_datatable = ctk.CTkButton(self.top_toolbar, text="Data Table", width=100, command=self.show_data_table)
        btn_datatable.pack(side="left", padx=10, pady=5)
        Tooltip(btn_datatable, "View and manage the numerical results of your measurements in a spreadsheet format.")
        btn_save = ctk.CTkButton(self.top_toolbar, text="Save Data", width=100, command=self.save_data_table)
        btn_save.pack(side="left", padx=5, pady=5)
        btn_save_img = ctk.CTkButton(self.top_toolbar, text="Save Image", width=100, command=self.save_current_image)
        btn_save_img.pack(side="left", padx=5, pady=5)
        Tooltip(btn_save, "Export the current measurement table to an external file.")
        btn_reset = ctk.CTkButton(self.top_toolbar, text="Reset", width=100, fg_color="#6c757d", command=self.reset_analysis)
        btn_reset.pack(side="left", padx=5, pady=5)
        Tooltip(btn_reset, "Clear all current progress and return the application to its initial state.")

        # Área Central - Stack de visualização (Canvas e Tabela)
        self.center_stack = ctk.CTkFrame(self.view_container, fg_color="transparent")
        self.center_stack.pack(fill="both", expand=True, padx=15, pady=15)

        self.canvas_view = ctk.CTkLabel(self.center_stack, text="Awaiting media...", 
                                       fg_color="#0a0a0a", corner_radius=10)
        self.canvas_view.pack(fill="both", expand=True)

        # Widget de Tabela (Oculto inicialmente) com Suporte a Abas
        self.table_container = ctk.CTkFrame(self.center_stack, fg_color="#1a1a1a")
        
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#2b2b2b", foreground="white", fieldbackground="#2b2b2b", borderwidth=0)
        style.map("Treeview", background=[('selected', '#1f538d')])
        
        # Notebook para gerenciar as abas de tabelas
        self.table_notebook = ttk.Notebook(self.table_container)
        self.table_notebook.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        # Aba 1: Tabela Principal
        self.tab_main = ctk.CTkFrame(self.table_notebook, fg_color="#2b2b2b")
        self.table_notebook.add(self.tab_main, text="Main Data")
        
        self.tree = ttk.Treeview(self.tab_main, columns=(), show="headings")
        self.tree.pack(side="left", fill="both", expand=True)
        self.scrollbar = ttk.Scrollbar(self.tab_main, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")

        # Aba 2: Tabela de Gotas Secundárias
        self.tab_secondary = ctk.CTkFrame(self.table_notebook, fg_color="#2b2b2b")
        self.table_notebook.add(self.tab_secondary, text="Secondary Droplets")
        
        self.tree_secondary = ttk.Treeview(self.tab_secondary, columns=(), show="headings")
        self.tree_secondary.pack(side="left", fill="both", expand=True)
        self.scrollbar_sec = ttk.Scrollbar(self.tab_secondary, orient="vertical", command=self.tree_secondary.yview)
        self.tree_secondary.configure(yscrollcommand=self.scrollbar_sec.set)
        self.scrollbar_sec.pack(side="right", fill="y")

        # --- ALTERAR ESTE BLOCO DE BINDINGS PARA ZOOM ---
        self.canvas_view.bind("<MouseWheel>", self.on_mouse_wheel)  # Windows / macOS
        self.canvas_view.bind("<Button-4>", self.on_mouse_wheel)    # Linux (Scroll para cima)
        self.canvas_view.bind("<Button-5>", self.on_mouse_wheel)    # Linux (Scroll para baixo)
        self.canvas_view.bind("<Enter>", lambda e: self.canvas_view.focus_set()) # Garante foco automático ao passar o mouse
        
        self.canvas_view.bind("<Button-1>", self.on_click_press)
        self.canvas_view.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas_view.bind("<ButtonRelease-1>", self.on_click_release)
        # -----------------------------------------------
        
        self.canvas_view.bind("<Motion>", self.on_mouse_move)
        self.canvas_view.bind("<Leave>", self.hide_zoom_window) # Esconde quando o mouse sai
        
        self.controls_panel = ctk.CTkFrame(self.view_container, height=120, fg_color="#1a1a1a", corner_radius=10)
        self.controls_panel.pack(fill="x", side="bottom", padx=15, pady=(0, 15))

        self.btns_wrapper = ctk.CTkFrame(self.controls_panel, fg_color="transparent")
        self.btns_wrapper.pack(expand=True)

        self.btn_prev = ctk.CTkButton(self.btns_wrapper, text="⏪", width=40, height= 20, command=self.prev_frame)
        self.btn_prev.grid(row=0, column=0, padx=5, pady=10)
        self.btn_play = ctk.CTkButton(self.btns_wrapper, text="START", width=90, height= 20, command=self.toggle_video)
        self.btn_play.grid(row=0, column=1, padx=5, pady=10)
        self.btn_next = ctk.CTkButton(self.btns_wrapper, text="⏩", width=40, height= 20, command=self.next_frame)
        self.btn_next.grid(row=0, column=2, padx=5, pady=10)

        ctk.CTkLabel(self.btns_wrapper, text=" | ").grid(row=0, column=3, padx=10)

        self.btn_start_an = ctk.CTkButton(self.btns_wrapper, text="START ANALYSIS", width=40, height= 20, 
                                         fg_color="#28a745", hover_color="#218838", 
                                         command=self.start_analysis)
        self.btn_start_an.grid(row=0, column=4, padx=5, pady=10)
        
        self.btn_pause_an = ctk.CTkButton(self.btns_wrapper, text="PAUSE ANALYSIS", width=40, height= 20, 
                                         fg_color="#dc3545", hover_color="#c82333", 
                                         command=self.pause_analysis)
        self.btn_pause_an.grid(row=0, column=5, padx=5, pady=10)
        
        self.btn_reset_an = ctk.CTkButton(self.btns_wrapper, text="RESET", width=40, height= 20, 
                                         fg_color="#6c757d", hover_color="#5a6268", 
                                         command=self.reset_all)
        self.btn_reset_an.grid(row=0, column=6, padx=5, pady=10)
        
        self.btn_restart_an = ctk.CTkButton(self.btns_wrapper, text="RESTART", width=40, height= 20, 
                                         fg_color="#6c757d", hover_color="#5a6268", 
                                         command=self.restart_video)
        self.btn_restart_an.grid(row=0, column=7, padx=5, pady=10)
        
        ctk.CTkLabel(self.btns_wrapper, text=" | ").grid(row=0, column=8, padx=10)

        self.btn_zoom_in = ctk.CTkButton(self.btns_wrapper, text="🔍+", width=40, height= 20, command=lambda: self.apply_zoom(1.2))
        self.btn_zoom_in.grid(row=0, column=9, padx=2)
        self.btn_zoom_out = ctk.CTkButton(self.btns_wrapper, text="🔍-", width=40, height= 20, command=lambda: self.apply_zoom(0.8))
        self.btn_zoom_out.grid(row=0, column=10, padx=2)
        # --- ADICIONE ESTE BOTÃO DE RESET AQUI ---
        self.btn_zoom_reset = ctk.CTkButton(self.btns_wrapper, text="🔍 Reset", width=60, height=20, fg_color="#555555", command=self.reset_zoom)
        self.btn_zoom_reset.grid(row=0, column=11, padx=2)
        # ----------------------------------------
        # --- ADICIONE ESTAS LINHAS AQUI PARA CRIAR O BOTÃO DE LUPA ---
        self.btn_toggle_zoom = ctk.CTkButton(
            self.btns_wrapper, 
            text="🔍 Hover: OFF", 
            width=100, 
            height=20, 
            fg_color="#444444", 
            command=self.toggle_zoom_hover
        )
        self.btn_toggle_zoom.grid(row=0, column=12, padx=5)
        
                # --- SLIDERS PARA NAVEGAR PELA IMAGEM AMPLIADA ---
        self.pan_x_var = tk.DoubleVar(value=0.5)
        self.pan_y_var = tk.DoubleVar(value=0.5)

        # Slider horizontal: deslocamento lateral
        self.slider_pan_lateral = ctk.CTkSlider(
                self.center_stack,
                from_=0.0,
                to=1.0,
                variable=self.pan_x_var,
                command=self.atualizar_pan_zoom
        )
        self.slider_pan_lateral.place(
                relx=0.5, rely=1.0, anchor="s",
                relwidth=0.75, y=-10
        )

        # Slider vertical: deslocamento inferior/superior
        self.slider_pan_inferior = ctk.CTkSlider(
                self.center_stack,
                from_=1.0,
                to=0.0,
                variable=self.pan_y_var,
                orientation="vertical",
                command=self.atualizar_pan_zoom
        )
        self.slider_pan_inferior.place(
                relx=1.0, rely=0.5, anchor="e",
                relheight=0.75
        )
        
        # -------------------------------------------------------------
        # --- NOVA ADIÇÃO: O SLIDER INTEGRADO LOGO ABAIXO NA LINHA 1 (row=1) ---
        self.video_slider_var = tk.DoubleVar(value=0)
        self.video_slider = ctk.CTkSlider(
            self.btns_wrapper, 
            from_=0, 
            to=100, # Valor genérico inicial, será reajustado ao carregar a mídia
            variable=self.video_slider_var,
            command=self.on_slider_move
        )
        # O slider ocupa toda a largura abaixo dos botões (columnspan engloba todas as colunas)
        self.video_slider.grid(row=1, column=0, columnspan=13, sticky="ew", pady=(5, 5), padx=2)
        # --- ADIÇÃO: Rótulo pequeno e centralizado para a contagem de frames ---
        self.lbl_frame_counter = ctk.CTkLabel(self.btns_wrapper, text="Frame: 0 / 0", font=("Roboto", 11), text_color="#aaaaaa")
        self.lbl_frame_counter.grid(row=2, column=0, columnspan=13, pady=(2, 2))

        self.lbl_status = ctk.CTkLabel(self.view_container, text="Waiting for file to load...")
        self.lbl_status.pack(side="bottom")
        
    
    def edge_detection(self):
        """
        Aplica Canny e findContours para destacar a silhueta da gota.
        """
        if self.img_result_original is None:
            messagebox.showwarning("Warning", "Upload an image first!")
            return
        self.show_edges = not self.show_edges
        # Converter para escala de cinza
        gray = cv2.cvtColor(self.img_result_original, cv2.COLOR_BGR2GRAY)
        
        # Suavização para reduzir ruído
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Detecção de bordas adaptativa (usando a mediana para os limiares)
        v = np.median(blur)
        lower = int(max(0, (1.0 - 0.33) * v))
        upper = int(min(255, (1.0 + 0.33) * v))
        edged = cv2.Canny(blur, lower, upper)

        # Dilatação para fechar possíveis gaps no contorno
        kernel = np.ones((3,3), np.uint8)
        edged = cv2.dilate(edged, kernel, iterations=1)

        # Converter para BGR para exibir colorido (contorno verde)
        result_vis = self.img_result_original.copy()
        contours, _ = cv2.findContours(edged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        
        if contours:
            c_max = max(contours, key=cv2.contourArea)
            cv2.drawContours(result_vis, [c_max], -1, (0, 255, 0), 2)
            self.current_contour = c_max # Armazena para o Fitting
            self.display_frame(result_vis, update_original=False)
            self.lbl_status.configure(text="Edges successfully detected.")
        else:
            self.lbl_status.configure(text="No outline found.")
            self.display_frame(self.img_result_original, update_original=False)
            self.lbl_status.configure(text="Border Preview: DISABLED")
    def show_important_info(self):
        """Opens a top-level popup window containing categorized software information and guidelines in tabbed layout."""
        info_win = ctk.CTkToplevel(self)
        info_win.title("Important Information & Guidelines")
        info_win.geometry("750x700")
        info_win.attributes("-topmost", True)
        
        info_win.update_idletasks()
        info_win.wait_visibility()
        info_win.grab_set()

        ctk.CTkLabel(
            info_win, 
            text="Dropen3 - Comprehensive User Guide & Documentation", 
            font=("Roboto", 18, "bold"), 
            text_color="#1f538d"
        ).pack(pady=(15, 5))

        tabview = ctk.CTkTabview(info_win, width=700, height=560)
        tabview.pack(padx=15, pady=5, fill="both", expand=True)

        # Tab 1: Overview & Guidelines
        tab_overview = tabview.add("Overview & Best Practices")
        scroll_overview = ctk.CTkScrollableFrame(tab_overview, corner_radius=10)
        scroll_overview.pack(fill="both", expand=True, padx=5, pady=5)

        overview_sections = [
            ("1. About the Software", 
             "Dropen3 is an advanced computational framework designed for high-throughput automated "
             "Contact Angle (CA), wettability hysteresis, and dynamic droplet impact analysis. It utilizes "
             "robust image processing, Canny edge detection, polynomial modeling, and Weighted Least Squares (WLS) "
             "algorithms to yield precise interfacial measurements."),
            
            ("2. General Best Practices", 
             "- Ensure the baseline is precisely horizontal or accurately calibrated before starting analysis.\n"
             "- For high-speed drop impact videos, ensure the recording starts cleanly before droplet contact.\n"
             "- Always double-check and tune threshold parameters and tangent point counts if minor contour "
             "deviations appear.\n"
             "- Make use of the ROI (Region of Interest) tools to filter out background disturbances, reflections, or needles."),
            
            ("3. Video & Image Quality Requirements", 
             "- Lighting & Contrast: High background-to-droplet contrast is essential. Backlighting is highly recommended "
             "to produce sharp droplet silhouettes.\n"
             "- Resolution & Scaling: Clear spatial scale calibration (mm/pixel) must be supplied for precise metric conversions.\n"
             "- Frame Rate (FPS): For rapid dynamic phenomena (e.g., impact spreading and retraction), high-speed camera recordings "
             "ranging from 1,000 to 10,000 FPS are strongly recommended to capture transient wetting phases accurately."),
            
            ("4. Analysis Modules Overview", 
             "- Static Angle: Evaluates equilibrium contact angles utilizing tangent or polynomial fitting.\n"
             "- Hysteresis: Tracks advancing and receding contact angles over time or volume shifts.\n"
             "- Drop Impact: Calculates impact velocities, droplet height, dynamic diameter evolution, and dimensionless numbers "
             "(Reynolds, Weber, Ohnesorge).")
        ]

        for title, text in overview_sections:
            ctk.CTkLabel(scroll_overview, text=title, font=("Roboto", 14, "bold"), text_color="#28a745").pack(anchor="w", pady=(10, 2))
            ctk.CTkLabel(scroll_overview, text=text, font=("Roboto", 12), justify="left", wraplength=650).pack(anchor="w", pady=(0, 5))

        # Tab 2: Analysis Methods
        tab_methods = tabview.add("Analysis Methods")
        scroll_methods = ctk.CTkScrollableFrame(tab_methods, corner_radius=10)
        scroll_methods.pack(fill="both", expand=True, padx=5, pady=5)

        methods_info = [
            ("1. Static Contact Angle (WCA)",
             "Evaluates the equilibrium contact angle of stationary droplets on solid surfaces.",
             [
                 ("• Tangent Method:", "Applies standard parabolic fitting around the base region to calculate contact line slopes."),
                 ("• Polynomial Fit:", "Models curvature using higher-order polynomial regression (Bachmann et al.) to compute contact angles."),
                 ("• Three Points (Manual):", "Allows manual positioning of three key points (baseline extremities and apex) for geometrical angle calculation.")
             ]),
            ("2. Hysteresis (HIS)",
             "Tracks dynamic contact angles (advancing and receding) and contact line pinning dynamics across video frames.",
             [
                 ("• Weighted Least Squares (WLS):", "Optimizes contact angle estimation by weighting points near the three-phase contact line, eliminating background dynamics via subtraction."),
                 ("• WLS (Pre-deposited Drop):", "Tailored for droplets already present in the initial frame, bypassing background subtraction through direct adaptive thresholding.")
             ]),
            ("3. Drop Impact Dynamics (DROP / SPRAY)",
             "Analyzes high-speed droplet impact, spreading factors (β), deformation rates, and secondary atomization.",
             [
                 ("• Envelope-Diameter Method:", "Measures maximum droplet width using convex hull segmentation during expansion and retraction phases."),
                 ("• Interfacial Baseline Method:", "Tracks the droplet base contact diameter directly along a pre-defined inclined/flat baseline."),
                 ("• Spray & Secondary Droplets:", "Quantifies splash phenomena, spray cone angles, secondary droplet counts, and size distributions below the baseline.")
             ])
        ]

        for main_title, main_desc, sub_methods in methods_info:
            ctk.CTkLabel(scroll_methods, text=main_title, font=("Roboto", 14, "bold"), text_color="#1f538d").pack(anchor="w", pady=(10, 2))
            ctk.CTkLabel(scroll_methods, text=main_desc, font=("Roboto", 12, "italic"), justify="left", wraplength=650).pack(anchor="w", pady=(0, 4))
            for sub_name, sub_desc in sub_methods:
                ctk.CTkLabel(scroll_methods, text=sub_name, font=("Roboto", 12, "bold"), text_color="#28a745").pack(anchor="w", padx=(15, 0), pady=(2, 1))
                ctk.CTkLabel(scroll_methods, text=sub_desc, font=("Roboto", 12), justify="left", wraplength=630).pack(anchor="w", padx=(30, 0), pady=(0, 4))

        # Tab 3: Adjustment Panels
        tab_adjustments = tabview.add("Adjustment Menus")
        scroll_adjustments = ctk.CTkScrollableFrame(tab_adjustments, corner_radius=10)
        scroll_adjustments.pack(fill="both", expand=True, padx=5, pady=5)

        adjustment_menus = [
            ("1. Static Adjustment Panels",
             "Controls parameter settings for equilibrium contact angle evaluations.",
             [
                 ("• Number of Points / Tangent Points:", "Sets the height/range of contour pixels near the base used for slope fitting."),
                 ("• Number of Points Base:", "Defines the base sampling width for manual and polynomial reference points."),
                 ("• Thickness Selectors (Contour, Baseline, Tangent):", "Customizes line thickness rendering for overlay graphics."),
                 ("• Morphology Options:", "Applies morphological dilation or erosion filters to refine boundary line continuity.")
             ]),
            ("2. Hysteresis Adjustment Panel",
             "Provides dynamic fine-tuning controls during video stream hysteresis analysis.",
             [
                 ("• Show Binary Video:", "Toggles live display of binary segmented frames in a separate window."),
                 ("• Threshold Slider:", "Sets the intensity threshold value for background subtraction and binarization."),
                 ("• Tangent Points & Minimum Fit Points:", "Adjusts spatial weighting resolution and minimum mandatory points for WLS regression."),
                 ("• Base Reference Mode (y_base vs x_contato):", "Selects baseline calculation reference (constant Y vs local contact X/polynomial intersection)."),
                 ("• Base Correction Pixels:", "Sets vertical pixel tolerance window around the physical solid boundary.")
             ]),
            ("3. Drop Impact Adjustment Panel",
             "Configures parameters for dynamic impact, spreading, and splash tracking.",
             [
                 ("• Show Binary Video:", "Toggles real-time binary segmentation feedback window."),
                 ("• Threshold Slider & Automatic Otsu Checkbox:", "Sets manual intensity cutoff or enables automatic Otsu binarization."),
                 ("• Thickness Selectors (Contour, Baseline, Height):", "Adjusts overlay drawing line widths for geometry visualization."),
                 ("• Morphology Filter Controls:", "Configures kernel size and iteration count for morphological operations.")
             ])
        ]

        for menu_title, menu_desc, controls in adjustment_menus:
            ctk.CTkLabel(scroll_adjustments, text=menu_title, font=("Roboto", 14, "bold"), text_color="#1f538d").pack(anchor="w", pady=(10, 2))
            ctk.CTkLabel(scroll_adjustments, text=menu_desc, font=("Roboto", 12, "italic"), justify="left", wraplength=650).pack(anchor="w", pady=(0, 4))
            for ctrl_name, ctrl_desc in controls:
                ctk.CTkLabel(scroll_adjustments, text=ctrl_name, font=("Roboto", 12, "bold"), text_color="#28a745").pack(anchor="w", padx=(15, 0), pady=(2, 1))
                ctk.CTkLabel(scroll_adjustments, text=ctrl_desc, font=("Roboto", 12), justify="left", wraplength=630).pack(anchor="w", padx=(30, 0), pady=(0, 4))

        # Close Button
        ctk.CTkButton(
            info_win, 
            text="Close Window", 
            fg_color="#dc3545", 
            hover_color="#c82333", 
            command=info_win.destroy
        ).pack(pady=10)
    def save_current_image(self):
        """Salva a imagem que está sendo exibida no momento no canvas."""
        if self.img_result_original is None:
            messagebox.showwarning("Warning", "There is no image to save!")
            return

        # Se houver uma imagem com marcações sendo exibida, usamos ela, caso contrário a original
        img_to_save = getattr(self, 'current_vis_img', self.img_result_original)

        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg"), ("All files", "*.*")],
            title="Save Measurement Image"
        )

        if file_path:
            try:
                # O imwrite do OpenCV espera BGR, que é o padrão usado no seu programa
                cv2.imwrite(file_path, img_to_save)
                messagebox.showinfo("Success", f"Image saved in:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save image: {e}")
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
        roi = cv2.selectROI("Select the Drop (Press ENTER)", self.img_result_original, fromCenter=False)
        cv2.destroyWindow("Select the Drop (Press ENTER)")
        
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
    # --- FIM DAS NOVAS FUNÇÕES ---
    def show_home_view(self):
        self.show_edges = False
        self.table_container.pack_forget()
        # --- REEXIBIR OS SLIDERS DE ZOOM ---
        self.slider_pan_lateral.place(relx=0.5, rely=1.0, anchor="s", relwidth=0.75, y=-10)
        self.slider_pan_inferior.place(relx=1.0, rely=0.5, anchor="e", relheight=0.75)
        # ------------------------------------
        self.canvas_view.pack(fill="both", expand=True)
        if self.img_result_original is not None:
            self.display_frame(self.img_result_original, update_original=False)
        self.lbl_status.configure(text="Active display screen")
    def show_analyze_options(self):
        # Cria uma pequena janela acima do botão
        self.option_win = ctk.CTkToplevel(self)
        self.option_win.title("Analysis Options")
        self.option_win.geometry("300x600")
        self.option_win.attributes("-topmost", True) # Garante que fique na frente

        ctk.CTkLabel(self.option_win, text="Select Chart Type", font=("Roboto", 16, "bold")).pack(pady=10)

        if self.current_mode == "WCA":
            ctk.CTkButton(self.option_win, text="Angles vs sample", command=lambda: self.plot_graph("WCA_EVO")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Distribuição (Histograma)", command=lambda: self.plot_graph("WCA_HIST")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Angles vs sample (Tree Points)", command=lambda: self.plot_graph("WCA_EVO_TWO")).pack(pady=5, padx=20, fill="x")
            
        elif self.current_mode == "HIS":
            ctk.CTkButton(self.option_win, text="Diameter vs. Time", command=lambda: self.plot_graph("HIS_DIA_TIME")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Base Diameter vs. Time", command=lambda: self.plot_graph("HIS_DIA_BASE_TIME")).pack(pady=5, padx=20, fill="x")
         
            ctk.CTkButton(self.option_win, text="CA vs. Time", command=lambda: self.plot_graph("HIS_TIME_CA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Angles vs. Diameter", command=lambda: self.plot_graph("HIS_ANG_DIA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Angles vs Contact Area", command=lambda: self.plot_graph("HIS_ANG_AREA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Contact Angle (medio) vs Diameter", command=lambda: self.plot_graph("HIS_DIA_CA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Contact Angle (medio) vs Diameter (FIT)", command=lambda: self.plot_graph("HIS_DIA_CA_FIT")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Contact Angles vs Diameter (FIT)", command=lambda: self.plot_graph("HIS_ANG_DIA_FIT")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Contact Angles vs Diameter (FIT & FILTER)", command=lambda: self.plot_graph("HIS_ANG_DIA_FIT_FILTER")).pack(pady=5, padx=20, fill="x")
            
            ctk.CTkButton(self.option_win, text="Multiple plots", command=lambda: self.plot_graph("HIS_MULT")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Multiple plots (FIT)", command=lambda: self.plot_graph("HIS_MULT_FIT")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            
            
        elif self.current_mode == "DROP":
            ctk.CTkButton(self.option_win, text="Diameter vs. Time", command=lambda: self.plot_graph("DROP_DIA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Diameter", command=lambda: self.plot_graph("DROP_BETA_DIA")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_MAX")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time (FIT)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time (Complete)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_BEFORE_AFTER")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Diameter X Height X Time", command=lambda: self.plot_graph("DROP_DIA_ALT")).pack(pady=5, padx=20, fill="x")
            
            # -------------------------------------------------------------
            # --- INTEGRAÇÃO DO PROGRAMA TEST (Extração de Imagens do Vídeo) ---
            ctk.CTkButton(self.option_win, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVA INTEGRAÇÃO: EXTRAÇÃO DE IMAGENS COM MÁSCARA ---
            ctk.CTkButton(self.option_win, text="Generate Masked Frames Panel", command=self.gerar_imagens_do_video_com_mascara, fg_color="#28a745").pack(pady=5, padx=20, fill="x")
            
        elif self.current_mode == "SPRAY_IMPACT":
            ctk.CTkButton(self.option_win, text="Diameter vs. Time", command=lambda: self.plot_graph("DROP_DIA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Diameter", command=lambda: self.plot_graph("DROP_BETA_DIA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_MAX_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time (FIT)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Beta vs Time (Complete)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY")).pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Diameter X Height X Time", command=lambda: self.plot_graph("DROP_DIA_ALT_SPRAY")).pack(pady=5, padx=20, fill="x")
            # --- NOVAS OPÇÕES DE ANÁLISE DE SPRAY E GOTAS SECUNDÁRIAS ---
            ctk.CTkButton(self.option_win, text="Spray Cone Angle vs Time", command=lambda: self.plot_graph("DROP_SPRAY_ANGLE"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Secondary Droplet Size Distribution", command=lambda: self.plot_graph("DROP_DROPLET_DIST"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Secondary Droplet Count", command=lambda: self.plot_graph("DROP_TOTAL_COUNT"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVOS BOTÕES PARA PLOTAR OS DADOS DA TABELA SECUNDÁRIA ---
            ctk.CTkButton(self.option_win, text="Secondary Droplets Diam. vs Time", command=lambda: self.plot_graph("SECONDARY_DIAM_TIME"), fg_color="#d35400").pack(pady=5, padx=20, fill="x")
            ctk.CTkButton(self.option_win, text="Secondary Droplets Histogram", command=lambda: self.plot_graph("SECONDARY_HISTOGRAM"), fg_color="#d35400").pack(pady=5, padx=20, fill="x")
            # -------------------------------------------------------------
            # -------------------------------------------------------------
            # --- INTEGRAÇÃO DO PROGRAMA TEST (Extração de Imagens do Vídeo) ---
            ctk.CTkButton(self.option_win, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVA INTEGRAÇÃO: EXTRAÇÃO DE IMAGENS COM MÁSCARA ---
            ctk.CTkButton(self.option_win, text="Generate Masked Frames Panel", command=self.gerar_imagens_do_video_com_mascara, fg_color="#28a745").pack(pady=5, padx=20, fill="x")
        
    def reset_analysis(self):
        """
        Limpa todos os dados de medições, reinicia a tabela, o status 
        e remove a mídia da visualização.
        """
        # 1. Parar reprodução de vídeo/loops ativos imediatamente
        if hasattr(self, 'after_id') and self.after_id:
            self.root.after_cancel(self.after_id) # Corrigido para self.root ou o widget mestre
            self.after_id = None
        # 2. Libera e limpa todas as referências de mídia e caminhos
        if self.cap:
            self.cap.release()
            self.cap = None
        if hasattr(self, 'cap_vel') and self.cap_vel:
            self.cap_vel.release()
            self.cap_vel = None
        if hasattr(self, 'cap_histerese') and self.cap_histerese:
            self.cap_histerese.release()
            self.cap_histerese = None
            
        self.video_path = None
        # 2. Limpar a Tabela (Treeview)
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # --- ADICIONE ESTA LINHA PARA LIMPAR A TABELA SECUNDÁRIA ---
        if hasattr(self, 'tree_secondary'):
            for item in self.tree_secondary.get_children():
                self.tree_secondary.delete(item)
        # -----------------------------------------------------------
        
        # 3. Limpar dados internos de análise
        if hasattr(self, 'vel_data'):
            self.vel_data = {"tempos": [], "posicoes": [], "diametros": [], "pre_impacto": []}
        
        if hasattr(self, 'vel_state'):
            self.vel_state = {"frame_id": 0, "impacto": False, "background": None, "diametro_pre": 1.0}

        # 4. Resetar variáveis de controle
        self.current_frame_idx = 0
        self.analysis_active = False
        self.vel_active = False
        
        # 5. Limpar a Visualização (Imagem/Canvas)
        # Removemos a referência da imagem original e limpamos o widget
        self.img_result_original = None 
        
        # --- ADIÇÃO: Zera o contador de frames visualmente ---
        if hasattr(self, 'lbl_frame_counter'):
            self.lbl_frame_counter.configure(text="Frame: 0 / 0")
        # ---------------------------------------------------
        
        # Se for um Label:
        self.canvas_view.configure(image='', text="Awaiting media...")
        self.canvas_view.image = None # Importante para evitar que o Garbage Collector falhe
        
        # Se você usa um Canvas do Tkinter em vez de Label, use:
        # self.canvas_view.delete("all")

        # 6. Atualizar Status e Feedback
        self.lbl_status.configure(text="System reset. Ready for new measurements.")
        messagebox.showinfo("Reset", "All data and images were successfully cleaned.")
    def update_base_ref_mode(self, val):
        """Atualiza o modo de referência da base (y_base ou x_contato)"""
        self.base_ref_mode = val

    def update_base_tol_value(self, val):
        """Atualiza a tolerância em pixels para a correção da base"""
        self.base_pixel_tol = int(val)
        if hasattr(self, 'lbl_base_tol_val'):
            self.lbl_base_tol_val.configure(text=f"{self.base_pixel_tol}")
    
    def mostrar_ajustes_morfologia(self, parent_frame):
        """Adiciona controles de Dilatação e Erosão em qualquer painel de ajustes."""
        ctk.CTkLabel(parent_frame, text="Morphology (Dilate/Erode)", font=("Roboto", 12, "bold"), text_color="#1f538d").pack(pady=(15, 5))
        
        # Variáveis de controle se não existirem
        if not hasattr(self, 'morph_op_var'):
            self.morph_op_var = ctk.StringVar(value="None")
        if not hasattr(self, 'morph_kernel_var'):
            self.morph_kernel_var = ctk.IntVar(value=3)
        if not hasattr(self, 'morph_iter_var'):
            self.morph_iter_var = ctk.IntVar(value=1)

        # Seletor de Operação
        self.option_morph = ctk.CTkSegmentedButton(
            parent_frame,
            values=["None", "Dilate", "Erode"],
            variable=self.morph_op_var
        )
        self.option_morph.pack(fill="x", pady=5)

        # Kernel Size
        ctk.CTkLabel(parent_frame, text="Kernel Size:").pack(anchor="w", pady=(5, 0))
        self.slider_kernel = ctk.CTkSlider(parent_frame, from_=1, to=9, number_of_steps=4, command=lambda v: self.morph_kernel_var.set(int(v)))
        self.slider_kernel.set(self.morph_kernel_var.get())
        self.slider_kernel.pack(fill="x", pady=2)

        # Iterations
        ctk.CTkLabel(parent_frame, text="Iterations:").pack(anchor="w", pady=(5, 0))
        self.slider_iter = ctk.CTkSlider(parent_frame, from_=1, to=5, number_of_steps=4, command=lambda v: self.morph_iter_var.set(int(v)))
        self.slider_iter.set(self.morph_iter_var.get())
        self.slider_iter.pack(fill="x", pady=2)

    def aplicar_morfologia(self, imagem_binaria):
        """Aplica a operação morfológica selecionada pelo usuário."""
        if not hasattr(self, 'morph_op_var'):
            return imagem_binaria
            
        op = self.morph_op_var.get()
        if op == "None":
            return imagem_binaria
            
        k_size = self.morph_kernel_var.get()
        iterations = self.morph_iter_var.get()
        
        # Garante tamanho de kernel ímpar e válido
        k_size = max(1, k_size | 1)
        kernel = np.ones((k_size, k_size), np.uint8)
        
        if op == "Dilate":
            return cv2.dilate(imagem_binaria, kernel, iterations=iterations)
        elif op == "Erode":
            return cv2.erode(imagem_binaria, kernel, iterations=iterations)
            
        return imagem_binaria
    def mostrar_ajustes_histerese(self, mostrar_otsu=False):
        """Cria um painel rolável de ajustes exclusivo para a histerese."""

        # Remove apenas o painel de ajustes atualmente registrado.
        if self.ajustes_container is not None:
            self.ajustes_container.destroy()

        # Container externo: mantém a referência usada pelos outros menus.
        self.ajustes_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        self.ajustes_container.pack(
            fill="x",
            expand=False,
            padx=10,
            pady=10
        )

        # Área rolável exclusiva deste menu.
        self.histerese_scroll = ctk.CTkScrollableFrame(
            self.ajustes_container,
            height=400,
            fg_color="transparent",
            corner_radius=8
        )
        self.histerese_scroll.pack(
            fill="x",
            expand=False
        )

        # Todos os controles da histerese ficam dentro desta área.
        painel = self.histerese_scroll

        ctk.CTkLabel(
            painel,
            text="Parameter adjustment",
            font=("Roboto", 12, "bold"),
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        # --- ADICIONE ESTE BLOCO PARA O CHECKBOX DO VÍDEO BINÁRIO ---
        if not hasattr(self, 'show_binary_var'):
            self.show_binary_var = ctk.BooleanVar(value=True)  # Começa ligado por padrão

        self.chk_show_binary = ctk.CTkCheckBox(
            painel, 
            text="Show Binary Video", 
            variable=self.show_binary_var
        )
        self.chk_show_binary.pack(anchor="w", pady=(5, 10))
        
        # --- Controle de Threshold ---
        ctk.CTkLabel(
            painel,
            text="Threshold:"
        ).pack(anchor="w")

        self.lbl_thresh_val = ctk.CTkLabel(
            painel,
            text=f"{self.threshold_histerese}"
        )
        self.lbl_thresh_val.pack(anchor="e")

        self.slider_thresh = ctk.CTkSlider(
            painel,
            from_=0,
            to=255,
            command=self.update_thresh_value
        )
        self.slider_thresh.set(self.threshold_histerese)
        self.slider_thresh.pack(fill="x", pady=5)

        
        # --- BOTÃO OTSU CONDICIONAL (Aparece apenas se mostrar_otsu for True) ---
        if mostrar_otsu:
            if not hasattr(self, 'use_otsu_var'):
                self.use_otsu_var = ctk.BooleanVar(value=True)

            self.chk_otsu = ctk.CTkCheckBox(
                master=painel, 
                text="Enable Automatic Otsu Threshold",
                variable=self.use_otsu_var
            )
            self.chk_otsu.pack(anchor="w", pady=(5, 10))
        # --- Controle de Tangent Points ---
        ctk.CTkLabel(
            painel,
            text="Tangent Points:"
        ).pack(anchor="w", pady=(10, 0))

        self.lbl_tangente_val = ctk.CTkLabel(
            painel,
            text=f"{self.n_pontos_tangente_val}"
        )
        self.lbl_tangente_val.pack(anchor="e")

        self.slider_tangente = ctk.CTkSlider(
            painel,
            from_=5,
            to=100,
            command=self.update_tangente_value
        )
        self.slider_tangente.set(self.n_pontos_tangente_val)
        self.slider_tangente.pack(fill="x", pady=5)

        # --- Controle de Minimum Fit Points ---
        ctk.CTkLabel(
            painel,
            text="Minimum Fit Points:"
        ).pack(anchor="w", pady=(10, 0))

        self.lbl_min_pontos_val = ctk.CTkLabel(
            painel,
            text=f"{self.min_pontos_fit}"
        )
        self.lbl_min_pontos_val.pack(anchor="e")

        self.slider_min_pontos = ctk.CTkSlider(
            painel,
            from_=4,
            to=100,
            command=self.update_min_pontos_fit
        )
        self.slider_min_pontos.set(self.min_pontos_fit)
        self.slider_min_pontos.pack(fill="x", pady=5)
        
        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

        # --- Seletor de Referência da Base ---
        ctk.CTkLabel(
            painel,
            text="Base Reference Mode:"
        ).pack(anchor="w", pady=(10, 0))

        if not hasattr(self, "base_ref_mode"):
            self.base_ref_mode = "y_base"

        self.option_base_ref = ctk.CTkSegmentedButton(
            painel,
            values=["y_base", "x_contato"],
            command=self.update_base_ref_mode
        )
        self.option_base_ref.set(self.base_ref_mode)
        self.option_base_ref.pack(fill="x", pady=5)

        # --- Controle de Base Correction Pixels ---
        ctk.CTkLabel(
            painel,
            text="Base Correction Pixels:"
        ).pack(anchor="w", pady=(10, 0))

        if not hasattr(self, "base_pixel_tol"):
            self.base_pixel_tol = 2

        self.lbl_base_tol_val = ctk.CTkLabel(
            painel,
            text=f"{self.base_pixel_tol}"
        )
        self.lbl_base_tol_val.pack(anchor="e")

        self.slider_base_tol = ctk.CTkSlider(
            painel,
            from_=0,
            to=20,
            number_of_steps=20,
            command=self.update_base_tol_value
        )
        self.slider_base_tol.set(self.base_pixel_tol)
        self.slider_base_tol.pack(fill="x", pady=5)

    def update_thresh_value(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.threshold_histerese = int(val)
        self.lbl_thresh_val.configure(text=f"{self.threshold_histerese}")
    def update_tangente_value(self, val):
        """Atualiza o valor de n_pontos_tangente em tempo real"""
        self.n_pontos_tangente_val = int(val)
        self.lbl_tangente_val.configure(text=f"{self.n_pontos_tangente_val}")
    def update_min_pontos_fit(self, val):
        """Atualiza o número mínimo de pontos necessários para o polyfit"""
        self.min_pontos_fit = int(val)
        self.lbl_min_pontos.configure(text=f"{self.min_pontos_fit}")
    def mostrar_ajustes_impact(self):
        """Cria um painel rolável de ajustes exclusivo para o impacto."""

        # Remove o painel de ajustes anterior, se existir, para garantir a limpeza ao retornar
        if hasattr(self, 'ajustes_container') and self.ajustes_container is not None:
            try:
                self.ajustes_container.destroy()
            except Exception:
                pass
        self.ajustes_container = None

        # Container externo padronizado igual aos outros menus
        self.ajustes_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        self.ajustes_container.pack(
            fill="x",
            expand=False,
            padx=10,
            pady=10
        )

        # Área rolável exclusiva deste menu
        self.impact_scroll = ctk.CTkScrollableFrame(
            self.ajustes_container,
            height=400,
            fg_color="transparent",
            corner_radius=8
        )
        self.impact_scroll.pack(
            fill="x",
            expand=False
        )

        painel = self.impact_scroll

        # Título do painel
        ctk.CTkLabel(
            painel, 
            text="Parameter adjustment", 
            font=("Roboto", 12, "bold"), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))
        
        # --- ADICIONE ESTE BLOCO PARA O CHECKBOX DO VÍDEO BINÁRIO ---
        if not hasattr(self, 'show_binary_var'):
            self.show_binary_var = ctk.BooleanVar(value=True)  # Ligado por padrão

        self.chk_show_binary = ctk.CTkCheckBox(
            painel, 
            text="Show Binary Video", 
            variable=self.show_binary_var
        )
        self.chk_show_binary.pack(anchor="w", pady=(5, 10))
        # -----------------------------------------------------------

        # Threshold
        ctk.CTkLabel(painel, text="Threshold:").pack(anchor="w")
        
        self.lbl_thresh_val = ctk.CTkLabel(painel, text=f"{self.threshold_impact}")
        self.lbl_thresh_val.pack(anchor="e")

        self.slider_thresh = ctk.CTkSlider(
            painel, 
            from_=0, 
            to=255, 
            command=self.update_thresh_value_impact
        )
        self.slider_thresh.set(self.threshold_impact)
        self.slider_thresh.pack(fill="x", pady=5)
        
        # Checkbox Otsu
        if not hasattr(self, 'use_otsu_var'):
            self.use_otsu_var = ctk.BooleanVar(value=True)
        self.chk_otsu = ctk.CTkCheckBox(
            master=painel, 
            text="Enable Automatic Otsu Thresholding",
            variable=self.use_otsu_var
        )
        self.chk_otsu.pack(padx=10, pady=5, anchor="w")
        
        # --- SELETORES DE ESPESSURA LADO A LADO ---
        ctk.CTkLabel(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ctk.CTkLabel(parent, text=label_text, font=("Roboto", 10)).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            # Inicializa a variável se não existir
            if not hasattr(self, var_name):
                setattr(self, var_name, 2)

            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ctk.CTkEntry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val))  # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ctk.CTkButton(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ctk.CTkButton(parent, text="+", width=22, height=22, command=lambda: alterar(1))
            btn_mais.grid(row=row, column=3, padx=1, pady=2)

        criar_seletor_linha(thick_frame, "Contour:", "thick_impact_contour", 0)
        criar_seletor_linha(thick_frame, "Baseline:", "thick_impact_baseline", 1)
        criar_seletor_linha(thick_frame, "Height:", "thick_impact_height", 2) 
        
        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

    def update_thresh_value_impact(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.threshold_impact = int(val)
        self.lbl_thresh_val.configure(text=f"{self.threshold_impact}")
    def mostrar_ajustes_static(self):
        """"Cria um painel rolável de ajustes estático."""
        # Destrói o container anterior se ele existir para forçar a atualização
        if hasattr(self, 'ajustes_container') and self.ajustes_container is not None:
            try:
                self.ajustes_container.destroy()
            except Exception:
                pass
        self.ajustes_container = None

        # Container externo.
        self.ajustes_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        self.ajustes_container.pack(
            fill="x",
            expand=False,
            padx=10,
            pady=10
        )

        # Área rolável exclusiva deste menu.
        self.static_scroll = ctk.CTkScrollableFrame(
            self.ajustes_container,
            height=400,
            fg_color="transparent",
            corner_radius=8
        )
        self.static_scroll.pack(
            fill="x",
            expand=False
        )

        # Todos os controles ficam dentro desta área rolável.
        painel = self.static_scroll

        ctk.CTkLabel(
            painel,
            text="Parameter adjustment",
            font=("Roboto", 12, "bold"),
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        ctk.CTkLabel(painel, text="Number of points:").pack(anchor="w")
        
        self.lbl_thresh_val = ctk.CTkLabel(painel, text=f"{self.tangent_static}")
        self.lbl_thresh_val.pack(anchor="e")

        self.slider_thresh = ctk.CTkSlider(
            painel,
            from_=0,
            to=50,
            command=self.update_thresh_value_static
        )
        self.slider_thresh.set(self.tangent_static)
        self.slider_thresh.pack(fill="x", pady=5)
        
        # --- Frame Linha Lado a Lado para Espessuras (Contorno, Baseline, Tangente) ---
        ctk.CTkLabel(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)
        
        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ctk.CTkLabel(parent, text=label_text, font=("Roboto", 10)).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ctk.CTkEntry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val)) # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ctk.CTkButton(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ctk.CTkButton(parent, text="+", width=22, height=22, command=lambda: alterar(1))
            btn_mais.grid(row=row, column=3, padx=1, pady=2)

        criar_seletor_linha(thick_frame, "Contour:", "thick_static_contour", 0)
        criar_seletor_linha(thick_frame, "Baseline:", "thick_static_baseline", 1)
        criar_seletor_linha(thick_frame, "Tangent:", "thick_static_tangent", 2)

    def update_thresh_value_static(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.tangent_static = int(val)
        self.lbl_thresh_val.configure(text=f"{self.tangent_static}")
    
    def mostrar_ajustes_static_pol(self):
        """Cria o painel de ajustes exclusivo para o método manual de Três Pontos."""
        # Destrói o container anterior se ele existir para forçar a atualização
        if hasattr(self, 'ajustes_container') and self.ajustes_container is not None:
            try:
                self.ajustes_container.destroy()
            except Exception:
                pass
        self.ajustes_container = None

        # Se a referência anterior não existe mais, recria o menu.
        self.ajustes_container = None

        # Container externo.
        self.ajustes_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        self.ajustes_container.pack(
            fill="x",
            expand=False,
            padx=10,
            pady=10
        )

        # Área rolável exclusiva deste menu.
        self.static_pol_scroll = ctk.CTkScrollableFrame(
            self.ajustes_container,
            height=400,
            fg_color="transparent",
            corner_radius=8
        )
        self.static_pol_scroll.pack(
            fill="x",
            expand=False
        )

        # Todos os controles ficam dentro desta área rolável.
        painel = self.static_pol_scroll

        ctk.CTkLabel(
            painel, 
            text="Parameter adjustment", 
            font=("Roboto", 12, "bold"), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        ctk.CTkLabel(painel, text="Number of points:").pack(anchor="w")
        
        self.lbl_thresh_val = ctk.CTkLabel(painel, text=f"{self.tangent_static_pol}")
        self.lbl_thresh_val.pack(anchor="e")

        self.slider_thresh = ctk.CTkSlider(
            painel, 
            from_=0, 
            to=50, 
            command=self.update_thresh_value_static_pol
        )
        self.slider_thresh.set(self.tangent_static_pol)
        self.slider_thresh.pack(fill="x", pady=5)
        
        # Para os pontos da base
        ctk.CTkLabel(painel, text="Number of points base:").pack(anchor="w", pady=(10, 0))
        
        self.lbl_base_pts_val = ctk.CTkLabel(painel, text=f"{self.tangent_static_base_points}")
        self.lbl_base_pts_val.pack(anchor="e")

        self.slider_base_pts = ctk.CTkSlider(
            painel, 
            from_=0, 
            to=50, 
            command=self.update_thresh_value_static_base_points
        )
        self.slider_base_pts.set(self.tangent_static_base_points)
        self.slider_base_pts.pack(fill="x", pady=5)

        # --- Frame Linha Lado a Lado para Espessuras (Contorno, Baseline, Tangente) ---
        ctk.CTkLabel(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ctk.CTkLabel(parent, text=label_text, font=("Roboto", 10)).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ctk.CTkEntry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val)) # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ctk.CTkButton(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ctk.CTkButton(parent, text="+", width=22, height=22, command=lambda: alterar(1))
            btn_mais.grid(row=row, column=3, padx=1, pady=2)

        criar_seletor_linha(thick_frame, "Contour:", "thick_static_contour", 0)
        criar_seletor_linha(thick_frame, "Baseline:", "thick_static_baseline", 1)
        criar_seletor_linha(thick_frame, "Tangent:", "thick_static_tangent", 2)
             
 
    def update_thresh_value_static_pol(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.tangent_static_pol = int(val)
        self.lbl_thresh_val.configure(text=f"{self.tangent_static_pol}")
    def mostrar_ajustes_static_manual(self):
        """Cria o painel de ajustes exclusivo para o método manual de Três Pontos."""
        # Destrói o container anterior se ele existir para forçar a atualização
        if hasattr(self, 'ajustes_container') and self.ajustes_container is not None:
            try:
                self.ajustes_container.destroy()
            except Exception:
                pass
        self.ajustes_container = None

        # Container externo
        self.ajustes_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        self.ajustes_container.pack(
            fill="x",
            expand=False,
            padx=10,
            pady=10
        )

        # Área rolável exclusiva
        self.static_manual_scroll = ctk.CTkScrollableFrame(
            self.ajustes_container,
            height=400,
            fg_color="transparent",
            corner_radius=8
        )
        self.static_manual_scroll.pack(
            fill="x",
            expand=False
        )

        painel = self.static_manual_scroll

        ctk.CTkLabel(
            painel, 
            text="Parameter adjustment (Manual)", 
            font=("Roboto", 12, "bold"), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        # Controles de Espessura para as linhas manuais
        ctk.CTkLabel(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ctk.CTkLabel(parent, text=label_text, font=("Roboto", 10)).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            if not hasattr(self, var_name):
                setattr(self, var_name, 2)

            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ctk.CTkEntry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val))
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ctk.CTkButton(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ctk.CTkButton(parent, text="+", width=22, height=22, command=lambda: alterar(1))
            btn_mais.grid(row=row, column=3, padx=1, pady=2)

        criar_seletor_linha(thick_frame, "Baseline:", "thick_static_baseline", 0)
        criar_seletor_linha(thick_frame, "Tangent:", "thick_static_tangent", 1)
    
    def update_thresh_value_static_base_points(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.tangent_static_base_points = int(val)
        self.lbl_thresh_val.configure(text=f"{self.tangent_static_base_points}")
    def gerar_imagens_do_video_test(self):
        """
        Opens the settings modal window to define extraction parameters
        and process the impact video.
        """
        # --- SELECTED VIDEO VERIFICATION ---
        if not hasattr(self, 'video_path') or not self.video_path or not os.path.exists(self.video_path):
            messagebox.showwarning("Warning", "No valid video has been loaded into the system!")
            return

        # --- SETTINGS MODAL WINDOW ---
        
        config_win = ctk.CTkToplevel(self)
        config_win.title("Frame Extraction Settings")
        config_win.geometry("420x640")
        config_win.attributes("-topmost", True)

        # Forces Tkinter to render the window before applying grab_set()
        config_win.update()
        config_win.grab_set()  # Blocks interaction with the main window until closed
        ctk.CTkLabel(config_win, text="Video Extraction Settings", font=("Roboto", 16, "bold")).pack(pady=10)

        # Main form container
        form_frame = ctk.CTkFrame(config_win)
        form_frame.pack(fill="both", expand=True, padx=15, pady=5)

        # 1. Initial Contact Frame
        ctk.CTkLabel(form_frame, text="Initial Contact Frame (t = 0 ms):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        entry_frame_contato = ctk.CTkEntry(form_frame)
        val_default_frame = getattr(self, 'frame_contato_inicial', 9)
        entry_frame_contato.insert(0, str(val_default_frame))
        entry_frame_contato.pack(fill="x", padx=10, pady=2)

        # 2. Target Times in ms
        ctk.CTkLabel(form_frame, text="Target Times (ms, separated by comma):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        entry_tempos = ctk.CTkEntry(form_frame)
        entry_tempos.insert(0, "0.0, 0.2, 0.5, 1.0, 2.0, 4.0, 7.0, 10.0, 15.0")
        entry_tempos.pack(fill="x", padx=10, pady=2)

        # 3. FPS Settings (Recording and File)
        fps_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        fps_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        fps_grid.columnconfigure(0, weight=1)
        fps_grid.columnconfigure(1, weight=1)

        ctk.CTkLabel(fps_grid, text="Recording FPS:", font=("Roboto", 12, "bold")).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ctk.CTkLabel(fps_grid, text="File FPS:", font=("Roboto", 12, "bold")).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_fps_gravacao = ctk.CTkEntry(fps_grid)
        entry_fps_gravacao.insert(0, "10000.0")
        entry_fps_gravacao.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_fps_arquivo = ctk.CTkEntry(fps_grid)
        entry_fps_arquivo.insert(0, "30.0")
        entry_fps_arquivo.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 4. Panel Layout (Rows and Columns)
        layout_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        layout_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        layout_grid.columnconfigure(0, weight=1)
        layout_grid.columnconfigure(1, weight=1)

        ctk.CTkLabel(layout_grid, text="Panel Rows:", font=("Roboto", 12, "bold")).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ctk.CTkLabel(layout_grid, text="Panel Columns:", font=("Roboto", 12, "bold")).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_rows = ctk.CTkEntry(layout_grid)
        entry_rows.insert(0, "1")
        entry_rows.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_cols = ctk.CTkEntry(layout_grid)
        entry_cols.insert(0, "0")  # 0 or empty will automatically match the number of frames
        entry_cols.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 5. Region of Interest (Crop ROI)
        ctk.CTkLabel(form_frame, text="Crop ROI (ymin, ymax, xmin, xmax):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        
        roi_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        roi_grid.pack(fill="x", padx=10, pady=2)

        ctk.CTkLabel(roi_grid, text="ymin:").grid(row=0, column=0, padx=2, pady=2, sticky="e")
        entry_ymin = ctk.CTkEntry(roi_grid, width=70)
        entry_ymin.insert(0, "0")
        entry_ymin.grid(row=0, column=1, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="ymax:").grid(row=0, column=2, padx=2, pady=2, sticky="e")
        entry_ymax = ctk.CTkEntry(roi_grid, width=70)
        entry_ymax.insert(0, "350")
        entry_ymax.grid(row=0, column=3, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="xmin:").grid(row=1, column=0, padx=2, pady=2, sticky="e")
        entry_xmin = ctk.CTkEntry(roi_grid, width=70)
        entry_xmin.insert(0, "100")
        entry_xmin.grid(row=1, column=1, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="xmax:").grid(row=1, column=2, padx=2, pady=2, sticky="e")
        entry_xmax = ctk.CTkEntry(roi_grid, width=70)
        entry_xmax.insert(0, "800")
        entry_xmax.grid(row=1, column=3, padx=5, pady=2)

        # --- EXECUTE EXTRACTION ---
        def executar_processamento():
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
                title="Save Sequential Panel",
                defaultextension=".png",
                filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg"), ("All Files", "*.*")]
            )
            if not arquivo_saida:
                return

            # Closes the settings modal window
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

            fig, axes = plt.subplots(rows, cols, figsize=(2 * cols, 2.5 * rows), dpi=300)
            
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
                    fontsize=8,
                    fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.6)
                )
                
                ax.axis('off')

            # Hide any unused subplots if the grid has more spaces than extracted images
            for j in range(num_quadros, len(axes_flat)):
                axes_flat[j].axis('off')

            plt.subplots_adjust(wspace=0.02, hspace=0.02)
            plt.tight_layout()
            plt.savefig(arquivo_saida, bbox_inches='tight', pad_inches=0.05)
            plt.show()

            messagebox.showinfo("Success", f"Panel successfully saved to:\n{arquivo_saida}")

        # Confirm button inside the modal
        ctk.CTkButton(config_win, text="Generate Panel", command=executar_processamento, fg_color="#1f538d").pack(pady=15, padx=20, fill="x")
    def gerar_imagens_do_video_com_mascara(self):
        """
        Generates and saves the sequential overlaid frame panel with contours,
        diameter line (red), height, and baseline obtained specifically via Method 4.
        """
        if not hasattr(self, 'video_path') or not self.video_path or not os.path.exists(self.video_path):
            messagebox.showwarning("Warning", "No valid video was loaded into the system!")
            return

        # Modal window to define panel parameters
        config_win = ctk.CTkToplevel(self)
        config_win.title("Frame Panel - Drop Impact")
        config_win.geometry("420x680")
        config_win.attributes("-topmost", True)
        config_win.update()
        config_win.grab_set()

        ctk.CTkLabel(config_win, text="Extraction with Mask", font=("Roboto", 16, "bold")).pack(pady=10)

        form_frame = ctk.CTkFrame(config_win)
        form_frame.pack(fill="both", expand=True, padx=15, pady=5)

        # 1. Initial Contact Frame
        ctk.CTkLabel(form_frame, text="Initial Contact Frame (t = 0 ms):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        entry_frame_contato = ctk.CTkEntry(form_frame)
        val_default_frame = getattr(self, 'frame_contato_inicial', 9)
        entry_frame_contato.insert(0, str(val_default_frame))
        entry_frame_contato.pack(fill="x", padx=10, pady=2)

        # 2. Target Times in ms
        ctk.CTkLabel(form_frame, text="Target Times (ms, comma-separated):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        entry_tempos = ctk.CTkEntry(form_frame)
        entry_tempos.insert(0, "0.0, 0.2, 0.5, 1.0, 2.0, 4.0, 7.0, 10.0, 15.0")
        entry_tempos.pack(fill="x", padx=10, pady=2)

        # 3. FPS Settings (Recording and File)
        fps_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        fps_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        fps_grid.columnconfigure(0, weight=1)
        fps_grid.columnconfigure(1, weight=1)

        ctk.CTkLabel(fps_grid, text="Recording FPS:", font=("Roboto", 12, "bold")).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ctk.CTkLabel(fps_grid, text="File FPS:", font=("Roboto", 12, "bold")).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_fps_gravacao = ctk.CTkEntry(fps_grid)
        entry_fps_gravacao.insert(0, "10000.0")
        entry_fps_gravacao.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_fps_arquivo = ctk.CTkEntry(fps_grid)
        entry_fps_arquivo.insert(0, "30.0")
        entry_fps_arquivo.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 4. Panel Layout (Rows and Columns)
        layout_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        layout_grid.pack(fill="x", padx=10, pady=(10, 2))
        
        layout_grid.columnconfigure(0, weight=1)
        layout_grid.columnconfigure(1, weight=1)

        ctk.CTkLabel(layout_grid, text="Panel Rows:", font=("Roboto", 12, "bold")).grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ctk.CTkLabel(layout_grid, text="Panel Columns:", font=("Roboto", 12, "bold")).grid(row=0, column=1, sticky="w", padx=2, pady=2)

        entry_rows = ctk.CTkEntry(layout_grid)
        entry_rows.insert(0, "1")
        entry_rows.grid(row=1, column=0, padx=(0, 5), pady=2, sticky="ew")

        entry_cols = ctk.CTkEntry(layout_grid)
        entry_cols.insert(0, "0")  # 0 or empty will automatically match the number of frames
        entry_cols.grid(row=1, column=1, padx=(5, 0), pady=2, sticky="ew")

        # 5. Region of Interest (Crop ROI)
        ctk.CTkLabel(form_frame, text="Crop ROI (ymin, ymax, xmin, xmax):", font=("Roboto", 12, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        
        roi_grid = ctk.CTkFrame(form_frame, fg_color="transparent")
        roi_grid.pack(fill="x", padx=10, pady=2)

        ctk.CTkLabel(roi_grid, text="ymin:").grid(row=0, column=0, padx=2, pady=2, sticky="e")
        entry_ymin = ctk.CTkEntry(roi_grid, width=70)
        entry_ymin.insert(0, str(getattr(self, 'crop_ymin', 0)))
        entry_ymin.grid(row=0, column=1, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="ymax:").grid(row=0, column=2, padx=2, pady=2, sticky="e")
        entry_ymax = ctk.CTkEntry(roi_grid, width=70)
        entry_ymax.insert(0, str(getattr(self, 'crop_ymax', 350)))
        entry_ymax.grid(row=0, column=3, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="xmin:").grid(row=1, column=0, padx=2, pady=2, sticky="e")
        entry_xmin = ctk.CTkEntry(roi_grid, width=70)
        entry_xmin.insert(0, str(getattr(self, 'crop_xmin', 100)))
        entry_xmin.grid(row=1, column=1, padx=5, pady=2)

        ctk.CTkLabel(roi_grid, text="xmax:").grid(row=1, column=2, padx=2, pady=2, sticky="e")
        entry_xmax = ctk.CTkEntry(roi_grid, width=70)
        entry_xmax.insert(0, str(getattr(self, 'crop_xmax', 800)))
        entry_xmax.grid(row=1, column=3, padx=5, pady=2)

        def processar_mascara_metodo4():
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

            self.frame_contato_inicial = frame_contato_inicial
            self.crop_ymin, self.crop_ymax = ymin, ymax
            self.crop_xmin, self.crop_xmax = xmin, xmax

            arquivo_saida = filedialog.asksaveasfilename(
                title="Save Panel with Mask",
                defaultextension=".png",
                filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg"), ("All Files", "*.*")]
            )
            if not arquivo_saida:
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

            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                messagebox.showerror("Error", f"Could not open video:\n{self.video_path}")
                return

            imagens_mascaradas = []

            # Baseline line parameters (y = m*x + c)
            m_base = getattr(self, 'm_base', 0)
            c_base = getattr(self, 'c_base', 0)

            for idx in frames_para_extrair:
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

            fig, axes = plt.subplots(rows, cols, figsize=(3 * cols, 3.5 * rows), dpi=300)
            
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
                    fontsize=8,
                    fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.6)
                )
                
                ax.axis('off')

            # Hide any unused subplots if the grid has more spaces than extracted images
            for j in range(num_quadros, len(axes_flat)):
                axes_flat[j].axis('off')

            plt.subplots_adjust(wspace=0.02, hspace=0.02)
            plt.tight_layout()
            plt.savefig(arquivo_saida, bbox_inches="tight", dpi=300)
            plt.close(fig)

            messagebox.showinfo("Success", f"Panel saved at:\n{arquivo_saida}")

        ctk.CTkButton(
            form_frame, 
            text="Generate Panel With Mask", 
            fg_color="#28a745", 
            hover_color="#218838",
            command=processar_mascara_metodo4
        ).pack(fill="x", padx=10, pady=15)
    
    def plot_graph(self, type):
        # Coleta dados da Treeview (independente de quantos arquivos/linhas existam)
        data = []
        for item in self.tree.get_children():
            data.append(self.tree.item(item)['values'])

        if not data:
            messagebox.showwarning("Warning", "The data table is empty!")
            return

        df = pd.DataFrame(data)
        
        
        plt.figure(figsize=(8, 5)) # verificar isso para corrigir as outras funções
        
        if type == "WCA_EVO":
            # 1. Criar uma cópia e converter para garantir tipos numéricos
            df_plot = df.copy()
            df_plot[3] = df_plot[3].astype(float)
            
            # 2. Ordenar o DataFrame pelo valor da coluna 3 (Ângulo Médio)
            # ascending=True garante que vá do menor para o maior
            df_plot = df_plot.sort_values(by=3, ascending=True)

            # 3. Atribuir os dados ordenados às variáveis de plotagem
            y = df_plot[3].values
            x = df_plot[0].values # Nomes dos arquivos agora seguirão a ordem do ângulo

            # 4. Plotagem
            plt.plot(x, y, marker='o', linestyle='-', color='b', label='Average Angle')
            
            # Adiciona os valores acima dos pontos para facilitar a leitura (opcional)
            for i, txt in enumerate(y):
                plt.annotate(f"{txt:.1f}", (x[i], y[i]), textcoords="offset points", xytext=(0,10), ha='center')

            plt.xticks(rotation=45)
            plt.ylabel("Contact Angle (°)")
            plt.title("Evolution of the Contact Angle (Sorted by Value)")
            plt.grid(True, axis='y', linestyle='--', alpha=0.6)
            plt.tight_layout() # Garante que os nomes dos arquivos não sejam cortados
        elif type == "DROP_SPRAY_ANGLE":
            if df.shape[1] <= 6:
                messagebox.showwarning("Warning", "Please select the 'Spray & Secondary Droplets' method to use this plot.")
                return
            
            t = pd.to_numeric(df[1], errors='coerce')
            angulo = pd.to_numeric(df[6], errors='coerce')  # Índice 6 corresponde à coluna "Cone Ângulo (°)"
            
            mask = ~t.isna() & ~angulo.isna()
            t, angulo = t[mask], angulo[mask]
            
            if t.empty:
                messagebox.showwarning("Warning", "Invalid data or wrong method selected for Spray Angle plot.")
                return
                
            plt.plot(t, angulo, color='purple', marker='o', markersize=3)
            plt.xlabel("Time (s)")
            plt.ylabel("Spray Cone Angle (°)")
            plt.title("Evolution of Spray Cone Angle During Impact")
            plt.grid(True, linestyle='--', alpha=0.5)
            
        elif type == "DROP_DROPLET_DIST":
            if df.shape[1] <= 5:
                messagebox.showwarning("Warning", "Please select the 'Spray & Secondary Droplets' method to use this plot.")
                return

            # Plota a distribuição com base nos dados da tabela ou do histórico de tamanhos
            if hasattr(self, 'data') and "size_distributions" in self.data and self.data["size_distributions"]:
                flat_sizes = [d * self.params.get("escala", 0.01) for sublist in self.data["size_distributions"] for d in sublist]
            else:
                # Fallback extraindo diretamente da coluna 5 (Diâm. Médio em px) da tabela caso o histórico esteja vazio
                diam_px = pd.to_numeric(df[5], errors='coerce').fillna(0).values
                flat_sizes = [d * self.params.get("escala", 0.01) for d in diam_px if d > 0]

            if flat_sizes:
                plt.hist(flat_sizes, bins=20, color='teal', edgecolor='black', alpha=0.7)
                plt.xlabel("Secondary Droplet Diameter (mm)")
                plt.ylabel("Frequency Count")
                plt.title("Size Distribution of Secondary Droplets (Splash/Spray)")
            else:
                plt.text(0.5, 0.5, "No droplet size data available or wrong method selected.", horizontalalignment='center', transform=plt.gca().transAxes)
            plt.grid(True, linestyle='--', alpha=0.5)

        elif type == "DROP_TOTAL_COUNT":
            if df.shape[1] <= 4:
                messagebox.showwarning("Warning", "Please select the 'Spray & Secondary Droplets' method to use this plot.")
                return

            t = pd.to_numeric(df[1], errors='coerce')
            total_gotas = pd.to_numeric(df[4], errors='coerce')  # Índice 4 corresponde à coluna "Total Gotas"
            
            mask = ~t.isna() & ~total_gotas.isna()
            t, total_gotas = t[mask], total_gotas[mask]
            
            if t.empty:
                messagebox.showwarning("Warning", "Invalid data or wrong method selected for Total Droplet Count plot.")
                return

            plt.plot(t, total_gotas, color='blue', marker='o', markersize=3)
            plt.xlabel("Time (s)")
            plt.ylabel("Total Droplet Count")
            plt.title("Evolution of Total Droplet Count Over Time")
            plt.grid(True, linestyle='--', alpha=0.5)
        
        elif type == "SECONDARY_DIAM_TIME":
            # Coleta dados da tabela secundária (self.tree_secondary)
            sec_data = []
            for item in self.tree_secondary.get_children():
                sec_data.append(self.tree_secondary.item(item)['values'])

            if not sec_data:
                messagebox.showwarning("Warning", "A tabela de gotas secundárias está vazia!")
                return

            df_sec = pd.DataFrame(sec_data)
            # Coluna 1 = Tempo (s), Coluna 4 = Diâmetro (mm)
            t = pd.to_numeric(df_sec[1], errors='coerce')
            d_mm = pd.to_numeric(df_sec[4], errors='coerce')

            mask = ~t.isna() & ~d_mm.isna()
            t, d_mm = t[mask], d_mm[mask]

            if not t.empty:
                plt.scatter(t, d_mm, color='darkorange', s=15, alpha=0.7)
                plt.xlabel("Time (s)")
                plt.ylabel("Secondary Droplet Diameter (mm)")
                plt.title("Secondary Droplets Diameter vs Time")
                plt.grid(True, linestyle='--', alpha=0.5)
            else:
                messagebox.showwarning("Warning", "Nenhum dado numérico válido encontrado na tabela secundária.")

        elif type == "SECONDARY_HISTOGRAM":
            # Coleta dados da tabela secundária (self.tree_secondary)
            sec_data = []
            for item in self.tree_secondary.get_children():
                sec_data.append(self.tree_secondary.item(item)['values'])

            if not sec_data:
                messagebox.showwarning("Warning", "A tabela de gotas secundárias está vazia!")
                return

            df_sec = pd.DataFrame(sec_data)
            # Coluna 4 = Diâmetro em mm das gotas secundárias
            d_mm = pd.to_numeric(df_sec[4], errors='coerce').dropna().values

            if len(d_mm) > 0:
                plt.hist(d_mm, bins=20, color='coral', edgecolor='black', alpha=0.75)
                plt.xlabel("Secondary Droplet Diameter (mm)")
                plt.ylabel("Frequency Count")
                plt.title("Size Distribution of Secondary Droplets")
                plt.grid(True, linestyle='--', alpha=0.5)
            else:
                messagebox.showwarning("Warning", "Nenhum dado de diâmetro válido encontrado.")
        elif type == "WCA_EVO_TWO":
            # 1. Criar uma cópia para não afetar o DataFrame original
            df_plot = df.copy()

            # 2. Garantir que as colunas de ângulos sejam numéricas
            # Coluna 1: Esq, Coluna 2: Dir
            # 'coerce' transforma valores como "N/A" ou strings em NaN (Not a Number)
            df_plot[1] = pd.to_numeric(df_plot[1], errors='coerce')
            df_plot[2] = pd.to_numeric(df_plot[2], errors='coerce')

            # 3. Agrupar pelo nome do arquivo (coluna 0)
            # Calculamos a média ignorando os valores "N/A" (NaN)
            # Isso consolida medições manuais do lado esquerdo e direito do mesmo arquivo
            df_grouped = df_plot.groupby(0, as_index=False).agg({1: 'mean', 2: 'mean'})

            # 4. Calcular a Média das Médias (Ângulo Médio Final)
            # Calculamos a média entre as colunas 1 (Esq) e 2 (Dir) por linha
            df_grouped[3] = df_grouped[[1, 2]].mean(axis=1)

            # 5. Ordenar o DataFrame pelo valor do Ângulo Médio Final (coluna 3)
            df_grouped = df_grouped.sort_values(by=3, ascending=True)

            # 6. Atribuir os dados processados às variáveis de plotagem
            y = df_grouped[3].values
            x = df_grouped[0].values

            # 7. Plotagem
            plt.plot(x, y, marker='o', linestyle='-', color='b', label='Average Angle')
            
            # Adiciona os valores acima dos pontos
            for i, txt in enumerate(y):
                if not np.isnan(txt):
                    plt.annotate(f"{txt:.1f}", (x[i], y[i]), textcoords="offset points", xytext=(0,10), ha='center')

            plt.xticks(rotation=45)
            plt.ylabel("Contact Angle (°)")
            plt.title("Evolution of the Contact Angle (Grouped by File)")
            plt.grid(True, axis='y', linestyle='--', alpha=0.6)
            plt.tight_layout()
        elif type == "DROP_DIA":
            # DROP: [Tempo, Posição, Diâmetro, Beta]
            t = df[0].astype(float)
            d = df[2].astype(float)
            plt.scatter(t, d, color='red', s=10)
            plt.xlabel("Time (s)")
            plt.ylabel("Diameter (mm)")
            plt.title("Drop Diameter vs Time")
        elif type == "DROP_DIA_SPRAY":
            # Converte com segurança para numérico, transformando '-' ou textos em NaN
            t = pd.to_numeric(df[1], errors='coerce')
            d = pd.to_numeric(df[7], errors='coerce')
            
            # Remove linhas onde t ou d sejam NaN para o gráfico não quebrar
            mask = ~t.isna() & ~d.isna()
            t = t[mask]
            d = d[mask]
            
            if not t.empty:
                plt.scatter(t, d, color='red', s=10)
                plt.xlabel("Time (s)")
                plt.ylabel("Diameter (mm)")
                plt.title("Drop Diameter vs Time")
                plt.grid(True, linestyle='--', alpha=0.5)
            else:
                print("Warning: Nenhum dado numérico válido encontrado para DROP_DIA_SPRAY.")
        
        elif type == "HIS_TIME_CA":

            t = pd.to_numeric(df[1], errors='coerce')
            e = pd.to_numeric(df[6], errors='coerce')
            d = pd.to_numeric(df[7], errors='coerce')

            
            mask = (~t.isna()) & (~d.isna()) & (~e.isna()) & (e <= 170) & (d <= 170)

            t = t[mask]
            e = np.round(e[mask]) # Aplica o tratamento para o ângulo esquerdo
            d = np.round(d[mask]) # Mantém o tratamento do ângulo direito


            # Plota os dois lados de forma independente com cores/legendas diferentes
            plt.scatter(t, e, s=10, label="Left angle (°)", color="blue")
            plt.scatter(t, d, s=10, label="Right angle (°)", color="red")

            plt.xlabel("Time (s)")
            plt.ylabel("Contact Angle (°)")
            plt.title("Contact Angle vs Time")
            
            # Habilita a legenda para identificar o que é o df[6] e o df[7]
            plt.legend()
            

        elif type == "HIS_DIA_CA":
            # 1. Converter colunas para numérico (garante que valores inválidos virem NaN)
            df[2] = pd.to_numeric(df[2], errors='coerce')
            df[6] = pd.to_numeric(df[6], errors='coerce')
            df[7] = pd.to_numeric(df[7], errors='coerce')

            # 2. Filtrar o DataFrame original: Mantém apenas linhas onde ambos os ângulos são <= 180
            # Isso automaticamente remove o diâmetro (coluna 2) daquela linha também
            df_filtered = df[(df[6] <= 170) & (df[7] <= 170)].copy()

            # 3. Verificar se sobraram dados após o filtro
            if not df_filtered.empty:
                t = df_filtered[2]
                ang_esq = df_filtered[6]
                ang_dir = df_filtered[7]
                
                # Cálculo da média
                ang_medio = ((ang_esq + ang_dir) / 2).round().astype(int)
                
                plt.scatter(t, ang_medio, color='red', s=10)
                plt.xlabel("Diameter (mm)")
                plt.ylabel("Contact Angle (°)")
                plt.title("Drop Diameter vs Contact Angle")
            else:
                print("Warning: Todos os dados foram filtrados (ângulos > 180°).")
        
        elif type == "HIS_DIA_CA_FIT":
            # 1. Converter colunas para numérico (garante que valores inválidos virem NaN)
           # df[2] = pd.to_numeric(df[2], errors='coerce')
           # df[3] = pd.to_numeric(df[3], errors='coerce')
           # df[4] = pd.to_numeric(df[4], errors='coerce')
            df[2] = np.round(pd.to_numeric(df[2], errors='coerce'), 0)
            df[3] = np.round(pd.to_numeric(df[6], errors='coerce'), 0)
            df[4] = np.round(pd.to_numeric(df[3], errors='coerce'), 0)

            # 2. Filtrar o DataFrame original: Mantém apenas linhas onde ambos os ângulos são <= 180
            # Adicionado .dropna() para garantir que o fit não receba valores nulos
            df_filtered = df[(df[3] <= 170) & (df[4] <= 170)].dropna().copy()

            # 3. Verificar se sobraram dados após o filtro
            if not df_filtered.empty:
                # Extração dos dados para o ajuste (X = Diâmetro, Y = Ângulo Médio)
                t = df_filtered[2].values
                ang_esq = df_filtered[3]
                ang_dir = df_filtered[4]
                
                # Cálculo da média dos ângulos
                ang_medio = ((ang_esq + ang_dir) / 2).values
                
                # Plot dos pontos reais (Scatter)
                plt.scatter(t, ang_medio, color='red', s=10, label="Dados Experimentais")
                
                # --- APLICAÇÃO DO AJUSTE DE CURVA (FIT) ---
                # Verifica se a quantidade de pontos atende ao seu slider dinâmico
                if len(t) >= self.min_pontos_fit:
                    try:
                        # np.polyfit(x, y, 1) faz uma regressão linear (grau 1)
                        # Retorna os coeficientes [inclinação, intercepto]
                        z = np.polyfit(t, ang_medio, 1)
                        p = np.poly1d(z)
                        
                        # Criar pontos para a linha de tendência (do menor ao maior diâmetro)
                        t_linha = np.linspace(t.min(), t.max(), 100)
                        
                        # Plot da linha de tendência
                        plt.plot(t_linha, p(t_linha), "--", color='blue', linewidth=2, label="Tendência Linear")
                        
                        # Opcional: Imprime no console os parâmetros do ajuste
                        print(f"Fit realizado: y = {z[0]:.4f}x + {z[1]:.4f} (n={len(t)})")
                        
                    except Exception as e:
                        print(f"Error calculating the adjustment: {e}")

                plt.xlabel("Diameter (mm)")
                plt.ylabel("Contact Angle (°)")
                plt.title("Drop Diameter vs Contact Angle")
                plt.legend() # Adiciona a legenda para identificar dados vs fit
            else:
                print("Warning: All data has been filtered. (ângulos > 180°).")
            
        elif type == "HIS_DIA_TIME":
               # No modo HIS: Coluna 0 é Tempo, Coluna 3 é Diâmetro
            tempo = df[1].astype(float)
            diametros = df[2].astype(float)  
            plt.plot(tempo, diametros, marker='o', markersize=3, linestyle='-', color='purple')
            plt.xlabel("Time (s)")
            plt.ylabel("Diameter (px)")
            plt.title("Evolution of Droplet Diameter")
        elif type == "HIS_DIA_BASE_TIME":
               # No modo HIS: Coluna 0 é Tempo, Coluna 3 é Diâmetro
            tempo = df[1].astype(float)
            diametros = df[3].astype(float)  
            plt.plot(tempo, diametros, marker='o', markersize=3, linestyle='-', color='purple')
            plt.xlabel("Time (s)")
            plt.ylabel("Base Diameter (px)")
            plt.title("Evolution of Droplet Diameter")    
        elif type == "HIS_ANG_DIA":
            # No modo HIS configurado anteriormente: 
            # df[0] = Tempo, df[6] = Ang Esq, df[7] = Ang Dir, df[3] = Diâmetro da base

            ang_esq = pd.to_numeric(df[6], errors='coerce')
            ang_dir = pd.to_numeric(df[7], errors='coerce')
            diametro = pd.to_numeric(df[3], errors='coerce')
            
            # --- NOVA CONDIÇÃO DE FILTRAGEM ---
            # Mantém apenas as linhas onde ambos os ângulos são menores ou iguais a 180
            mask = (ang_esq <= 170) & (ang_dir <= 170)
    
            ang_esq = np.round(ang_esq[mask])
            ang_dir = np.round(ang_dir[mask])
            diametro = diametro[mask]
            # ----------------------------------

            fig, ax1 = plt.subplots(figsize=(8, 5))

            # Eixo para os Ângulos
            color_esq, color_dir = 'tab:blue', 'tab:red'
            ax1.set_xlabel('Diameter (px)')
            ax1.set_ylabel('Contact Angle (°)', color='black')
            ax1.scatter(diametro, ang_esq, color=color_esq, label='Left Angle', alpha=0.6)
            ax1.scatter(diametro, ang_dir, color=color_dir, label='Right Angle', alpha=0.6)
            ax1.tick_params(axis='y', labelcolor='black')
            ax1.legend(loc='upper left')

            ax1.set_title("Correlation: Contact Angles vs. Diameter")
            
            """Gera gráficos empilhados compartilhando o eixo do tempo, inspirados em dadosde molhabilidade/histérese de gotas.
            """
            
        elif type == "HIS_MULT":
                
            # 1. Conversão e tratamento dos dados numéricos
            t = pd.to_numeric(df[1], errors="coerce")
            diam_base = pd.to_numeric(df[3], errors="coerce")
            av_esq = pd.to_numeric(df[4], errors="coerce")
            av_dir = pd.to_numeric(df[5], errors="coerce")
            ang_esq = pd.to_numeric(df[6], errors="coerce")
            ang_dir = pd.to_numeric(df[7], errors="coerce")

            # Máscara para garantir que linhas com NaNs em dados essenciais sejam limpas
            mask = (~t.isna()) & (~ang_esq.isna()) & (~ang_dir.isna()) & (ang_esq <= 170) & (ang_dir <= 170)

            t = t[mask]
            diam_base = diam_base[mask]
            av_esq = av_esq[mask]
            av_dir = av_dir[mask]
            ang_esq = np.round(ang_esq[mask])
            ang_dir = np.round(ang_dir[mask])

            # 2. Criar a estrutura de subplots empilhados (3 gráficos verticais)
            # sharex=True garante o alinhamento temporal perfeito entre os painéis
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(8, 10), sharex=True)

            # -------------------------------------------------------------------------
            # PAINÉL (a): Ângulos de Contato (Esquerdo e Direito) vs Tempo
            # -------------------------------------------------------------------------
            ax1.scatter(t, ang_esq, s=12, color="blue", label="Left angle. (°)")
            ax1.scatter(t, ang_dir, s=12, color="red", label="Right angle. (°)")
            ax1.set_ylabel(r"$\theta$ [degree]")
            ax1.set_title("Hysteresis Dynamics vs Time")
            ax1.grid(True, linestyle="--", alpha=0.5)
            ax1.legend(loc="upper right")

            # -------------------------------------------------------------------------
            # PAINÉL (b): Diâmetro da Base vs Tempo
            # -------------------------------------------------------------------------
            ax2.scatter(
                t,
                diam_base,
                s=12,
                color="purple",
                label="Diâm. Base",
                facecolors="none",
                edgecolors="purple",
            )
            ax2.set_ylabel("Base Diameter [px]")
            ax2.grid(True, linestyle="--", alpha=0.5)

            # -------------------------------------------------------------------------
            # PAINÉL (c): Avanço Horizontal (Esquerdo e Direito) vs Tempo
            # -------------------------------------------------------------------------
            ax3.scatter(t, av_esq, s=12, color="teal", label="Left shift (px)")
            ax3.scatter(t, av_dir, s=12, color="darkorange", label="Right shift (px)")
            ax3.set_xlabel("Time [sec]")
            ax3.set_ylabel("Displacement [px]")
            ax3.grid(True, linestyle="--", alpha=0.5)
            ax3.legend(loc="upper right")
        elif type == "HIS_MULT_FIT":
            from scipy.interpolate import UnivariateSpline  # Import necessário para a suavização

            # 1. Conversão e tratamento dos dados numéricos
            t = pd.to_numeric(df[1], errors="coerce")
            diam_base = pd.to_numeric(df[3], errors="coerce")
            av_esq = pd.to_numeric(df[4], errors="coerce")
            av_dir = pd.to_numeric(df[5], errors="coerce")
            ang_esq = pd.to_numeric(df[6], errors="coerce")
            ang_dir = pd.to_numeric(df[7], errors="coerce")

            # Máscara para garantir que linhas com NaNs em dados essenciais sejam limpas
            mask = (~t.isna()) & (~ang_esq.isna()) & (~ang_dir.isna()) & (ang_esq <= 170) & (ang_dir <= 170)

            t = t[mask].to_numpy()
            diam_base = diam_base[mask].to_numpy()
            av_esq = av_esq[mask].to_numpy()
            av_dir = av_dir[mask].to_numpy()
            ang_esq = np.round(ang_esq[mask].to_numpy())
            ang_dir = np.round(ang_dir[mask].to_numpy())

            # Garantir ordenação temporal para que o spline funcione corretamente
            sort_idx = np.argsort(t)
            t, diam_base, av_esq, av_dir, ang_esq, ang_dir = (
                t[sort_idx], diam_base[sort_idx], av_esq[sort_idx], av_dir[sort_idx], ang_esq[sort_idx], ang_dir[sort_idx]
            )

            # Vetor de tempo contínuo e denso para plotar as linhas de tendência suaves
            t_smooth = np.linspace(t.min(), t.max(), 300)

            # 2. Criar a estrutura de subplots empilhados (3 gráficos verticais)
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(8, 10), sharex=True)

            # -------------------------------------------------------------------------
            # PAINÉL (a): Ângulos de Contato (Esquerdo e Direito) vs Tempo
            # -------------------------------------------------------------------------
            ax1.scatter(t, ang_esq, s=12, color="blue", alpha=0.4, label="Left angle (°)")
            ax1.scatter(t, ang_dir, s=12, color="red", alpha=0.4, label="Right angle (°)")
            
            # Ajuste das Splines (Aumente o valor de 's' para curvas mais suaves)
            spl_ang_esq = UnivariateSpline(t, ang_esq, s=len(t) * 2)
            spl_ang_dir = UnivariateSpline(t, ang_dir, s=len(t) * 2)
            
            ax1.plot(t_smooth, spl_ang_esq(t_smooth), color="darkblue", lw=2, label="Trend (Left)")
            ax1.plot(t_smooth, spl_ang_dir(t_smooth), color="darkred", lw=2, label="Trend (Right)")
            
            ax1.set_ylabel(r"$\theta$ [degree]")
            ax1.set_title("Hysteresis Dynamics vs Time")
            ax1.grid(True, linestyle="--", alpha=0.5)
            ax1.legend(loc="upper right")

            # -------------------------------------------------------------------------
            # PAINÉL (b): Diâmetro da Base vs Tempo
            # -------------------------------------------------------------------------
            ax2.scatter(t, diam_base, s=12, color="purple", alpha=0.4, facecolors="none", edgecolors="purple", label="Diâm. Base")
            
            # Ajuste da Spline para o diâmetro da base
            spl_diam = UnivariateSpline(t, diam_base, s=len(t) * 1.5)
            ax2.plot(t_smooth, spl_diam(t_smooth), color="indigo", lw=2, label="Trend (Base)")
            
            ax2.set_ylabel("Base Diameter [px]")
            ax2.grid(True, linestyle="--", alpha=0.5)
            ax2.legend(loc="upper right")

            # -------------------------------------------------------------------------
            # PAINÉL (c): Avanço Horizontal (Esquerdo e Direito) vs Tempo
            # -------------------------------------------------------------------------
            ax3.scatter(t, av_esq, s=12, color="teal", alpha=0.4, label="Left shift (px)")
            ax3.scatter(t, av_dir, s=12, color="darkorange", alpha=0.4, label="Right shift (px)")
            
            # Ajuste das Splines para os deslocamentos horizontais
            spl_av_esq = UnivariateSpline(t, av_esq, s=len(t) * 2)
            spl_av_dir = UnivariateSpline(t, av_dir, s=len(t) * 2)
            
            ax3.plot(t_smooth, spl_av_esq(t_smooth), color="darkslategray", lw=2, label="Trend (Left Shift)")
            ax3.plot(t_smooth, spl_av_dir(t_smooth), color="chocolate", lw=2, label="Trend (Right Shift)")
            
            ax3.set_xlabel("Time [sec]")
            ax3.set_ylabel("Displacement [px]")
            ax3.grid(True, linestyle="--", alpha=0.5)
            ax3.legend(loc="upper right")
        elif type == "HIS_ANG_DIA_FIT_FILTER":

            # df[0] = Frame, df[1] = Tempo (s), df[3] = Diam. (px)
            # df[3] = Ângulo Avançante (°), df[4] = Ângulo Recuante (°)
            frame = pd.to_numeric(df[0], errors='coerce')
            tempo = pd.to_numeric(df[1], errors='coerce')
            diametro_raw = pd.to_numeric(df[3], errors='coerce')
            ang_esq_raw = pd.to_numeric(df[6], errors='coerce')
            ang_dir_raw = pd.to_numeric(df[7], errors='coerce')

            # 1. Remove linhas contendo N/A, NaN ou valores inválidos
            mask_validos = (
                ~diametro_raw.isna() &
                ~ang_esq_raw.isna() &
                ~ang_dir_raw.isna() &
                (ang_esq_raw >= 0) & (ang_esq_raw <= 155) &
                (ang_dir_raw >= 0) & (ang_dir_raw <= 155)
            )

            frame = frame[mask_validos].to_numpy()
            tempo = tempo[mask_validos].to_numpy()
            diametro = diametro_raw[mask_validos].to_numpy()
            ang_esq_parcial = ang_esq_raw[mask_validos].to_numpy()
            ang_dir_parcial = ang_dir_raw[mask_validos].to_numpy()

            # 1.1 Filtro de vizinhança (considerando o ponto anterior, atual e posterior) para os ângulos
            if len(ang_esq_parcial) >= 3:
                ang_esq_suave = savgol_filter(ang_esq_parcial, window_length=3, polyorder=1)
                ang_dir_suave = savgol_filter(ang_dir_parcial, window_length=3, polyorder=1)
                diam_suave_ini = savgol_filter(diametro, window_length=3, polyorder=1)
            else:
                ang_esq_suave = ang_esq_parcial.copy()
                ang_dir_suave = ang_dir_parcial.copy()
                diam_suave_ini = diametro.copy()

            # Aplicação do arredondamento após considerar a vizinhança
            ang_esq = np.round(ang_esq_suave, 0)
            ang_dir = np.round(ang_dir_suave, 0)
            diametro = np.round(diam_suave_ini, 0)

            # 1.2 Exclui os dados iniciais com base no valor do último dado (Eixo X)
            if len(diametro) > 0:
                valor_ultimo = diametro[-1]  # Pega o último valor do diâmetro
                mask_corte = diametro >= valor_ultimo  # Mantém apenas os dados a partir desse patamar ou ajuste conforme desejado
                
                frame = frame[mask_corte]
                tempo = tempo[mask_corte]
                ang_esq = ang_esq[mask_corte]
                ang_dir = ang_dir[mask_corte]
                diametro = diametro[mask_corte]

            if len(diametro) < 5:
                print("Pontos insuficientes para realizar a segmentação e os ajustes.")
                return

            # 2. Suavização do diâmetro para determinar a tendência dinâmica sem ruídos
            window = min(15, len(diametro) if len(diametro) % 2 != 0 else len(diametro) - 1)
            if window > 3:
                diam_suave = savgol_filter(diametro, window_length=window, polyorder=1)
            else:
                diam_suave = diametro.copy()

            # Calcula o gradiente do diâmetro para segmentação das regiões
            derivada_diam = np.gradient(diam_suave)

            # Limiar de tolerância para detecção do regime estático (ajuste se necessário)
            limiar_estatico = 0.10 

            # Função auxiliar de remoção de outliers por IQR local
            def filtrar_outliers_iqr_regime(d_reg, ae_reg, ad_reg):
                if len(d_reg) < 4:
                    return np.ones(len(d_reg), dtype=bool)
                def get_iqr_mask(arr):
                    q1, q3 = np.percentile(arr, 25), np.percentile(arr, 75)
                    iqr = q3 - q1
                    return (arr >= (q1 - 1.5 * iqr)) & (arr <= (q3 + 1.5 * iqr))
                return get_iqr_mask(ae_reg) & get_iqr_mask(ad_reg) & get_iqr_mask(d_reg)

            # 3. Separação dos índices de dados
            idx_cresce = np.where(derivada_diam > limiar_estatico)[0]
            idx_constante = np.where(np.abs(derivada_diam) <= limiar_estatico)[0]
            idx_decresce = np.where(derivada_diam < -limiar_estatico)[0]

            # 4. Configuração da Figura
            fig, ax = plt.subplots(figsize=(9, 6))
            
            # Paleta de cores (Tons de Azul/Ciano para Esquerda, Vermelho/Laranja para Direita)
            cores_esq = {'cresce': '#1f77b4', 'constante': '#17becf', 'decresce': '#aec7e8'}
            cores_dir = {'cresce': '#d62728', 'constante': '#ff7f0e', 'decresce': '#ffbb78'}

            # 5. Ajustes Direcionais Conforme o Regime Dinâmico

            # Definir um intervalo global de diâmetro para que as retas cruzem todo o gráfico
            d_global_min = diametro.min()
            d_global_max = diametro.max()
            d_espaco = np.linspace(d_global_min, d_global_max, 100)

            # Variáveis para armazenar coeficientes para uso nas anotações
            p_esq_adv = p_dir_adv = None
            p_esq_rec = p_dir_rec = None
            p_esq_inv = p_dir_inv = None

            # --- REGIME 1: DIÂMETRO CRESCENTE (Ajuste estendido em X) ---
            if len(idx_cresce) >= 3:
                d_reg = diametro[idx_cresce]
                ae_reg = ang_esq[idx_cresce]
                ad_reg = ang_dir[idx_cresce]
                
                m_iqr = filtrar_outliers_iqr_regime(d_reg, ae_reg, ad_reg)
                d_reg, ae_reg, ad_reg = d_reg[m_iqr], ae_reg[m_iqr], ad_reg[m_iqr]
                
                if len(d_reg) >= 3:
                    ax.scatter(d_reg, ae_reg, color=cores_esq['cresce'], alpha=0.4, edgecolors='none')
                    ax.scatter(d_reg, ad_reg, color=cores_dir['cresce'], alpha=0.4, edgecolors='none')
                    
                    p_esq_adv = np.polyfit(d_reg, ae_reg, 1)
                    p_dir_adv = np.polyfit(d_reg, ad_reg, 1)
                    
                    ax.plot(d_espaco, np.polyval(p_esq_adv, d_espaco), color=cores_esq['cresce'], linestyle='-', linewidth=2, label=r'$\theta_{Left}$ (Adv)')
                    ax.plot(d_espaco, np.polyval(p_dir_adv, d_espaco), color=cores_dir['cresce'], linestyle='--', linewidth=2, label=r'$\theta_{Right}$ (Adv)')

            # --- REGIME 2: DIÂMETRO ESTÁTICO ---
            if len(idx_constante) >= 3:
                d_reg = diametro[idx_constante]
                ae_reg = ang_esq[idx_constante]
                ad_reg = ang_dir[idx_constante]
                
                m_iqr = filtrar_outliers_iqr_regime(d_reg, ae_reg, ad_reg)
                d_reg, ae_reg, ad_reg = d_reg[m_iqr], ae_reg[m_iqr], ad_reg[m_iqr]
                
                if len(d_reg) >= 3:
                    ax.scatter(d_reg, ae_reg, color=cores_esq['constante'], alpha=0.4, edgecolors='none')
                    ax.scatter(d_reg, ad_reg, color=cores_dir['constante'], alpha=0.4, edgecolors='none')
                    
                    # Ajuste Y-fit mantido
                    p_esq_inv = np.polyfit(ae_reg, d_reg, 1)
                    p_dir_inv = np.polyfit(ad_reg, d_reg, 1)
                    
                    min_estatico = min(ae_reg.min(), ad_reg.min()) - 20
                    max_estatico = max(ang_esq.max(), ang_dir.max())
                    ang_espaco_global = np.linspace(min_estatico, max_estatico, 100)
                    
                    diam_fit_esq = np.polyval(p_esq_inv, ang_espaco_global)
                    ax.plot(diam_fit_esq, ang_espaco_global, color=cores_esq['constante'], linestyle='-', linewidth=2,
                            label=r'$\theta_{Left}$ (Static - Y fit)')

                    diam_fit_dir = np.polyval(p_dir_inv, ang_espaco_global)
                    ax.plot(diam_fit_dir, ang_espaco_global, color=cores_dir['constante'], linestyle='--', linewidth=2,
                            label=r'$\theta_{Right}$ (Static - Y fit)')

            # --- REGIME 3: DIÂMETRO DECRESCENTE (Ajuste estendido em X) ---
            if len(idx_decresce) >= 3:
                d_reg = diametro[idx_decresce]
                ae_reg = ang_esq[idx_decresce]
                ad_reg = ang_dir[idx_decresce]
                
                m_iqr = filtrar_outliers_iqr_regime(d_reg, ae_reg, ad_reg)
                d_reg, ae_reg, ad_reg = d_reg[m_iqr], ae_reg[m_iqr], ad_reg[m_iqr]
                
                if len(d_reg) >= 3:
                    ax.scatter(d_reg, ae_reg, color=cores_esq['decresce'], alpha=0.4, edgecolors='none')
                    ax.scatter(d_reg, ad_reg, color=cores_dir['decresce'], alpha=0.4, edgecolors='none')
                    
                    p_esq_rec = np.polyfit(d_reg, ae_reg, 1)
                    p_dir_rec = np.polyfit(d_reg, ad_reg, 1)
                    
                    ax.plot(d_espaco, np.polyval(p_esq_rec, d_espaco), color=cores_esq['decresce'], linestyle='-', linewidth=2,
                            label=r'$\theta_{Left}$ (Receding)')
                    ax.plot(d_espaco, np.polyval(p_dir_rec, d_espaco), color=cores_dir['decresce'], linestyle='--', linewidth=2,
                            label=r'$\theta_{Right}$ (Receding)')

            # --- ANOTAÇÕES DOS CRUZAMENTOS COM AVANÇO ---
            if p_esq_adv is not None and p_esq_inv is not None:
                m_adv, c_adv = p_esq_adv
                m_inv, c_inv = p_esq_inv
                denom = (1 - m_adv * m_inv)
                if abs(denom) > 1e-6:
                    ang_cru_esq = (m_adv * c_inv + c_adv) / denom
                    diam_cru_esq = m_inv * ang_cru_esq + c_inv
                    
                    ax.annotate(r'$\theta_{Adv-Left}=$' f'{int(round(ang_cru_esq))}°', 
                                xy=(diam_cru_esq, ang_cru_esq), 
                                xytext=(diam_cru_esq - 4, ang_cru_esq + 6),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            if p_dir_adv is not None and p_dir_inv is not None:
                m_adv_d, c_adv_d = p_dir_adv
                m_inv_d, c_inv_d = p_dir_inv
                denom_d = (1 - m_adv_d * m_inv_d)
                if abs(denom_d) > 1e-6:
                    ang_cru_dir = (m_adv_d * c_inv_d + c_adv_d) / denom_d
                    diam_cru_dir = m_inv_d * ang_cru_dir + c_inv_d
                    
                    ax.annotate(r'$\theta_{Adv-Right}=$'f'{int(round(ang_cru_dir))}°', 
                                xy=(diam_cru_dir, ang_cru_dir), 
                                xytext=(diam_cru_dir + 2, ang_cru_dir - 8),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            # --- ANOTAÇÕES DOS CRUZAMENTOS COM RECUO ---
            if p_esq_rec is not None and p_esq_inv is not None:
                m_rec, c_rec = p_esq_rec
                m_inv, c_inv = p_esq_inv
                denom_rec = (1 - m_rec * m_inv)
                if abs(denom_rec) > 1e-6:
                    ang_cru_esq_rec = (m_rec * c_inv + c_rec) / denom_rec
                    diam_cru_esq_rec = m_inv * ang_cru_esq_rec + c_inv
                    
                    ax.annotate(r'$\theta_{Rec-Left}=$' f'{int(round(ang_cru_esq_rec))}°', 
                                xy=(diam_cru_esq_rec, ang_cru_esq_rec), 
                                xytext=(diam_cru_esq_rec - 6, ang_cru_esq_rec - 10),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            if p_dir_rec is not None and p_dir_inv is not None:
                m_rec_d, c_rec_d = p_dir_rec
                m_inv_d, c_inv_d = p_dir_inv
                denom_rec_d = (1 - m_rec_d * m_inv_d)
                if abs(denom_rec_d) > 1e-6:
                    ang_cru_dir_rec = (m_rec_d * c_inv_d + c_rec_d) / denom_rec_d
                    diam_cru_dir_rec = m_inv_d * ang_cru_dir_rec + c_inv_d
                    
                    ax.annotate(r'$\theta_{Rec-Right}=$' f'{int(round(ang_cru_dir_rec))}°', 
                                xy=(diam_cru_dir_rec, ang_cru_dir_rec), 
                                xytext=(diam_cru_dir_rec + 2, ang_cru_dir_rec + 6),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            # 6. Estilização Gráfica Padrão Periódico Científico
            ax.set_xlabel('Droplet Base Diameter (px)', fontsize=12, fontweight='bold', labelpad=8)
            ax.set_ylabel('Contact Angle (°)', fontsize=12, fontweight='bold', labelpad=8)
            ax.set_title('WLS Hysteresis Correlation: Contact Angles vs. Base Diameter', fontsize=13, fontweight='bold', pad=12)
            
            ax.grid(True, linestyle=':', alpha=0.6)
            ax.tick_params(axis='both', which='major', labelsize=10)
            ax.legend(loc='best', fontsize=9, frameon=True, facecolor='#ffffff', edgecolor='#d3d3d3')
            
            plt.tight_layout()
            
        elif type == "HIS_ANG_DIA_FIT":

# df[0] = Frame, df[1] = Tempo (s), df[3] = Diam. (px)
            # df[3] = Ângulo Avançante (°), df[4] = Ângulo Recuante (°)
            frame = pd.to_numeric(df[0], errors='coerce')
            tempo = pd.to_numeric(df[1], errors='coerce')
            diametro_raw = pd.to_numeric(df[3], errors='coerce')
            ang_esq_raw = pd.to_numeric(df[6], errors='coerce')
            ang_dir_raw = pd.to_numeric(df[7], errors='coerce')

            # 1. Remove linhas contendo N/A, NaN ou valores inválidos
            mask_validos = (
                ~diametro_raw.isna() &
                ~ang_esq_raw.isna() &
                ~ang_dir_raw.isna() &
                (ang_esq_raw >= 0) & (ang_esq_raw <= 170) &
                (ang_dir_raw >= 0) & (ang_dir_raw <= 170)
            )

            frame = frame[mask_validos].to_numpy()
            tempo = tempo[mask_validos].to_numpy()
            ang_esq = np.round(ang_esq_raw[mask_validos].to_numpy(), 0)
            ang_dir = np.round(ang_dir_raw[mask_validos].to_numpy(), 0)
            diametro = np.round(diametro_raw[mask_validos].to_numpy(), 0)

            if len(diametro) < 5:
                print("Pontos insuficientes para realizar a segmentação e os ajustes.")
                return

            # 2. Suavização do diâmetro para determinar a tendência dinâmica sem ruídos
            window = min(15, len(diametro) if len(diametro) % 2 != 0 else len(diametro) - 1)
            if window > 3:
                diam_suave = savgol_filter(diametro, window_length=window, polyorder=1)
            else:
                diam_suave = diametro.copy()

            # Calcula o gradiente do diâmetro para segmentação das regiões
            derivada_diam = np.gradient(diam_suave)

            # Limiar de tolerância para detecção do regime estático (ajuste se necessário)
            limiar_estatico = 0.10  

            # 3. Separação dos índices de dados
            idx_cresce = np.where(derivada_diam > limiar_estatico)[0]
            idx_constante = np.where(np.abs(derivada_diam) <= limiar_estatico)[0]
            idx_decresce = np.where(derivada_diam < -limiar_estatico)[0]

            # 4. Configuração da Figura
            fig, ax = plt.subplots(figsize=(9, 6))
            
            # Paleta de cores (Tons de Azul/Ciano para Esquerda, Vermelho/Laranja para Direita)
            cores_esq = {'cresce': '#1f77b4', 'constante': '#17becf', 'decresce': '#aec7e8'}
            cores_dir = {'cresce': '#d62728', 'constante': '#ff7f0e', 'decresce': '#ffbb78'}

            # Variáveis para armazenar coeficientes para uso nas anotações
            p_esq_adv = p_dir_adv = None
            p_esq_rec = p_dir_rec = None
            p_esq_inv = p_dir_inv = None

            # 5. Ajustes Direcionais Conforme o Regime Dinâmico

            # --- REGIME 1: DIÂMETRO CRESCENTE (Ajuste padrão em X) ---
            if len(idx_cresce) >= 3:
                d_reg = diametro[idx_cresce]
                ae_reg = ang_esq[idx_cresce]
                ad_reg = ang_dir[idx_cresce]
                ax.scatter(d_reg, ae_reg, color=cores_esq['cresce'], alpha=0.4, edgecolors='none')
                ax.scatter(d_reg, ad_reg, color=cores_dir['cresce'], alpha=0.4, edgecolors='none')
                
                d_espaco = np.linspace(d_reg.min(), d_reg.max(), 100)
                p_esq_adv = np.polyfit(d_reg, ae_reg, 1)
                p_dir_adv = np.polyfit(d_reg, ad_reg, 1)
                ax.plot(d_espaco, np.polyval(p_esq_adv, d_espaco), color=cores_esq['cresce'], linestyle='-', linewidth=2, label=r'$\theta_{Left}$ (Adv)')
                ax.plot(d_espaco, np.polyval(p_dir_adv, d_espaco), color=cores_dir['cresce'], linestyle='--', linewidth=2, label=r'$\theta_{Right}$ (Adv)')

            # --- REGIME 2: DIÂMETRO ESTÁTICO (Ajuste Invertido na Direção Y) ---
            if len(idx_constante) >= 3:
                d_reg = diametro[idx_constante]
                ae_reg = ang_esq[idx_constante]
                ad_reg = ang_dir[idx_constante]
                ax.scatter(d_reg, ae_reg, color=cores_esq['constante'], alpha=0.4, edgecolors='none')
                ax.scatter(d_reg, ad_reg, color=cores_dir['constante'], alpha=0.4, edgecolors='none')
                
                # Ajuste Esquerdo Estático: X = f(Y)
                p_esq_inv = np.polyfit(ae_reg, d_reg, 1)
                ang_espaco_esq = np.linspace(ae_reg.min(), ae_reg.max(), 100)
                diam_fit_esq = np.polyval(p_esq_inv, ang_espaco_esq)
                ax.plot(diam_fit_esq, ang_espaco_esq, color=cores_esq['constante'], linestyle='-', linewidth=2,
                        label=r'$\theta_{Left}$ (Static - Y fit)')

                # Ajuste Direito Estático: X = f(Y)
                p_dir_inv = np.polyfit(ad_reg, d_reg, 1)
                ang_espaco_dir = np.linspace(ad_reg.min(), ad_reg.max(), 100)
                diam_fit_dir = np.polyval(p_dir_inv, ang_espaco_dir)
                ax.plot(diam_fit_dir, ang_espaco_dir, color=cores_dir['constante'], linestyle='--', linewidth=2,
                        label=r'$\theta_{Right}$ (Static - Y fit)')

            # --- REGIME 3: DIÂMETRO DECRESCENTE (Ajuste padrão em X) ---
            if len(idx_decresce) >= 3:
                d_reg = diametro[idx_decresce]
                ae_reg = ang_esq[idx_decresce]
                ad_reg = ang_dir[idx_decresce]
                ax.scatter(d_reg, ae_reg, color=cores_esq['decresce'], alpha=0.4, edgecolors='none')
                ax.scatter(d_reg, ad_reg, color=cores_dir['decresce'], alpha=0.4, edgecolors='none')
                
                d_espaco = np.linspace(d_reg.min(), d_reg.max(), 100)
                p_esq_rec = np.polyfit(d_reg, ae_reg, 1)
                p_dir_rec = np.polyfit(d_reg, ad_reg, 1)
                ax.plot(d_espaco, np.polyval(p_esq_rec, d_espaco), color=cores_esq['decresce'], linestyle='-', linewidth=2,
                        label=r'$\theta_{Left}$ (Receding)')
                ax.plot(d_espaco, np.polyval(p_dir_rec, d_espaco), color=cores_dir['decresce'], linestyle='--', linewidth=2,
                        label=r'$\theta_{Right}$ (Receding)')

            # --- ANOTAÇÕES DOS CRUZAMENTOS COM AVANÇO ---
            if p_esq_adv is not None and p_esq_inv is not None:
                m_adv, c_adv = p_esq_adv
                m_inv, c_inv = p_esq_inv
                denom = (1 - m_adv * m_inv)
                if abs(denom) > 1e-6:
                    ang_cru_esq = (m_adv * c_inv + c_adv) / denom
                    diam_cru_esq = m_inv * ang_cru_esq + c_inv
                    
                    ax.annotate(r'$\theta_{Adv-Left}=$' f'{int(round(ang_cru_esq))}°', 
                                xy=(diam_cru_esq, ang_cru_esq), 
                                xytext=(diam_cru_esq - 4, ang_cru_esq + 6),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            if p_dir_adv is not None and p_dir_inv is not None:
                m_adv_d, c_adv_d = p_dir_adv
                m_inv_d, c_inv_d = p_dir_inv
                denom_d = (1 - m_adv_d * m_inv_d)
                if abs(denom_d) > 1e-6:
                    ang_cru_dir = (m_adv_d * c_inv_d + c_adv_d) / denom_d
                    diam_cru_dir = m_inv_d * ang_cru_dir + c_inv_d
                    
                    ax.annotate(r'$\theta_{Adv-Right}=$'f'{int(round(ang_cru_dir))}°', 
                                xy=(diam_cru_dir, ang_cru_dir), 
                                xytext=(diam_cru_dir + 2, ang_cru_dir - 8),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            # --- ANOTAÇÕES DOS CRUZAMENTOS COM RECUO ---
            if p_esq_rec is not None and p_esq_inv is not None:
                m_rec, c_rec = p_esq_rec
                m_inv, c_inv = p_esq_inv
                denom_rec = (1 - m_rec * m_inv)
                if abs(denom_rec) > 1e-6:
                    ang_cru_esq_rec = (m_rec * c_inv + c_rec) / denom_rec
                    diam_cru_esq_rec = m_inv * ang_cru_esq_rec + c_inv
                    
                    ax.annotate(r'$\theta_{Rec-Left}=$' f'{int(round(ang_cru_esq_rec))}°', 
                                xy=(diam_cru_esq_rec, ang_cru_esq_rec), 
                                xytext=(diam_cru_esq_rec - 6, ang_cru_esq_rec - 10),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            if p_dir_rec is not None and p_dir_inv is not None:
                m_rec_d, c_rec_d = p_dir_rec
                m_inv_d, c_inv_d = p_dir_inv
                denom_rec_d = (1 - m_rec_d * m_inv_d)
                if abs(denom_rec_d) > 1e-6:
                    ang_cru_dir_rec = (m_rec_d * c_inv_d + c_rec_d) / denom_rec_d
                    diam_cru_dir_rec = m_inv_d * ang_cru_dir_rec + c_inv_d
                    
                    ax.annotate(r'$\theta_{Rec-Right}=$' f'{int(round(ang_cru_dir_rec))}°', 
                                xy=(diam_cru_dir_rec, ang_cru_dir_rec), 
                                xytext=(diam_cru_dir_rec + 2, ang_cru_dir_rec + 6),
                                arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                fontsize=9, fontweight='bold', bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

            # 6. Estilização Gráfica Padrão Periódico Científico
            ax.set_xlabel('Droplet Base Diameter (px)', fontsize=12, fontweight='bold', labelpad=8)
            ax.set_ylabel('Contact Angle (°)', fontsize=12, fontweight='bold', labelpad=8)
            ax.set_title('WLS Hysteresis Correlation: Contact Angles vs. Base Diameter', fontsize=13, fontweight='bold', pad=12)
            
            ax.grid(True, linestyle=':', alpha=0.6)
            ax.tick_params(axis='both', which='major', labelsize=10)
            ax.legend(loc='best', fontsize=9, frameon=True, facecolor='#ffffff', edgecolor='#d3d3d3')
            
            plt.tight_layout()    
        elif type == "HIS_ANG_AREA":

            try:
                ang_esq = pd.to_numeric(df[3])
                ang_dir = pd.to_numeric(df[4])
                area    = pd.to_numeric(df[6])
            except Exception as e:
                messagebox.showerror("Erro", "Insufficient data columns for Area.")
                return

            fig, ax = plt.subplots(figsize=(8, 5))
            
            # Média dos ângulos para ver a tendência central
            ang_medio = (ang_esq + ang_dir) / 2
            ax.plot(area, ang_medio, color='black', linestyle='--', label='Média', alpha=0.7)

            ax.set_xlabel("Contact Area (px²)")
            ax.set_ylabel("Contact Angle (°)")
            ax.set_title("Contact Angle vs. Contact Area")
            ax.legend()

        elif type == "DROP_DIA_ALT":
            # 1. Tratamento numérico das colunas
            time = pd.to_numeric(df[0], errors='coerce')
            diameter = pd.to_numeric(df[5], errors='coerce')
            height = pd.to_numeric(df[4], errors='coerce')
            
            # 2. Plotagem das linhas principais
            plt.plot(time, diameter, color='green', label='Diameter')
            plt.plot(time, height, color='blue', label='Height')
            
            # 3. Lógica para detectar os vazios (rebotes) e calcular o intervalo de tempo
            dados_limpos = pd.DataFrame({'time': time, 'diameter': diameter}).dropna()
            
            if not dados_limpos.empty:
                diff_tempo = dados_limpos['time'].diff()
                passo_padrao = diff_tempo.median() # Passo de tempo padrão entre frames
                limite_lacuna = passo_padrao * 5 # Salto considerado como "vazio"
                indices_lacuna = dados_limpos.index[diff_tempo > limite_lacuna]
                
                # Iterando sobre cada lacuna encontrada para calcular o Delta t e anotar
                for i, idx_fim_lacuna in enumerate(indices_lacuna):
                    idx_pos_anterior = dados_limpos.index.get_loc(idx_fim_lacuna) - 1
                    idx_inicio_lacuna = dados_limpos.index[idx_pos_anterior]
                    
                    t_fim_bloco1 = float(df.loc[idx_inicio_lacuna, 0])
                    t_inicio_bloco2 = float(df.loc[idx_fim_lacuna, 0])
                    
                    delta_t = t_inicio_bloco2 - t_fim_bloco1
                    mid_time = (t_fim_bloco1 + t_inicio_bloco2) / 2
                    num_rebote = i + 1
                    
                    # Anotando no gráfico
                    plt.annotate(
                        f'Rebound {num_rebote}\nΔt = {delta_t:.4f} s', 
                        xy=(mid_time, 2.0), 
                        xytext=(mid_time, 2.5 + (i * 0.3)), 
                        ha='center', va='bottom',
                        bbox=dict(boxstyle='round,pad=0.3', fc='yellow', alpha=0.5),
                        arrowprops=dict(facecolor='black', arrowstyle='->', lw=1)
                    )

            # 4. Configurações finais do gráfico
            plt.xlabel("timer (s)")
            plt.ylabel("Diameter/ Height")
            plt.title("Height x diameter x time")
            plt.legend()
            
        
        
        elif type == "DROP_DIA_ALT_SPRAY":
            time = pd.to_numeric(df[1], errors='coerce')
            diameter = pd.to_numeric(df[7], errors='coerce')
            height = pd.to_numeric(df[9], errors='coerce')
            
            # Substitui valores 0 ou menores por NaN para o Matplotlib não plotar
            diameter = diameter.replace(0, np.nan)
            height = height.replace(0, np.nan)
            
            plt.plot(time, diameter, color='green', label='Diameter')
            plt.plot(time, height, color='blue', label='Height')
            
            df_temp = pd.DataFrame({'time': time, 'diam': diameter})
            df_valido = df_temp[(df_temp['diam'].notna()) & (df_temp['diam'] > 0)].copy()
            
            # Reseta o índice para que fiquem sequenciais (0, 1, 2, 3...)
            df_valido = df_valido.reset_index(drop=True)
            
            if not df_valido.empty:
                df_valido['diff_time'] = df_valido['time'].diff()
                passo_padrao = df_valido['diff_time'].median()
                limite_lacuna = passo_padrao * 3  
                
                saltos_idx = df_valido.index[df_valido['diff_time'] > limite_lacuna]
                
                for i, idx in enumerate(saltos_idx):
                    # Agora idx - 1 é garantido de existir e apontar para a linha anterior
                    t_inicio_lacuna = df_valido.loc[idx - 1, 'time']
                    t_fim_lacuna = df_valido.loc[idx, 'time']
                    
                    delta_t = t_fim_lacuna - t_inicio_lacuna
                    mid_time = (t_inicio_lacuna + t_fim_lacuna) / 2
                    num_rebote = i + 1
                    
                    plt.annotate(
                        f'Rebound {num_rebote}\nΔt = {delta_t:.4f} s', 
                        xy=(mid_time, 2.0), 
                        xytext=(mid_time, 2.5 + (i * 0.4)), 
                        ha='center', va='bottom',
                        bbox=dict(boxstyle='round,pad=0.3', fc='yellow', alpha=0.6),
                        arrowprops=dict(facecolor='black', arrowstyle='->', lw=1)
                    )

            plt.xlabel("time (s)")
            plt.ylabel("Diameter/ Height")
            plt.title("Height x Diameter x Time")
            plt.legend()
            plt.grid(True, alpha=0.3)
        elif type == "DROP_BETA":
            t = df[0].astype(float)
            beta = df[3].astype(float)
            plt.plot(t, beta, color='green')
            plt.xlabel("Time (s)")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("spreading factor β vs. Timer")
        elif type == "DROP_BETA_SPRAY":
            t = pd.to_numeric(df[1], errors='coerce')
            beta = pd.to_numeric(df[8], errors='coerce')
            
            mask = ~t.isna() & ~beta.isna()
            t = t[mask]
            beta = beta[mask]
            
            if not t.empty:
                plt.plot(t, beta, color='green', marker='o', markersize=2)
                plt.xlabel("Time (s)")
                plt.ylabel("spreading factor β (D/D0)")
                plt.title("spreading factor β vs. Time")
                plt.grid(True, linestyle='--', alpha=0.5)
            else:
                print("Warning: Nenhum dado válido encontrado para DROP_BETA_SPRAY.")

        elif type == "DROP_BETA_MAX_FIT_SPRAY":
            t = pd.to_numeric(df[1], errors='coerce').values
            beta = pd.to_numeric(df[8], errors='coerce').values

            # Remove NaNs criados por coerção antes de processar os índices
            mask = ~np.isnan(t) & ~np.isnan(beta)
            t = t[mask]
            beta = beta[mask]

            if len(t) >= 2:
                # Encontra o índice do valor máximo para focar na expansão
                idx_max = np.argmax(beta)
                t_exp = t[:idx_max+1]
                beta_exp = beta[:idx_max+1]

                if len(t_exp) >= 2:
                    # --- CÁLCULO DA TENDÊNCIA (Ajuste Polinomial de 2º Grau) ---
                    coeffs = np.polyfit(t_exp, beta_exp, 2)
                    trend_func = np.poly1d(coeffs)
                    beta_trend = trend_func(t_exp)

                    # Plotagem dos dados experimentais (pontos)
                    plt.scatter(t_exp, beta_exp, color='lightgreen', s=10, alpha=0.5, label='Experimental Data')
                    
                    # Plotagem da linha de tendência (Fit)
                    plt.plot(t_exp, beta_trend, color='darkgreen', linewidth=2, label='Trend (2nd Order Fit)')
                    
                    # Destaque do ponto máximo
                    beta_max = beta_exp[-1]
                    t_max = t_exp[-1]
                    plt.scatter(t_max, beta_max, color='red', zorder=5)
                    
                    plt.annotate(f'Max β: {beta_max:.2f}', 
                                 xy=(t_max, beta_max), 
                                 xytext=(t_max, beta_max * 1.05),
                                 horizontalalignment='center')

            plt.xlabel("Time (s)")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("Spreading Factor β: Expansion Trend Analysis")
            plt.legend()
            plt.grid(True, linestyle='--', alpha=0.7)
        elif type == "DROP_BETA_MAX_FIT":
            t = df[0].astype(float).values
            beta = df[3].astype(float).values

            # Encontra o índice do valor máximo para focar na expansão
            idx_max = np.argmax(beta)
            t_exp = t[:idx_max+1]
            beta_exp = beta[:idx_max+1]

            # --- CÁLCULO DA TENDÊNCIA (Ajuste Polinomial de 2º Grau) ---
            # O 2º grau é excelente para captar a desaceleração da expansão
            coeffs = np.polyfit(t_exp, beta_exp, 2)
            trend_func = np.poly1d(coeffs)
            beta_trend = trend_func(t_exp)

            # Plotagem dos dados experimentais (pontos)
            plt.scatter(t_exp, beta_exp, color='lightgreen', s=10, alpha=0.5, label='Experimental Data')
            
            # Plotagem da linha de tendência (Fit)
            plt.plot(t_exp, beta_trend, color='darkgreen', linewidth=2, label='Trend (2nd Order Fit)')
            
            # Destaque do ponto máximo
            beta_max = beta_exp[-1]
            t_max = t_exp[-1]
            plt.scatter(t_max, beta_max, color='red', zorder=5)
            
            plt.annotate(f'Max β: {beta_max:.2f}', 
                         xy=(t_max, beta_max), 
                         xytext=(t_max, beta_max * 1.05),
                         horizontalalignment='center')

            plt.xlabel("Time (s)")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("Spreading Factor β: Expansion Trend Analysis")
            plt.legend()
            plt.grid(True, linestyle='--', alpha=0.7)
        elif type == "DROP_BETA_MAX_FIT_BEFORE_AFTER":
            # t: Tempo, beta: D/D0
            t = df[0].astype(float).values
            beta = df[3].astype(float).values

            # Encontra o índice do máximo absoluto ANTES de zerar o tempo
            idx_max = np.argmax(beta)

            # Se o máximo foi detectado no primeiro ponto, procuramos o pico real 
            # desconsiderando ruídos iniciais ou instabilidades de leitura
            if idx_max == 0 and len(beta) > 1:
                # Procura o máximo a partir do segundo ponto
                idx_max = np.argmax(beta[1:]) + 1

            # SUBTRAÇÃO: Faz o eixo do tempo iniciar em zero
            t = t - t[0]

            # Recalcula as variáveis baseadas no tempo corrigido
            t_max = t[idx_max]
            beta_max = beta[idx_max]
            x_limit_final = t_max * 4

            # 2. Configuração do Gráfico
            plt.xlim(0, x_limit_final)
            t_fim_visual = min(t[-1], x_limit_final)
            posicao_centro_retraçao = (t_max + t_fim_visual) / 2

            # Plotagem dos dados experimentais
            plt.plot(t, beta, color='black', marker='s', markersize=4, 
                     markerfacecolor='black', label='Experimental Data')

            # 3. Linha Vertical Separadora no ponto máximo
            plt.axvline(x=t_max, color='gray', linestyle='-', linewidth=1.5)

            # Ajuste inicial de limites para o cálculo de posicionamento
            plt.ylim(0, max(beta) * 1.2) 
            y_max_plot = plt.ylim()[1]

            # 4. Escritas de Fase (Spreading | Retracting) no topo
            y_text = y_max_plot * 0.9
            
            plt.text(t_max/2, y_text, "Spreading", 
                     horizontalalignment='center', fontweight='bold', fontsize=10)
            
            plt.text(posicao_centro_retraçao, y_text, "Retracting", 
                     horizontalalignment='center', fontweight='bold', fontsize=10)

            # 5. Setas indicativas superiores (Fases)
            plt.annotate('', xy=(0, y_text*1.03), xytext=(t_max, y_text*1.03),
                         arrowprops=dict(arrowstyle='<->', color='black'))
            plt.annotate('', xy=(t_max, y_text*1.03), xytext=(t_fim_visual, y_text*1.03),
                         arrowprops=dict(arrowstyle='<->', color='black'))

            # 6. SETA INFERIOR: Representação da largura da curva até o pico
            y_seta_inferior = y_max_plot * 0.05
            
            plt.annotate('', xy=(0, y_seta_inferior), xytext=(t_max, y_seta_inferior),
                         arrowprops=dict(arrowstyle='<->', color='red', linestyle='--'))
            
            # Texto com o valor correto de t_max centralizado na seta inferior
            plt.text(t_max / 2, y_seta_inferior * 1.3, f"$t_{{max}}$ = {t_max:.4f} s", 
                     horizontalalignment='center', color='red', fontweight='bold', fontsize=9)

            # 7. Formatação de Eixos e Títulos
            plt.xlabel("Time (ms)") 
            plt.ylabel(r"spreading factor $\beta$ ($D/D_0$)")
            plt.title("Droplet Impact Dynamics")
            
            plt.grid(False) 
            plt.legend(loc='upper right')
        elif type == "DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY":
            # t: Tempo, beta: D/D0 (Usa errors='coerce' para converter traços '-' ou vazios em NaN)
            t = pd.to_numeric(df[1], errors='coerce').values
            beta = pd.to_numeric(df[8], errors='coerce').values

            # Remove valores nulos (NaN) gerados por linhas incompletas ou preenchidas com '-'
            mask_validos = ~np.isnan(t) & ~np.isnan(beta)
            t = t[mask_validos]
            beta = beta[mask_validos]

            if len(t) == 0:
                messagebox.showwarning("Aviso", "Não há dados numéricos válidos suficientes para plotar este gráfico.")
                return

            # Encontra o índice do máximo absoluto ANTES de zerar o tempo
            idx_max = np.argmax(beta)

            # Se o máximo foi detectado no primeiro ponto, procuramos o pico real 
            # desconsiderando ruídos iniciais ou instabilidades de leitura
            if idx_max == 0 and len(beta) > 1:
                # Procura o máximo a partir do segundo ponto
                idx_max = np.argmax(beta[1:]) + 1

            # SUBTRAÇÃO: Faz o eixo do tempo iniciar em zero
            t = t - t[0]

            # Recalcula as variáveis baseadas no tempo corrigido
            t_max = t[idx_max]
            beta_max = beta[idx_max]
            x_limit_final = t_max * 4 if t_max > 0 else 1.0

            # 2. Configuração do Gráfico
            plt.figure(figsize=(8, 5))
            plt.xlim(0, x_limit_final)
            t_fim_visual = min(t[-1], x_limit_final)
            posicao_centro_retraçao = (t_max + t_fim_visual) / 2

            # Plotagem dos dados experimentais
            plt.plot(t, beta, color='black', marker='s', markersize=4, 
                     markerfacecolor='black', label='Experimental Data')

            # 3. Linha Vertical Separadora no ponto máximo
            plt.axvline(x=t_max, color='gray', linestyle='-', linewidth=1.5)

            # Ajuste inicial de limites para o cálculo de posicionamento
            plt.ylim(0, max(beta) * 1.2 if len(beta) > 0 else 1.0) 
            y_max_plot = plt.ylim()[1]

            # 4. Escritas de Fase (Spreading | Retracting) no topo
            y_text = y_max_plot * 0.9
            
            plt.text(t_max/2, y_text, "Spreading", 
                     horizontalalignment='center', fontweight='bold', fontsize=10)
            
            plt.text(posicao_centro_retraçao, y_text, "Retracting", 
                     horizontalalignment='center', fontweight='bold', fontsize=10)

            # 5. Setas indicativas superiores (Fases)
            plt.annotate('', xy=(0, y_text*1.03), xytext=(t_max, y_text*1.03),
                         arrowprops=dict(arrowstyle='<->', color='black'))
            plt.annotate('', xy=(t_max, y_text*1.03), xytext=(t_fim_visual, y_text*1.03),
                         arrowprops=dict(arrowstyle='<->', color='black'))

            # 6. SETA INFERIOR: Representação da largura da curva até o pico
            y_seta_inferior = y_max_plot * 0.05
            
            plt.annotate('', xy=(0, y_seta_inferior), xytext=(t_max, y_seta_inferior),
                         arrowprops=dict(arrowstyle='<->', color='red', linestyle='--'))
            
            # Texto com o valor correto de t_max centralizado na seta inferior
            plt.text(t_max / 2, y_seta_inferior * 1.3, f"$t_{{max}}$ = {t_max:.4f} s", 
                     horizontalalignment='center', color='red', fontweight='bold', fontsize=9)

            # 7. Formatação de Eixos e Títulos
            plt.xlabel("Time (s)") 
            plt.ylabel(r"spreading factor $\beta$ ($D/D_0$)")
            plt.title("Droplet Impact Dynamics")
            
            plt.grid(False) 
            plt.legend(loc='upper right') 
        elif type == "DROP_BETA_MAX":
            t = df[0].astype(float)
            beta = df[3].astype(float)

            # Encontra o índice onde ocorre o valor máximo de beta
            idx_max = beta.idxmax()

            # Trunca os dados para exibir apenas do início até o valor máximo
            t_expansao = t.loc[:idx_max]
            beta_expansao = beta.loc[:idx_max]

            # Plotagem da fase de expansão
            plt.plot(t_expansao, beta_expansao, color='green', linewidth=2)
            
            # Destaca o ponto máximo final
            beta_max = beta_expansao.iloc[-1]
            t_max = t_expansao.iloc[-1]
            plt.scatter(t_max, beta_max, color='red', zorder=5)
            
            plt.annotate(f'Max β: {beta_max:.2f}', 
                         xy=(t_max, beta_max), 
                         xytext=(t_max, beta_max * 1.05),
                         horizontalalignment='center')

            plt.xlabel("Time (s)")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("Spreading Factor β vs. Time (Expansion Phase)")
            plt.grid(True, linestyle='--', alpha=0.7)   
        elif type == "DROP_BETA_MAX_SPRAY":
            t = pd.to_numeric(df[1], errors='coerce')
            beta = pd.to_numeric(df[8], errors='coerce')

            # Cria um DataFrame temporário limpo para garantir a indexação correta após remoção de NaNs
            df_temp = pd.DataFrame({'t': t, 'beta': beta}).dropna()

            if not df_temp.empty:
                t_clean = df_temp['t']
                beta_clean = df_temp['beta']

                # Encontra o índice onde ocorre o valor máximo de beta
                idx_max = beta_clean.idxmax()

                # Trunca os dados para exibir apenas do início até o valor máximo
                t_expansao = t_clean.loc[:idx_max]
                beta_expansao = beta_clean.loc[:idx_max]

                # Plotagem da fase de expansão
                plt.plot(t_expansao, beta_expansao, color='green', linewidth=2, marker='o', markersize=2)
                
                # Destaca o ponto máximo final
                beta_max = beta_expansao.iloc[-1]
                t_max = t_expansao.iloc[-1]
                plt.scatter(t_max, beta_max, color='red', zorder=5)
                
                plt.annotate(f'Max β: {beta_max:.2f}', 
                             xy=(t_max, beta_max), 
                             xytext=(t_max, beta_max * 1.05),
                             horizontalalignment='center')

            plt.xlabel("Time (s)")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("Spreading Factor β vs. Time (Expansion Phase)")
            plt.grid(True, linestyle='--', alpha=0.7)
        elif type == "DROP_BETA_DIA":
            t = df[2].astype(float)
            beta = df[3].astype(float)
            plt.plot(t, beta, color='green')
            plt.xlabel("Diameter")
            plt.ylabel("spreading factor β (D/D0)")
            plt.title("spreading factor β vs. Diameter")
        elif type == "DROP_BETA_DIA_SPRAY":
            t = pd.to_numeric(df[7], errors='coerce')
            beta = pd.to_numeric(df[8], errors='coerce')
            
            mask = ~t.isna() & ~beta.isna()
            t = t[mask]
            beta = beta[mask]
            
            if not t.empty:
                plt.plot(t, beta, color='green', marker='o', markersize=2)
                plt.xlabel("Diameter")
                plt.ylabel("spreading factor β (D/D0)")
                plt.title("spreading factor β vs. Diameter")
                plt.grid(True, linestyle='--', alpha=0.5)
            else:
                print("Warning: Nenhum dado válido encontrado para DROP_BETA_DIA_SPRAY.")

        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.show()

    def show_data_table(self):
        self.canvas_view.pack_forget()
        self.slider_pan_lateral.place_forget()
        self.slider_pan_inferior.place_forget()
        self.table_container.pack(fill="both", expand=True)
        
        # Configuração das colunas da Aba Principal
        headers = {
            "WCA": ["Frame", "Left Angle (°)", "Right Angle (°)", "Average (°)"],
            "HIS": ["Frame", "Time (s)", "Diameter (px)", "Base Diam. (px)", "Left Adv. (px)", "Right Adv. (px)", "Left Ang. (°)", "Right Ang. (°)", "Hysteresis (°)", "Base Area (px²)"],
            "DROP": ["Time (s)", "Position (mm)", "Diameter (mm)", "Beta", "Height (mm)", "Hull Diameter (px)", "dD/dt (mm/s)"],
            "DROP_SPRAY": ["Frame", "Time (s)", "Droplet Count", "Mean Diam. (px)", "Cone Angle (°)"],
            "SPRAY_IMPACT": [
                "Frame", "Time (s)", "Drops Before", "Drops After", "Total Drops", 
                "Mean Diam. (px)", "Cone Angle (°)", "Impact Diam. (mm)", "Spreading (β)", 
                "Height (mm)", "Hull Diameter (px)", "Deformation Rate"
            ]
        }
        
        modo_tabela = self.current_mode
        if modo_tabela == "DROP" and getattr(self, "ultimo_metodo_selecionado", None) == "DROP_SPRAY":
            modo_tabela = "DROP_SPRAY"
        
        cols = headers.get(self.current_mode, ["Data"])
        self.tree["columns"] = cols
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=110, anchor="center", stretch=tk.YES)

        # Configuração das colunas da Aba Secundária (Gotas Secundárias)
        cols_sec = ["Frame", "Time (s)", "Droplet ID", "Diameter (px)", "Diameter (mm)", "X (px)", "Y (px)"]
        self.tree_secondary["columns"] = cols_sec
        for col in cols_sec:
            self.tree_secondary.heading(col, text=col)
            self.tree_secondary.column(col, width=110, anchor="center", stretch=tk.YES)
        
        self.lbl_status.configure(text=f"Data Table: Mode {self.current_mode}")

    def create_main_menu(self):
    # --- ADICIONE ESTAS LINHAS AQUI ---
        if hasattr(self, 'ajustes_container') and self.ajustes_container:
            self.ajustes_container.destroy()
            self.ajustes_container = None
    # ----------------------------------
        for child in self.menu_container.winfo_children(): child.destroy()
        btn_static = ctk.CTkButton(self.menu_container, text="Static Angle", command=lambda: self.show_sub_menu("WCA"))
        btn_static.pack(pady=10, fill="x")
        Tooltip(btn_static, "Measure the contact angle of a stationary droplet using different fitting methods.")
        btn_hysteresis = ctk.CTkButton(self.menu_container, text="Hysteresis", command=lambda: self.show_sub_menu("HIS"))
        btn_hysteresis.pack(pady=10, fill="x")
        Tooltip(btn_hysteresis, "Analyze advancing and receding angles to determine surface wettability properties.")
        btn_dropimpact = ctk.CTkButton(self.menu_container, text="Drop Impact", command=lambda: self.show_sub_menu("DROP"))
        btn_dropimpact.pack(pady=10, fill="x")
        Tooltip(btn_dropimpact, "Calculate the velocity and spreading factor of a droplet during impact.")
        btn_info = ctk.CTkButton(
            self.menu_container, 
            text="INFORMATIONS & GUIDELINES", 
            fg_color="#A93226",  # Cor de destaque (avermelhado/alerta)
            hover_color="#7B241C",
            command=self.show_important_info
        )
        btn_info.pack(padx=20, pady=20)
        Tooltip(btn_info, "Important information about analyses and files.")
    def show_sub_menu(self, mode):
        self.current_mode = mode
        for child in self.menu_container.winfo_children(): child.destroy()
        titles = {
            "WCA": ["Tangent method", "Polynomial Fit", "Three points"], 
            "HIS": ["Weighted Least Squares", "WLS (Pre-deposited Drop)"], 
            "DROP": ["Envelope-Diameter Method", "Interfacial Baseline Method", "Spray & Secondary Droplets"]
        }
        
        ctk.CTkButton(self.menu_container, text="← Return", fg_color="#444", command=self.create_main_menu).pack(pady=(0, 10), fill="x")
        
        for method in titles[mode]:
            if method == "Tangent method":
                btn_normal = ctk.CTkButton(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static(), self.run_analise_normal()])
                btn_normal.pack(pady=5, fill="x")
                Tooltip(btn_normal, "To measure the equilibrium contact angle of a stationary droplet on a horizontal surface.")
            elif method == "Polynomial Fit":
                btn_fitting = ctk.CTkButton(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static_pol(), self.run_analise_avancada()])
                btn_fitting.pack(pady=5, fill="x")
                Tooltip(btn_fitting, r"This method uses a second-degree equation to automatically model the droplet's curvature and calculate the tangent at the contact point")            
            elif method == "Three points":
                btn_points = ctk.CTkButton(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static_manual(), self.run_manual_analysis()])
                btn_points.pack(pady=5, fill="x")
                Tooltip(btn_points, r"This manual approach defines the contact angle by connecting three user-selected points to form the base and the slope of the droplet.")
            
            elif method == "Weighted Least Squares":
                btn_run_wls = ctk.CTkButton(
                    self.menu_container, 
                    text=method, 
                    command=lambda: [self.mostrar_ajustes_histerese(), self.run_histerese_wls()]
                )
                btn_run_wls.pack(pady=5, fill="x")
                Tooltip(btn_run_wls, "Calculate the contact angle using polynomials with Weighted Least Squares (WLS).")
            elif method == "WLS (Pre-deposited Drop)":
                btn_run_wls_novo = ctk.CTkButton(
                    self.menu_container, 
                    text=method, 
                    command=lambda: [self.mostrar_ajustes_histerese(mostrar_otsu=True), self.run_histerese_wls_primeiro_frame()]
                )
                btn_run_wls_novo.pack(pady=5, fill="x")
                Tooltip(btn_run_wls_novo, "Calculate the contact angle using Weighted Least Squares (WLS) for droplets already deposited on the surface from the first frame, bypassing background subtraction")
               
            
            
            elif method == "Envelope-Diameter Method":
                btn_Third = ctk.CTkButton(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'DROP'), self.mostrar_ajustes_impact(), self.run_analise_impacto_tres()])
                btn_Third.pack(pady=5, fill="x")
                Tooltip(btn_Third, "This method analyzes droplet impact by tracking the maximum envelope diameter (maximum width) of the droplet during spreading and retraction using image segmentation and contour fitting.")
            elif method == "Interfacial Baseline Method":
                btn_four = ctk.CTkButton(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'DROP'), self.mostrar_ajustes_impact(), self.run_drop_impact_analysis()])
                btn_four.pack(pady=5, fill="x")
                Tooltip(btn_four, "This method analyzes droplet impact by measuring the droplet diameter at the baseline during spreading using image segmentation.")
            elif method == "Spray & Secondary Droplets":
                btn_spray = ctk.CTkButton(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'SPRAY_IMPACT'), self.mostrar_ajustes_impact(), self.run_spray_and_impact_analysis()])
                btn_spray.pack(pady=5, fill="x")
                Tooltip(btn_spray, "Captures spray cone angle, secondary droplet size distribution, and droplet count following high-speed impact using background subtraction.")
            
            else:
                ctk.CTkButton(self.menu_container, text=method, command=self.load_media).pack(pady=5, fill="x")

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
    def robust_segmentation(self, frame_gray, background):
        """Subtração de background e realce da gota em movimento."""
        diff = cv2.absdiff(background, frame_gray)
        blurred = cv2.medianBlur(diff, 5)
        _, mask = cv2.threshold(blurred, 30, 255, cv2.THRESH_BINARY)
        
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        return mask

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
        idx = 0
        
        # --- 1. Navegação de Frames para determinar o Background ---
        win_frame = "Config: Select Background"
        cv2.namedWindow(win_frame, cv2.WINDOW_NORMAL)
        
        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: break
            
            vis = frame_ref.copy()
            cv2.putText(vis, f"Frame: {idx}/{total-1} - A/D navigate, ENTER select.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(win_frame, vis)
            
            k = cv2.waitKey(0) & 0xFF
            if k == ord('d'): idx = min(idx + 1, total - 1)
            elif k == ord('a'): idx = max(idx - 1, 0)
            elif k == 13: # ENTER
                self.background_gray = cv2.cvtColor(frame_ref, cv2.COLOR_BGR2GRAY)
                break
            elif k == 27: # ESC
                cv2.destroyWindow(win_frame)
                cap_config.release()
                return
        
        cv2.destroyWindow(win_frame)

        # --- 2. Seleção da Baseline (Linha do Chão) com Navegação de Frames ---
        self.pts_base = []
        win_baseline = "Config: Define Baseline"
        cv2.namedWindow(win_baseline, cv2.WINDOW_NORMAL)
        
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN:
                if len(self.pts_base) < 2:
                    self.pts_base.append((x, y))

        cv2.setMouseCallback(win_baseline, click_ev)

        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: break
            
            vis_base = frame_ref.copy()
            
            cv2.putText(vis_base, f"Frame: {idx}/{total-1} - A/D navigate. Click 2 points.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
            cv2.putText(vis_base, "ENTER: Confirm Baseline | R: Reset Points | ESC: Exit", 
                        (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            
            for pt in self.pts_base:
                cv2.circle(vis_base, pt, 3, (0, 0, 255), -1)
            
            if len(self.pts_base) == 2:
                cv2.line(vis_base, self.pts_base[0], self.pts_base[1], (0, 255, 255), 2)
                
            cv2.imshow(win_baseline, vis_base)
            
            k = cv2.waitKey(30) & 0xFF
            
            if k == ord('d'): 
                idx = min(idx + 1, total - 1)
            elif k == ord('a'): 
                idx = max(idx - 1, 0)
            elif k == ord('r'): 
                self.pts_base = []
            elif k == 13: # ENTER
                if len(self.pts_base) == 2:
                    break
            elif k == 27: # ESC
                cv2.destroyAllWindows()
                cap_config.release()
                return

        self.limite_y_base = (self.pts_base[0][1] + self.pts_base[1][1]) / 2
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
                            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                                cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                            cv2.imshow(window_name, self.ultimo_bin_img)
                            cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                            cv2.waitKey(1)
                        except cv2.error:
                            pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact")
                except cv2.error:
                    pass
                        
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            self.after(100, self.processar_frame_impacto_tres)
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
        
        if not ret:
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Impact analysis completed!")
            # --- ADICIONE ESTE BLOCO PARA FECHAR A JANELA AO TÉRMINO ---
            try:
                cv2.destroyWindow("Binary Video Impact")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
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
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact"
                try:
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    cv2.imshow(window_name, mask)
                    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                except cv2.error:
                    pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact")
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
                cv2.line(frame, (0, int(self.limite_y_base)), (w_img, int(self.limite_y_base)), (0, 255, 255), thick_base)

                if not self.impacto_detectado:
                    d["areas_queda"].append(area_atual_px)
                    d["tempos"].append(self.frame_id * p["dt"])
                    d["posicoes"].append(yc)
                    
                    if len(c) >= 5:
                        ellipse = cv2.fitEllipse(c)
                        d["diam_pre"] = ((ellipse[1][0] + ellipse[1][1]) / 2) * p["escala"]
                        cv2.ellipse(frame, ellipse, (255, 0, 0), 2)
                    
                    cv2.circle(frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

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

                    cv2.drawContours(frame, [hull], -1, (0, 255, 0), thick_cnt)
                    cv2.line(frame, p_esq, p_dir, (0, 0, 255), thick_base)
                    p1_alt = (p_topo[0], p_topo[1])
                    p2_alt = (p_topo[0], p_base[1]) 
                    cv2.line(frame, p1_alt, p2_alt, (255, 0, 255), thick_hgt)
                    
                    self.tree.insert("", "end", values=(
                        f"{tempo_atual:.5f}", "-", f"{diam_mm:.3f}", 
                        f"{beta:.3f}", f"{altura_mm:.3f}", 
                        f"{area_mm2:.3f}", f"{dd_dt:.3f}"
                    ))

        self.display_frame(frame)
        self.frame_id += 1
        self.after(1, self.processar_frame_impacto_tres)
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
        idx = 0
        
        # --- 1. Navegação de Frames para determinar o Background ---
        win_frame = "Config: Select Background"
        cv2.namedWindow(win_frame, cv2.WINDOW_NORMAL)
        
        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: break
            
            vis = frame_ref.copy()
            cv2.putText(vis, f"Frame: {idx}/{total-1} - Use (<- / ->) to navigate, ENTER select.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(win_frame, vis)
            
            k = cv2.waitKey(0) & 0xFF
            #if k == ord('d'): idx = min(idx + 1, total - 1)
           # elif k == ord('a'): idx = max(idx - 1, 0)
            if k in (2555904, 83, 65363): 
                idx = min(idx + 1, total - 1)
            elif k in (2424832, 81, 65361): 
                idx = max(idx - 1, 0)
            elif k == 13: # ENTER
                self.background_gray = cv2.cvtColor(frame_ref, cv2.COLOR_BGR2GRAY)
                break
            elif k == 27: # ESC
                cv2.destroyWindow(win_frame)
                cap_config.release()
                return
        
        cv2.destroyWindow(win_frame)

        # --- 2. Seleção da Baseline (Linha do Chão) com Navegação de Frames ---
        self.pts_base = []
        win_baseline = "Config: Define Baseline"
        cv2.namedWindow(win_baseline, cv2.WINDOW_NORMAL)
        
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN:
                if len(self.pts_base) < 2:
                    self.pts_base.append((x, y))

        cv2.setMouseCallback(win_baseline, click_ev)

        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: break
            
            vis_base = frame_ref.copy()
            w_img = vis_base.shape[1]
            
            cv2.putText(vis_base, f"Frame: {idx}/{total-1} - Use (<- / ->) to navigate. Click 2 points.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(vis_base, "ENTER: Confirm Baseline | R: Reset Points | ESC: Exit", 
                        (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            for pt in self.pts_base:
                cv2.circle(vis_base, pt, 3, (0, 0, 255), -1)
            
            if len(self.pts_base) == 2:
                # --- CORREÇÃO: Desenha a reta estendida cruzando a tela inteira ---
                x1, y1 = self.pts_base[0]
                x2, y2 = self.pts_base[1]
                if x2 - x1 != 0:
                    m = (y2 - y1) / (x2 - x1)
                    c = y1 - m * x1
                    pt_inicio = (0, int(c))
                    pt_fim = (w_img, int(m * w_img + c))
                else: # Reta vertical (salvaguarda)
                    pt_inicio = (x1, 0)
                    pt_fim = (x1, vis_base.shape[0])
                cv2.line(vis_base, pt_inicio, pt_fim, (0, 255, 255), 2)
                
            cv2.imshow(win_baseline, vis_base)
            
            k = cv2.waitKey(30) & 0xFF
            
          #  if k == ord('d'): 
              #  idx = min(idx + 1, total - 1)
           # elif k == ord('a'): 
            #    idx = max(idx - 1, 0)
            if k in (2555904, 83, 65363): 
                idx = min(idx + 1, total - 1)
            elif k in (2424832, 81, 65361): 
                idx = max(idx - 1, 0)
            elif k == ord('r') or k == ord('R'): 
                self.pts_base = []
            elif k == 13: # ENTER
                if len(self.pts_base) == 2:
                    break
            elif k == 27: # ESC
                cv2.destroyAllWindows()
                cap_config.release()
                return

        # --- CORREÇÃO: Armazena os coeficientes da reta y = mx + c ---
        x1, y1 = self.pts_base[0]
        x2, y2 = self.pts_base[1]
        if x2 - x1 != 0:
            self.m_base = (y2 - y1) / (x2 - x1)
            self.c_base = y1 - self.m_base * x1
        else:
            self.m_base = 0
            self.c_base = y1 # Fallback para horizontal se os pontos forem iguais no X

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
                            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                                cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                            cv2.imshow(window_name, self.ultimo_bin_img)
                            cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                            cv2.waitKey(1)
                        except cv2.error:
                            pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact WLS")
                except cv2.error:
                    pass
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            self.after(100, self.processar_frame_impacto_quatro)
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
                cv2.destroyWindow("Binary Video Impact WLS")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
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
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact WLS"
                try:
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    cv2.imshow(window_name, mask)
                    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                except cv2.error:
                    pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact WLS")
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
        cv2.line(frame, pt_inicio, pt_fim, (0, 255, 255), thick_base)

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
                        cv2.ellipse(frame, ellipse, (255, 0, 0), 2)
                    
                    # Desenha o Centroide na imagem durante a queda livre
                    cv2.circle(frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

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
                        cv2.line(frame, p_esq_hull, p_dir_hull, (255, 0, 0), 2)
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
                        cv2.drawContours(frame, [hull], -1, (0, 255, 0), thick_cnt)
                        cv2.line(frame, p_esq, p_dir, (0, 0, 255), thick_base)  # Linha de contato real (Vermelha)
                        cv2.line(frame, p_topo, (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), thick_hgt) # Altura perpendicular/vertical (Magenta)
                        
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

                        cv2.drawContours(frame, [hull], -1, (0, 0, 255), 1)
                        
                        self.tree.insert("", "end", values=(
                            f"{tempo_atual:.5f}", 
                            "-", 
                            "0.000", 
                            "0.000", 
                            "-", 
                            "-", 
                            "-"
                        ))

        self.display_frame(frame, update_original=True)
        self.frame_id += 1
        self.after(1, self.processar_frame_impacto_quatro)
    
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
        idx = 0
        
        # --- 1. Seleção do Background ---
        win_frame = "Config: Select Background"
        cv2.namedWindow(win_frame, cv2.WINDOW_NORMAL)
        
        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: 
                break
            
            vis = frame_ref.copy()
            cv2.putText(vis, f"Frame: {idx}/{total-1} - Use (<- / ->) to navigate, ENTER select.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(win_frame, vis)
            
            k = cv2.waitKey(0) & 0xFF
            if k in (2555904, 83, 65363): 
                idx = min(idx + 1, total - 1)
            elif k in (2424832, 81, 65361): 
                idx = max(idx - 1, 0)
            elif k == 13: # ENTER
                self.background_gray = cv2.cvtColor(frame_ref, cv2.COLOR_BGR2GRAY)
                break
            elif k == 27: # ESC
                cv2.destroyWindow(win_frame)
                cap_config.release()
                return
        
        cv2.destroyWindow(win_frame)

        # --- 2. Seleção da Baseline ---
        self.pts_base = []
        win_baseline = "Config: Define Baseline"
        cv2.namedWindow(win_baseline, cv2.WINDOW_NORMAL)
        
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN:
                if len(self.pts_base) < 2:
                    self.pts_base.append((x, y))

        cv2.setMouseCallback(win_baseline, click_ev)

        while True:
            cap_config.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame_ref = cap_config.read()
            if not ret: 
                break
            
            vis_base = frame_ref.copy()
            w_img = vis_base.shape[1]
            
            cv2.putText(vis_base, f"Frame: {idx}/{total-1} - Use (<- / ->) to navigate. Click 2 points.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(vis_base, "ENTER: Confirm Baseline | R: Reset Points | ESC: Exit", 
                        (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            for pt in self.pts_base:
                cv2.circle(vis_base, pt, 3, (0, 0, 255), -1)
            
            if len(self.pts_base) == 2:
                x1, y1 = self.pts_base[0]
                x2, y2 = self.pts_base[1]
                if x2 - x1 != 0:
                    m_temp = (y2 - y1) / (x2 - x1)
                    c_temp = y1 - m_temp * x1
                    pt_inicio = (0, int(c_temp))
                    pt_fim = (w_img, int(m_temp * w_img + c_temp))
                else:
                    pt_inicio = (x1, 0)
                    pt_fim = (x1, vis_base.shape[0])
                cv2.line(vis_base, pt_inicio, pt_fim, (0, 255, 255), 2)
                
            cv2.imshow(win_baseline, vis_base)
            
            k = cv2.waitKey(30) & 0xFF
            if k in (2555904, 83, 65363): 
                idx = min(idx + 1, total - 1)
            elif k in (2424832, 81, 65361): 
                idx = max(idx - 1, 0)
            elif k in (ord('r'), ord('R')): 
                self.pts_base = []
            elif k == 13: # ENTER
                if len(self.pts_base) == 2:
                    break
            elif k == 27: # ESC
                cv2.destroyAllWindows()
                cap_config.release()
                return

        x1, y1 = self.pts_base[0]
        x2, y2 = self.pts_base[1]
        if x2 - x1 != 0:
            self.m_base = (y2 - y1) / (x2 - x1)
            self.c_base = y1 - self.m_base * x1
        else:
            self.m_base = 0
            self.c_base = y1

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
                            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                                cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                            cv2.imshow(window_name, self.ultimo_bin_img)
                            cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                            cv2.waitKey(1)
                        except cv2.error:
                            pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact Spray")
                except cv2.error:
                    pass
            
            
            # Continua chamando a si mesmo a cada 100ms em modo de espera (não trava o app)
            self.after(100, self.processar_frame_simultaneo)
            return
        
        
        
        #if not getattr(self, 'analysis_active', False) or not getattr(self, 'vel_active', False) or self.cap_vel is None: 
          #  return

        p, d = self.params, self.data
        ret, frame = self.cap_vel.read()
        
        total_frames = int(self.cap_vel.get(cv2.CAP_PROP_FRAME_COUNT)) if self.cap_vel else 0
        if not ret:
            if hasattr(self, 'progress_bar'):
                self.progress_bar.set(1.0)
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Simultaneous spray and impact analysis completed!")
            # --- ADICIONE ESTE BLOCO PARA FECHAR A JANELA AO TÉRMINO ---
            try:
                cv2.destroyWindow("Binary Video Impact Spray")
            except cv2.error:
                pass
            self.ultimo_bin_img = None
            self.analysis_active = False
            self.vel_active = False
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
        cv2.line(frame, pt_inicio, pt_fim, (0, 255, 255), 2)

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
                    cv2.drawContours(frame, [c], -1, (0, 255, 0), 1)
                else:
                    cv2.drawContours(frame, [c], -1, (0, 0, 255), 1)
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

                cv2.circle(frame, (cx, cy), 1, (255, 0, 0), -1)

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
            cv2.polylines(frame, [hull_spray], isClosed=True, color=(255, 0, 255), thickness=2)
        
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

            cv2.line(frame, (sup_esq_x, sup_esq_y), (sup_dir_x, sup_dir_y), (255, 0, 255), 2)
            cv2.line(frame, (sup_esq_x, sup_esq_y), ponto_inf_esq, (255, 0, 255), 2)
            cv2.line(frame, (sup_dir_x, sup_dir_y), ponto_inf_dir, (255, 0, 255), 2)
            cv2.line(frame, ponto_inf_esq, ponto_inf_dir, (255, 0, 255), 2)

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

            cv2.ellipse(frame, (sup_esq_x, sup_esq_y), (20, 20), 0, 0, int(deg_esq), (0, 255, 255), 2)
            cv2.ellipse(frame, (sup_dir_x, sup_dir_y), (20, 20), 0, int(deg_dir), 180, (0, 255, 255), 2)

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
            cv2.line(frame, (sup_esq_x, sup_esq_y), (sup_dir_x, sup_dir_y), (255, 0, 255), 2)
            cv2.line(frame, (sup_esq_x, sup_esq_y), ponto_inf_esq, (255, 0, 255), 2)
            cv2.line(frame, (sup_dir_x, sup_dir_y), ponto_inf_dir, (255, 0, 255), 2)
            cv2.line(frame, ponto_inf_esq, ponto_inf_dir, (255, 0, 255), 2)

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
            if hasattr(self, 'show_binary_var') and self.show_binary_var.get():
                window_name = "Binary Video Impact Spray"
                try:
                    if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    cv2.imshow(window_name, mask_bin_vis)
                    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
                    cv2.waitKey(1)
                except cv2.error:
                    pass
            else:
                try:
                    cv2.destroyWindow("Binary Video Impact Spray")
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
                        cv2.ellipse(frame, ellipse, (255, 0, 0), 2)
                    
                    cv2.circle(frame, (int(xc), int(yc)), 3, (0, 255, 0), -1)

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
                        cv2.line(frame, p_esq_hull, p_dir_hull, (255, 0, 0), 2)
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

                        cv2.drawContours(frame, [hull], -1, (0, 255, 0), thick_cnt)
                        cv2.line(frame, p_esq, p_dir, (0, 0, 255), thick_base) 
                        cv2.line(frame, p_topo, (p_topo[0], int(y_base_no_x_topo)), (255, 0, 255), thick_hgt) 
                        
                        diam_mm_str = f"{diam_mm:.3f}"
                        beta_str = f"{beta:.3f}"
                        altura_mm_str = f"{altura_mm:.3f}"
                        diam_mm_hull_str = f"{diam_mm_hull:.3f}"
                        dd_dt_str = f"{dd_dt:.3f}"
                    else:
                        d["last_diam_val"] = None
                        cv2.drawContours(frame, [hull], -1, (0, 0, 255), 1)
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

        self.display_frame(frame, update_original=True)
        self.frame_id += 1
        self.after(10, self.processar_frame_simultaneo)
    def configurar_parametros_velocidade(self):
        """
        Opens a window to configure technical parameters before analysis.
        Labels are now in full English.
        """
        # Mapeamento de chaves técnicas para nomes por extenso em inglês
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

        # Valores padrão iniciais
        default_values = {
            "fps_real": 10000.0, "escala": 0.01, "area_min_queda": 20.0,
            "area_min_pos": 50.0, "dt": 1/10000.0, "frames_antes": 3, 
            "tolerancia": 3.0, "gray_thresh": 5.0, "densidade": 1000.0, 
            "viscosidade": 0.001, "tensao": 0.072
        }

        dialog = tk.Toplevel(self)
        dialog.title("Analysis Parameters Configuration")
        dialog.geometry("450x500")
        dialog.grab_set()

        entries = {}
        for i, (key, value) in enumerate(default_values.items()):
            # Usa o nome por extenso do dicionário display_names
            tk.Label(dialog, text=f"{display_names[key]}:").grid(row=i, column=0, padx=20, pady=5, sticky="e")
            entry = tk.Entry(dialog)
            entry.insert(0, str(value))
            entry.grid(row=i, column=1, padx=20, pady=5)
            entries[key] = entry

        params = {}

        def confirmar():
            try:
                for key in default_values:
                    params[key] = float(entries[key].get())
                dialog.destroy()
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numeric values.")

        tk.Button(dialog, text="Confirm and Continue", command=confirmar, height=2, width=20).grid(row=len(default_values), columnspan=2, pady=25)
        
        self.wait_window(dialog)
        
        # Se a janela for fechada sem confirmar, retorna os valores padrão
        return params if params else default_values

    def mostrar_resultados_adimensionais(self, v, d_medio, re, we, oh, area_pre):
        """
        Exibe uma janela com os resultados dos cálculos físicos.
        """
        result_win = tk.Toplevel(self)
        result_win.title("Physical Analysis Results")
        result_win.geometry("350x380")
        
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

        for i, (label, val) in enumerate(results):
            tk.Label(result_win, text=label, font=("Arial", 10, "bold")).grid(row=i, column=0, padx=20, pady=10, sticky="e")
            tk.Label(result_win, text=val, font=("Arial", 10)).grid(row=i, column=1, padx=20, pady=10, sticky="w")

        tk.Button(result_win, text="Close", command=result_win.destroy, width=15).grid(row=6, columnspan=2, pady=15)
    def selecionar_chao_manual(self, path_video):
        """
        Abre uma janela para selecionar o frame (A/D) e definir a linha de base inclinada (2 cliques).
        """
        cap = cv2.VideoCapture(path_video)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_atual_idx = 0
        pontos = [] 
        line_params = {"p1": (0, 300), "p2": (1000, 300)} 
        nome_janela = "A/D: Frame | 2 Clicks: Define Inclined Line | ENTER: Confirm"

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
                cv2.imshow(nome_janela, temp_img)

        cv2.namedWindow(nome_janela)
        cv2.setMouseCallback(nome_janela, click_event)
        
        while True:
            display_img = temp_img.copy()
            cv2.putText(display_img, f"Frame: {frame_atual_idx}/{total_frames-1}", (10, 30), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.imshow(nome_janela, display_img)
            key = cv2.waitKey(0) & 0xFF
            if key in [ord('d'), ord('D'), ord('a'), ord('A')]:
                if key in [ord('d'), ord('D')] and frame_atual_idx < total_frames - 1:
                    frame_atual_idx += 1
                elif key in [ord('a'), ord('A')] and frame_atual_idx > 0:
                    frame_atual_idx -= 1
                frame_exemplo = get_frame(frame_atual_idx)
                temp_img = frame_exemplo.copy()
                cv2.line(temp_img, line_params["p1"], line_params["p2"], (0, 0, 255), 2)
            elif key == 13 or key == 27 or cv2.getWindowProperty(nome_janela, cv2.WND_PROP_VISIBLE) < 1:
                break
        
        cap.release()
        cv2.destroyWindow(nome_janela)
        return line_params

    
    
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
        cv2.namedWindow("Config WLS: Frame")
        while True:
            if cv2.getWindowProperty("Config WLS: Frame", cv2.WND_PROP_VISIBLE) < 1:
                cv2.destroyAllWindows()
                if self.cap_histerese:
                    self.cap_histerese.release()
                return

            self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = self.cap_histerese.read()
            if not ret: 
                break
            vis = frame.copy()
            cv2.putText(vis, f"WLS Frame: {idx}/{total-1} - A/D to navigate, ENTER to select.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow("Config WLS: Frame", vis)
            k = cv2.waitKey(0) & 0xFF
            if k == ord('d'): 
                idx = min(idx+1, total-1)
            elif k == ord('a'): 
                idx = max(idx-1, 0)
            elif k == 13: 
                self.histerese_frame_base = frame.copy()
                break
            elif k == 27:
                cv2.destroyAllWindows()
                if self.cap_histerese:
                    self.cap_histerese.release()
                return
                
        cv2.destroyWindow("Config WLS: Frame")
        
        if self.histerese_frame_base is None:
            if self.cap_histerese:
                self.cap_histerese.release()
            return

        # 4. Callback para capturar os cliques do mouse na base
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN:
                self.histerese_pts_base.append((x,y))
                cv2.circle(self.histerese_frame_base, (x,y), 1, (0,0,255), -1)
                cv2.imshow("Config WLS: Base", self.histerese_frame_base)
               
        cv2.namedWindow("Config WLS: Base")
        cv2.setMouseCallback("Config WLS: Base", click_ev)
        cv2.imshow("Config WLS: Base", self.histerese_frame_base)
        
        while len(self.histerese_pts_base) < 2:
            if cv2.getWindowProperty("Config WLS: Base", cv2.WND_PROP_VISIBLE) < 1:
                cv2.destroyAllWindows()
                if self.cap_histerese:
                    self.cap_histerese.release()
                return

            if cv2.waitKey(1) == 27: 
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
            self.lbl_status.configure(text="Iniciando análise de histérese...")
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
            self.lbl_status.configure(text="Análise WLS em execução...")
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
                
                cv2.imshow(window_name, self.ultimo_bin_img)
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
                
                cv2.imshow(window_name, bin_img)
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
                        self.tree.heading("tempo", text="Tempo (s)")
                        self.tree.heading("diametro", text="Diâmetro (px)")
                        self.tree.heading("diametro_base", text="Diâm. Base (px)")
                        self.tree.heading("avanço_esq", text="Avanc. Esq (px)")
                        self.tree.heading("avanço_dir", text="Avanc. Dir (px)")
                        self.tree.heading("esq", text="Âng. Esq (°)")
                        self.tree.heading("dir", text="Âng. Dir (°)")
                        self.tree.heading("histerese", text="Histérese (°)")
                        self.tree.heading("area", text="Área Base (px²)")
                        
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
        cv2.namedWindow("Config WLS: Frame", cv2.WINDOW_NORMAL)
        while True:
            self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = self.cap_histerese.read()
            if not ret: 
                break
            vis = frame.copy()
            cv2.putText(vis, f"WLS Frame: {idx}/{total-1} - A/D to navigate, ENTER to select.", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow("Config WLS: Frame", vis)
            k = cv2.waitKey(0) & 0xFF
            if k == ord('d'): 
                idx = min(idx+1, total-1)
            elif k == ord('a'): 
                idx = max(idx-1, 0)
            elif k == 13: 
                self.histerese_frame_base = frame.copy()
                break
                
        cv2.destroyWindow("Config WLS: Frame")
        
        if self.histerese_frame_base is None:
            return
        
        # 4. Callback para capturar os cliques do mouse na base
        def click_ev(ev, x, y, flags, param):
            if ev == cv2.EVENT_LBUTTONDOWN:
                self.histerese_pts_base.append((x,y))
                cv2.circle(self.histerese_frame_base, (x,y), 2, (0,0,255), -1)
                cv2.imshow("Config WLS: Base", self.histerese_frame_base)
               
        cv2.namedWindow("Config WLS: Base", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("Config WLS: Base", click_ev)
        cv2.imshow("Config WLS: Base", self.histerese_frame_base)
        
        while len(self.histerese_pts_base) < 2:
            if cv2.waitKey(1) == 27: 
                cv2.destroyAllWindows()
                return 
                
        cv2.destroyAllWindows()
        
        # Define a coordenada Y estável da base
        self.histerese_y_base = max(self.histerese_pts_base[0][1], self.histerese_pts_base[1][1])
        cv2.namedWindow("Select the Region of Interest (ROI)", cv2.WINDOW_NORMAL)

        # 5. Seleção da Região de Interesse (ROI) pelo usuário
        roi_box = cv2.selectROI("Select the Region of Interest (ROI)", self.histerese_frame_base, showCrosshair=True, fromCenter=False)
        cv2.destroyWindow("Select the Region of Interest (ROI)")
        
        # Salva as coordenadas da ROI (x, y, w, h)
        self.histerese_roi = roi_box if roi_box != (0, 0, 0, 0) else None

        self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, 0)
        # --- ADICIONAR ESTE BLOCO (Inicialização da Barra de Progresso) ---
        if hasattr(self, 'lbl_status'):
            self.lbl_status.configure(text="Iniciando análise de histérese...")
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
                    cv2.imshow(window_name, self.ultimo_bin_img)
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
                    cv2.imshow(window_name, bin_img)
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
            print(f"Erro no cálculo: {e}")
            return 0.0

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

    def start_analysis(self):
        """Retoma ou inicia a análise após verificar se há mídia carregada 
        e se um método de análise foi selecionado no menu esquerdo."""
        
        # --- 1. VERIFICAÇÃO DE MÍDIA ---
        tem_midia = (
            getattr(self, 'img_result_original', None) is not None or 
            getattr(self, 'cap', None) is not None or 
            hasattr(self, 'video_path')
        )
        
        if not tem_midia:
            messagebox.showwarning(
                "Warning", 
                "No media has been loaded! Please import an image/video and select an analysis method from the left menu first."
            )
            return

        # --- 2. VERIFICAÇÃO DE MÉTODO SELECIONADO ---
        tem_metodo = (
            hasattr(self, "current_mode") and 
            self.current_mode and 
            getattr(self, "ultimo_metodo_selecionado", None)
        )
        
        if not tem_metodo:
            messagebox.showwarning(
                "Warning", 
                "No analysis method selected! Please choose one of the methods from the left sidebar menu before starting."
            )
            return

        
        
        # --- 3. RETOMADA / EXECUÇÃO DA ANÁLISE ---
        if not getattr(self, "analysis_active", False):
            self.analysis_active = True
            self.vel_active = True
            self.lbl_status.configure(text="Analysis resumed...")
            
            mode = getattr(self, "current_mode", "")
            metodo = getattr(self, "ultimo_metodo_selecionado", "")
            
            if mode == "HIS":
                if metodo == "WCA_WLS_DINAMICO":
                    self.processar_proximo_frame_wls()
                elif metodo == "WCA_WLS_PRIMEIRO_FRAME":
                    self.processar_proximo_frame_wls_novo()
                elif metodo == "HIS_POLINOMIAL":
                    self.processar_frame_histerese_polinomial()
                else:
                    self.processar_proximo_frame_histerese()
            elif mode in ["DROP", "SPRAY_IMPACT"]:
                if metodo == "DROP_QUARTO":
                    self.processar_frame_impacto_quatro()
                elif metodo == "DROP_TERCEIRO":
                    self.processar_frame_impacto_tres()
                elif metodo == "SPRAY_E_IMPACTO" or metodo == "SPRAY_IMPACT":
                    self.processar_frame_simultaneo()
                else:
                    if hasattr(self, "processar_proximo_frame_drop"):
                        self.processar_proximo_frame_drop()
            elif mode == "WCA":
                if metodo == "WCA_NORMAL":
                    self.run_analise_normal()
                elif metodo == "WCA_AVANCADO":
                    self.run_analise_avancada()
                elif metodo == "WCA_TRES_PONTOS":
                    self.run_manual_analysis()
                    
    def pause_analysis(self):
        """Pause any running analysis by clearing the flags."""
        self.analysis_active = False
        self.vel_active = False
        self.lbl_status.configure(text="Analysis PAUSED.")
    def reset_all(self):
        """Completely reset the program's state and clear the collected data."""
        # 1. Para qualquer execução ou loop de vídeo ativo
        self.video_playing = False
        self.analysis_active = False
        self.vel_active = False
        if self.after_id:
            self.after_cancel(self.after_id)
            self.after_id = None

        
        # 2. Libera e limpa todas as referências de mídia e caminhos
        if self.cap:
            self.cap.release()
            self.cap = None
        if hasattr(self, 'cap_vel') and self.cap_vel:
            self.cap_vel.release()
            self.cap_vel = None
        if hasattr(self, 'cap_histerese') and self.cap_histerese:
            self.cap_histerese.release()
            self.cap_histerese = None
            
        self.video_path = None

        # 3. Limpa a tabela de dados (Treeview)
        for item in self.tree.get_children():
            self.tree.delete(item)

        # --- ADICIONE ESTA LINHA PARA LIMPAR A TABELA SECUNDÁRIA ---
        if hasattr(self, 'tree_secondary'):
            for item in self.tree_secondary.get_children():
                self.tree_secondary.delete(item)
        # -----------------------------------------------------------
        # 4. Reseta as variáveis de controle e armazenamento de dados
        self.current_frame_idx = 0
        self.total_frames = 0
        self.vel_data = {"tempos": [], "posicoes": [], "diametros": [], "pre_impacto": []}
        self.vel_state = {"frame_id": 0, "impacto": False, "background": None, "diametro_pre": 1.0}
        
        # 5. Limpar a Visualização (Imagem/Canvas)
        # Removemos a referência da imagem original e limpamos o widget
        self.img_result_original = None 
        
        # Se for um Label:
        self.canvas_view.configure(image='', text="Awaiting media...")
        self.canvas_view.image = None # Importante para evitar que o Garbage Collector falhe
        
        # Se você usa um Canvas do Tkinter em vez de Label, use:
        # self.canvas_view.delete("all")
        # --- ADIÇÃO: Zera o contador de frames visualmente ---
        if hasattr(self, 'lbl_frame_counter'):
            self.lbl_frame_counter.configure(text="Frame: 0 / 0")
        if hasattr(self, 'video_slider_var'):
            self.video_slider_var.set(0)
        # ---------------------------------------------------

        # 6. Atualizar Status e Feedback
        self.lbl_status.configure(text="System reset. Ready for new measurements.")
        messagebox.showinfo("Reset", "All data and images were successfully cleaned.")
        # 5. Reseta elementos da interface (Labels e Canvas)
        #self.lbl_status.configure(text="System Reset. Please import a new file.")
        # Limpa o canvas de vídeo (opcional, dependendo de como você implementou display_frame)
        # self.canvas.delete("all") 
        
        print("All data and video handles have been reset.")
    def restart_video(self):
        """
        Reinicia o vídeo para o primeiro frame e reseta o fluxo da análise ativa 
        (incluindo Spray e Impacto), limpando dados e reiniciando a execução automaticamente.
        """
        modo_atual = getattr(self, "current_mode", None)
        metodo_atual = getattr(self, "ultimo_metodo_selecionado", None)

        tem_dados = len(self.tree.get_children()) > 0
        modo_valido = modo_atual in ["HIS", "DROP", "SPRAY_IMPACT"]

        path_video = getattr(self, "video_path", None)

        if tem_dados or modo_valido:
            self.analysis_active = True
            self.vel_active = True
            self.video_playing = False

            for item in self.tree.get_children():
                self.tree.delete(item)
            # --- ADICIONE ESTA LINHA AQUI TAMBÉM ---
            if hasattr(self, 'tree_secondary'):
                for item in self.tree_secondary.get_children():
                    self.tree_secondary.delete(item)
            # --------------------------------------
            if hasattr(self, 'data') and isinstance(self.data, dict):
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
            
            self.p_esq_inicial = None
            self.p_dir_inicial = None
            self.frame_id = 0
            self.impacto_detectado = False
            self.active_droplets = {}
            self.counted_droplet_ids = set()

            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Analysis automatically restarted from the beginning...")
        else:
            self.video_playing = False
            self.analysis_active = False
            self.vel_active = False
            if hasattr(self, 'lbl_status'):
                self.lbl_status.configure(text="Video restarted from the beginning.")
            if hasattr(self, 'btn_play'):
                self.btn_play.configure(text="START")

        self.current_frame_idx = 0
        if hasattr(self, 'video_slider_var'):
            self.video_slider_var.set(0)

        if self.cap:
            if not self.cap.isOpened() and path_video:
                self.cap = cv2.VideoCapture(path_video)
            else:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            
        if hasattr(self, 'cap_vel'):
            if (self.cap_vel is None or not self.cap_vel.isOpened()) and path_video:
                self.cap_vel = cv2.VideoCapture(path_video)
            elif self.cap_vel is not None:
                self.cap_vel.set(cv2.CAP_PROP_POS_FRAMES, 0)
            
        if hasattr(self, 'cap_histerese'):
            if (self.cap_histerese is None or not self.cap_histerese.isOpened()) and path_video:
                self.cap_histerese = cv2.VideoCapture(path_video)
            elif self.cap_histerese is not None:
                self.cap_histerese.set(cv2.CAP_PROP_POS_FRAMES, 0)

        if tem_dados or modo_valido:
            if modo_atual == "HIS":
                if metodo_atual == "WCA_WLS_DINAMICO":
                    self.processar_proximo_frame_wls()
                elif metodo_atual == "WCA_WLS_PRIMEIRO_FRAME":
                    self.processar_proximo_frame_wls_novo()
                elif metodo_atual == "HIS_POLINOMIAL":
                    if self.cap and not self.cap.isOpened() and path_video:
                        self.cap = cv2.VideoCapture(path_video)
                    self.processar_frame_histerese_polinomial()
                else:
                    self.processar_proximo_frame_histerese()
            elif modo_atual in ["DROP", "SPRAY_IMPACT"]:
                if metodo_atual == "DROP_QUARTO":
                    self.processar_frame_impacto_quatro()
                elif metodo_atual == "DROP_TERCEIRO":
                    self.processar_frame_impacto_tres()
                elif metodo_atual in ["SPRAY_E_IMPACTO", "SPRAY_IMPACT"]:
                    self.processar_frame_simultaneo()
                else:
                    if hasattr(self, "processar_proximo_frame_drop"):
                        self.processar_proximo_frame_drop()
        else:
            self.show_frame()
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
    def save_data_table(self):
        # 1. Verificar se há dados em alguma das tabelas
        items = self.tree.get_children()
        sec_items = self.tree_secondary.get_children() if hasattr(self, 'tree_secondary') else []
        
        if not items and not sec_items:
            messagebox.showwarning("Warning", "The tables are empty. There is no data to save.")
            return

        # 2. Coletar dados da tabela principal
        columns = self.tree["columns"]
        data = [self.tree.item(item)["values"] for item in items]
        df_main = pd.DataFrame(data, columns=columns) if items else pd.DataFrame()

        # 3. Coletar dados da tabela secundária (Gotas Secundárias)
        df_sec = pd.DataFrame()
        if sec_items:
            sec_columns = self.tree_secondary["columns"]
            sec_data = [self.tree_secondary.item(item)["values"] for item in sec_items]
            df_sec = pd.DataFrame(sec_data, columns=sec_columns)

        # 4. Abrir caixa de diálogo para escolher formato e local
        file_path = filedialog.asksaveasfilename(
            filetypes=[
                ("Excel (XLSX)", "*.xlsx"),
                ("CSV (Separado por vírgula)", "*.csv"),
                ("Texto (TAB)", "*.txt"),
                ("Todos os arquivos", "*.*")
            ],
            title="Save Analysis Data"
        )

        if not file_path:
            return

        # 5. Salvar conforme a extensão escolhida
        try:
            path_lower = file_path.lower()
            
            if path_lower.endswith(".xlsx"):
                # Salva ambas as tabelas em abas separadas no Excel
                with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                    if not df_main.empty:
                        df_main.to_excel(writer, sheet_name='Main Data', index=False)
                    if not df_sec.empty:
                        df_sec.to_excel(writer, sheet_name='Secondary Droplets', index=False)
                
                messagebox.showinfo("Success", f"Data successfully saved to Excel:\n{file_path}")
                
            else:
                # Para formatos como CSV ou TXT (que suportam apenas uma tabela por arquivo):
                base_path, ext = os.path.splitext(file_path)
                if not ext:
                    ext = ".csv"
                    file_path += ext
                
                # Salva a tabela principal
                if not df_main.empty:
                    if ext.lower() == '.txt':
                        df_main.to_csv(file_path, index=False, sep='\t', encoding='utf-8')
                    else:
                        df_main.to_csv(file_path, index=False, sep=';', encoding='utf-8-sig')
                
                saved_files_msg = f"- Main Data: {file_path}"
                
                # Se houver dados secundários, salva um arquivo complementar
                if not df_sec.empty:
                    sec_file_path = f"{base_path}_secondary{ext}"
                    if ext.lower() == '.txt':
                        df_sec.to_csv(sec_file_path, index=False, sep='\t', encoding='utf-8')
                    else:
                        df_sec.to_csv(sec_file_path, index=False, sep=';', encoding='utf-8-sig')
                    saved_files_msg += f"\n- Secondary Droplets: {sec_file_path}"

                messagebox.showinfo("Success", f"Data successfully saved:\n{saved_files_msg}")
            
        except Exception as e:
            messagebox.showerror("Error saving", f"The file could not be saved:\n{str(e)}")

if __name__ == "__main__":
    app = Dropen3App()
    app.mainloop()
