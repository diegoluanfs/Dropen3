"""Original standalone scientific/geometry functions, verbatim.

No formula, branching, defaults, or return values have been intentionally changed.
"""

from ..compat import *

def selecionar_ponto_callback(event, x, y, flags, param):
    pontos, img, nome_janela = param
    if event == cv2.EVENT_LBUTTONDOWN:
        pontos.append((x, y))
        cv2.circle(img, (x, y), 1, (0, 0, 255), -1)
        cv2.imshow(nome_janela, img)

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
