"""Dropen3 desktop application composition.

Only inheritance/composition changed; original __init__ is kept on this class.
"""

from .compat import *
from .science.legacy_methods import *
from .ui.tooltip import Tooltip
from .ui.layout import LayoutMixin
from .ui.settings import SettingsMixin
from .ui.viewport import ViewportMixin
from .workflows.segmentation import SegmentationMixin
from .workflows.static import StaticMixin
from .workflows.hysteresis import HysteresisMixin
from .workflows.impact import ImpactMixin
from .workflows.media import MediaMixin
from .ui.actions import ActionsMixin


class Dropen3App(LayoutMixin, SettingsMixin, ViewportMixin, SegmentationMixin, StaticMixin, HysteresisMixin, ImpactMixin, MediaMixin, ActionsMixin, ctk.CTk):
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


def main():
    app = Dropen3App()
    app.mainloop()


if __name__ == "__main__":
    main()
