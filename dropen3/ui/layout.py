"""Application layout; fixed preview surface and frame navigation."""

from .appearance import font, ui_label, ui_button, ui_entry, ui_checkbox, tk_label, tk_entry, tk_button, value, figure_size
from ..compat import *
from ..science.legacy_methods import *
from .tooltip import Tooltip
from .branding import load_logo, apply_window_icon, configure_child_window, branded_dialog_heading, position_child_window
from .author_contacts import AUTHOR_CONTACTS, open_author_profile
from .view_geometry import ZOOM_STEP


class LayoutMixin:
    def setup_ui(self):
        self._init_media_homes()
        # A criação de self.menu_bar foi completamente eliminada daqui.

        self.main_layout = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.main_layout.pack(fill="both", expand=True)

        self.sidebar = ctk.CTkFrame(self.main_layout, width=220, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        try:
            apply_window_icon(self)
        except Exception as exc:
            print(f"Error loading window icon: {exc}")
        # Display the official transparent logo above the application title.
        try:
            logo, logo_size = load_logo()
            self.logo_image = ctk.CTkImage(light_image=logo, dark_image=logo, size=logo_size)
            self.logo_label = ui_label(self.sidebar, image=self.logo_image, text="")
            self.logo_label.pack(pady=(0, 0))
        except Exception as exc:
            print(f"Error loading logo: {exc}")

        # O label do título já existente (ajustei o pady para ficar logo abaixo da imagem)
        ui_label(self.sidebar, text="Dropen3", font=font('brand', bold=True)).pack(pady=(10, 30))
        #ui_label(self.sidebar, text="TRINITY", font=("Roboto", 24, "bold")).pack(pady=30)
        self.menu_container = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.menu_container.pack(fill="x", padx=10)
        self.create_main_menu()

        self.view_container = ctk.CTkFrame(self.main_layout, corner_radius=15)
        self.view_container.pack(side="right", fill="both", expand=True, padx=20, pady=10)
            
        # --- NOVO MENU SUPERIOR ---
        self.top_toolbar = ctk.CTkFrame(self.view_container, height=40, fg_color="#222", corner_radius=10)
        self.top_toolbar.pack(fill="x", padx=15, pady=(15, 0))
        self.btn_home = ui_button(self.top_toolbar, text="Home", width=70, fg_color="#1f538d", command=self.show_home_view)
        self.btn_home.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_home, "Show the unmodified original media with an independent frame timeline.")
        #ui_button(self.top_toolbar, text="Import", width=80, command=self.load_media).pack(side="left", padx=5, pady=5)
        btn_import = ui_button(self.top_toolbar, text="Import", width=100, command=self.load_media)
        btn_import.pack(side="left", padx=4, pady=5)
        Tooltip(btn_import, "Load image or video files from your computer for analysis.") # Adicione esta linha
        self.btn_edge_detection = ui_button(
            self.top_toolbar,
            text="Edge detection",
            width=105,
            fg_color=value("interface", "edge_detection_off_color"),
            hover_color=value("interface", "edge_detection_off_hover_color"),
            command=self.edge_detection,
        )
        self.btn_edge_detection.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_edge_detection, "Toggle Edge Detection on the original Home video (not on Analysis Home).")
        #btn_fitting = ui_button(self.top_toolbar, text="Fitting", width=100, fg_color="#28a745", command=self.fitting)
       # btn_fitting.pack(side="left", padx=5, pady=5)
        # Separador visual sutil idêntico ao solicitado
    
        separator = ui_label(self.top_toolbar, text=" | ", text_color="#555555")
        separator.pack(side="left", padx=3, pady=5)
        self.btn_analysis_home = ui_button(
            self.top_toolbar, text="Analysis Home", width=110,
            fg_color=value("interface", "media_action_disabled_color"),
            hover_color=value("interface", "media_action_disabled_color"),
            state="disabled", command=self.show_analysis_home_view,
        )
        self.btn_analysis_home.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_analysis_home, "Return to the analyzed video without restarting or losing measurements.")
        #Tooltip(btn_fitting, "Apply a circular regression to calculate the contact angle within a selected area.")
        self.btn_analyze = ui_button(
            self.top_toolbar, text="Analyze", width=85,
            fg_color=value("interface", "media_action_disabled_color"),
            hover_color=value("interface", "media_action_disabled_color"),
            state="disabled", command=self.show_analyze_options,
        )
        self.btn_analyze.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_analyze, "Toggle the analysis charts window.")
        self.btn_data_table = ui_button(
            self.top_toolbar, text="Data Table", width=95,
            fg_color=value("interface", "media_action_disabled_color"),
            hover_color=value("interface", "media_action_disabled_color"),
            state="disabled", command=self.show_data_table,
        )
        self.btn_data_table.pack(side="left", padx=10, pady=5)
        Tooltip(self.btn_data_table, "View and manage the numerical results of your measurements in a spreadsheet format.")
        self.btn_save_data = ui_button(
            self.top_toolbar, text="Save Data", width=90,
            fg_color=value("interface", "media_action_disabled_color"),
            hover_color=value("interface", "media_action_disabled_color"),
            state="disabled", command=self.save_data_table,
        )
        self.btn_save_data.pack(side="left", padx=4, pady=5)
        self.btn_save_image = ui_button(self.top_toolbar, text="Save Image", width=95, command=self.save_current_image)
        self.btn_save_image.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_save_data, "Export the current measurement table to an external file.")
        self.btn_reset_toolbar = ui_button(self.top_toolbar, text="Reset", width=75, fg_color="#6c757d", command=self.reset_analysis)
        self.btn_reset_toolbar.pack(side="left", padx=4, pady=5)
        Tooltip(self.btn_reset_toolbar, "Clear all current progress and return the application to its initial state.")

        # Área Central - Stack de visualização (Canvas e Tabela)
        self.center_stack = ctk.CTkFrame(self.view_container, fg_color="transparent")
        self.center_stack.pack(fill="both", expand=True, padx=15, pady=15)
        self.center_stack.pack_propagate(False)

        self.canvas_view = tk_label(self.center_stack, text="Awaiting media...",
                                    bg="#0a0a0a", fg="white", bd=0, highlightthickness=0,
                                    padx=0, pady=0, anchor="center", takefocus=True)
        self.canvas_view.pack(fill="both", expand=True)

        # Widget de Tabela (Oculto inicialmente) com Suporte a Abas
        self.table_container = ctk.CTkFrame(self.center_stack, fg_color="#1a1a1a")
        
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=font("table"), rowheight=int(value("interface", "table_row_height")), background="#2b2b2b", foreground="white", fieldbackground="#2b2b2b", borderwidth=0)
        style.configure("Treeview.Heading", font=font("table", bold=True))
        style.configure("TNotebook.Tab", font=font("body"))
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
        self.canvas_view.bind("<Configure>", self._on_view_configure)
        self.bind("<KeyPress>", self._on_frame_key, add="+")
        
        self.canvas_view.bind("<Button-1>", self.on_click_press)
        self.canvas_view.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas_view.bind("<Control-c>", self.copy_current_frame)
        self.canvas_view.bind("<ButtonRelease-1>", self.on_click_release)
        # -----------------------------------------------
        
        self.canvas_view.bind("<Motion>", self.on_mouse_move)
        self.canvas_view.bind("<Leave>", self.hide_zoom_window) # Esconde quando o mouse sai
        
        self.controls_panel = ctk.CTkFrame(self.view_container, height=120, fg_color="#1a1a1a", corner_radius=10)
        self.controls_panel.pack(fill="x", side="bottom", padx=15, pady=(0, 15))

        self.btns_wrapper = ctk.CTkFrame(self.controls_panel, fg_color="transparent")
        self.btns_wrapper.pack(expand=True)

        self.btn_prev = ui_button(self.btns_wrapper, text="⏪", width=40, height= 20, command=self.prev_frame)
        self.btn_prev.grid(row=0, column=0, padx=5, pady=10)
        self.btn_play = ui_button(self.btns_wrapper, text="START", width=90, height= 20, command=self.toggle_video)
        self.btn_play.grid(row=0, column=1, padx=5, pady=10)
        self.btn_next = ui_button(self.btns_wrapper, text="⏩", width=40, height= 20, command=self.next_frame)
        self.btn_next.grid(row=0, column=2, padx=5, pady=10)

        ui_label(self.btns_wrapper, text=" | ").grid(row=0, column=3, padx=10)

        self.btn_start_an = ui_button(self.btns_wrapper, text="START ANALYSIS", width=40, height= 20, 
                                         fg_color="#28a745", hover_color="#218838", 
                                         command=self.start_analysis)
        self.btn_start_an.grid(row=0, column=4, padx=5, pady=10)
        
        self.btn_pause_an = ui_button(self.btns_wrapper, text="PAUSE ANALYSIS", width=40, height= 20, 
                                         fg_color="#dc3545", hover_color="#c82333", 
                                         command=self.pause_analysis)
        self.btn_pause_an.grid(row=0, column=5, padx=5, pady=10)
        
        self.btn_reset_an = ui_button(self.btns_wrapper, text="RESET", width=40, height= 20, 
                                         fg_color="#6c757d", hover_color="#5a6268", 
                                         command=self.reset_all)
        self.btn_reset_an.grid(row=0, column=6, padx=5, pady=10)
        
        self.btn_restart_an = ui_button(self.btns_wrapper, text="RESTART", width=40, height= 20, 
                                         fg_color="#6c757d", hover_color="#5a6268", 
                                         command=self.restart_video)
        self.btn_restart_an.grid(row=0, column=7, padx=5, pady=10)
        
        ui_label(self.btns_wrapper, text=" | ").grid(row=0, column=8, padx=10)

        self.btn_zoom_in = ui_button(self.btns_wrapper, text="🔍+", width=40, height= 20, command=lambda: self.apply_zoom(ZOOM_STEP))
        self.btn_zoom_in.grid(row=0, column=9, padx=2)
        self.btn_zoom_out = ui_button(self.btns_wrapper, text="🔍-", width=40, height= 20, command=lambda: self.apply_zoom(1 / ZOOM_STEP))
        self.btn_zoom_out.grid(row=0, column=10, padx=2)
        # --- ADICIONE ESTE BOTÃO DE RESET AQUI ---
        self.btn_zoom_reset = ui_button(self.btns_wrapper, text="Fit", width=60, height=20, fg_color="#555555", command=self.reset_zoom)
        self.btn_zoom_reset.grid(row=0, column=11, padx=2)
        # ----------------------------------------
        # --- ADICIONE ESTAS LINHAS AQUI PARA CRIAR O BOTÃO DE LUPA ---
        self.btn_toggle_zoom = ui_button(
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
        self.lbl_frame_counter = ui_label(self.btns_wrapper, text="Frame: 0 / 0", font=font('small'), text_color="#aaaaaa")
        self.lbl_frame_counter.grid(row=2, column=0, columnspan=13, pady=(2, 2))

        self.lbl_status = ui_label(self.view_container, text="Waiting for file to load...")
        self.lbl_status.pack(side="bottom", before=self.center_stack)
        self.controls_panel.pack_configure(before=self.center_stack)
        self.btn_prev.configure(text="← A")
        self.btn_next.configure(text="D →")
        # The four analysis actions are unavailable until a valid media file is loaded.
        self._sync_media_action_buttons()

    def show_important_info(self):
        """Opens a top-level popup window containing categorized software information and guidelines in tabbed layout."""
        info_win = ctk.CTkToplevel(self)
        configure_child_window(info_win, 580, 440)
        info_win.title("Important Information & Guidelines")
        position_child_window(info_win, self, 750, 700)
        info_win.attributes("-topmost", True)
        
        info_win.update_idletasks()
        info_win.wait_visibility()
        info_win.grab_set()

        ui_label(
            info_win, 
            text="Comprehensive User Guide & Documentation",
            
            font=font('dialog_title', bold=True), 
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
            ui_label(scroll_overview, text=title, font=font('section_title', bold=True), text_color="#28a745").pack(anchor="w", pady=(10, 2))
            ui_label(scroll_overview, text=text, font=font('body'), justify="left", wraplength=650).pack(anchor="w", pady=(0, 5))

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
            ui_label(scroll_methods, text=main_title, font=font('section_title', bold=True), text_color="#1f538d").pack(anchor="w", pady=(10, 2))
            ui_label(scroll_methods, text=main_desc, font=font('body', italic=True), justify="left", wraplength=650).pack(anchor="w", pady=(0, 4))
            for sub_name, sub_desc in sub_methods:
                ui_label(scroll_methods, text=sub_name, font=font('body', bold=True), text_color="#28a745").pack(anchor="w", padx=(15, 0), pady=(2, 1))
                ui_label(scroll_methods, text=sub_desc, font=font('body'), justify="left", wraplength=630).pack(anchor="w", padx=(30, 0), pady=(0, 4))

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
            ui_label(scroll_adjustments, text=menu_title, font=font('section_title', bold=True), text_color="#1f538d").pack(anchor="w", pady=(10, 2))
            ui_label(scroll_adjustments, text=menu_desc, font=font('body', italic=True), justify="left", wraplength=650).pack(anchor="w", pady=(0, 4))
            for ctrl_name, ctrl_desc in controls:
                ui_label(scroll_adjustments, text=ctrl_name, font=font('body', bold=True), text_color="#28a745").pack(anchor="w", padx=(15, 0), pady=(2, 1))
                ui_label(scroll_adjustments, text=ctrl_desc, font=font('body'), justify="left", wraplength=630).pack(anchor="w", padx=(30, 0), pady=(0, 4))

        # Tab 4: Authors & Contact. Academic links open externally and do not
        # require the user to leave this application or disclose personal data.
        tab_authors = tabview.add("Authors & Contact")
        scroll_authors = ctk.CTkScrollableFrame(tab_authors, corner_radius=10)
        scroll_authors.pack(fill="both", expand=True, padx=5, pady=5)
        ui_label(
            scroll_authors,
            text="Software Authors & Academic Profiles",
            font=font('section_title', bold=True),
            text_color="#1f538d",
        ).pack(anchor="w", padx=12, pady=(12, 4))
        ui_label(
            scroll_authors,
            text=("Explore the authors' academic profiles and find publicly available "
                  "research and contact information through Google Scholar."),
            font=font('body'), justify="left", wraplength=610,
        ).pack(anchor="w", padx=12, pady=(0, 12))

        for author in AUTHOR_CONTACTS:
            author_row = ctk.CTkFrame(scroll_authors, corner_radius=8)
            author_row.pack(fill="x", padx=10, pady=5)
            author_info = ctk.CTkFrame(author_row, fg_color="transparent")
            author_info.pack(side="left", fill="both", expand=True, padx=(12, 4), pady=9)
            ui_label(
                author_info, text=author["name"],
                font=font('body', bold=True), anchor="w",
            ).pack(anchor="w")
            ui_label(
                author_info,
                text=f"Google Scholar ID: {author['scholar_id']}",
                font=font('small'), text_color="#9a9a9a", anchor="w",
            ).pack(anchor="w", pady=(2, 0))
            ui_button(
                author_row, text="Open Google Scholar", width=150,
                command=lambda profile_url=author["url"]: open_author_profile(profile_url),
            ).pack(side="right", padx=(4, 12), pady=10)

        # Close Button
        ui_button(
            info_win, 
            text="Close Window", 
            fg_color="#dc3545", 
            hover_color="#c82333", 
            command=info_win.destroy
        ).pack(pady=10)

    def show_home_view(self):
        """Return to the unmodified media, not the latest analyzed pixels."""
        return self.show_source_home_view()

    def _set_analyze_button_state(self, active):
        """Blue when closed, red only while the analysis menu exists."""
        button = self.__dict__.get('btn_analyze')
        if button is None:
            return
        # Closing a popup after media reset must not turn a disabled button blue.
        media_ready = getattr(self, '_has_loaded_media', None)
        if callable(media_ready) and (not media_ready() or not getattr(self, '_analysis_has_started', False)):
            grey = value('interface', 'media_action_disabled_color')
            button.configure(fg_color=grey, hover_color=grey)
            return
        token = 'on' if active else 'off'
        button.configure(
            fg_color=value('interface', f'analyze_{token}_color'),
            hover_color=value('interface', f'analyze_{token}_hover_color'),
        )

    def _on_analyze_options_destroy(self, event):
        """Handle X, Esc, and programmatic closing without stale red buttons."""
        window = self.__dict__.get('option_win')
        if window is not None and event.widget is window:
            self.option_win = None
            self._set_analyze_button_state(False)

    def show_analyze_options(self):
        # Clicking Analyze again closes the same menu instead of stacking windows.
        existing = self.__dict__.get('option_win')
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.destroy()
                    return
            except tk.TclError:
                pass
            self.option_win = None

        self.option_win = ctk.CTkToplevel(self)
        configure_child_window(self.option_win, 300, 320)
        self.option_win.title("Analysis Options")
        position_child_window(self.option_win, self, 320, 600)
        self.option_win.attributes("-topmost", True)
        self.option_win.bind('<Destroy>', self._on_analyze_options_destroy, add='+')
        self.option_win.bind('<Escape>', lambda _event: self.option_win.destroy())
        self._set_analyze_button_state(True)

        branded_dialog_heading(self.option_win, "Select Chart Type", size=25)
        # Scrolling ensures chart options remain visible even on shorter displays.
        chart_menu = ctk.CTkScrollableFrame(self.option_win, corner_radius=5)
        chart_menu.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        if self.current_mode == "WCA":
            ui_button(chart_menu, text="Angles vs sample", command=lambda: self.plot_graph("WCA_EVO")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Distribution (Histogram)", command=lambda: self.plot_graph("WCA_HIST")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Angles vs sample (Tree Points)", command=lambda: self.plot_graph("WCA_EVO_TWO")).pack(pady=5, padx=20, fill="x")
            
        elif self.current_mode == "HIS":
            ui_button(chart_menu, text="Diameter vs. Time", command=lambda: self.plot_graph("HIS_DIA_TIME")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Base Diameter vs. Time", command=lambda: self.plot_graph("HIS_DIA_BASE_TIME")).pack(pady=5, padx=20, fill="x")
         
            ui_button(chart_menu, text="CA vs. Time", command=lambda: self.plot_graph("HIS_TIME_CA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Angles vs. Diameter", command=lambda: self.plot_graph("HIS_ANG_DIA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Average Contact Angle vs Diameter", command=lambda: self.plot_graph("HIS_DIA_CA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Contact Angles vs Diameter (FIT)", command=lambda: self.plot_graph("HIS_ANG_DIA_FIT")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Contact Angles vs Diameter (FIT & FILTER)", command=lambda: self.plot_graph("HIS_ANG_DIA_FIT_FILTER")).pack(pady=5, padx=20, fill="x")
            
            ui_button(chart_menu, text="Multiple plots", command=lambda: self.plot_graph("HIS_MULT")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Multiple plots (FIT)", command=lambda: self.plot_graph("HIS_MULT_FIT")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="WLS Full Diagnostic Panel",
                      command=lambda: self.plot_graph("HIS_WLS_PAINEL_COMPLETO"),
                      fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            
            
        elif self.current_mode == "DROP":
            ui_button(chart_menu, text="Diameter vs. Time", command=lambda: self.plot_graph("DROP_DIA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Diameter", command=lambda: self.plot_graph("DROP_BETA_DIA")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_MAX")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time (FIT)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time (Complete)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_BEFORE_AFTER")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Diameter X Height X Time", command=lambda: self.plot_graph("DROP_DIA_ALT")).pack(pady=5, padx=20, fill="x")
            
            # -------------------------------------------------------------
            # --- INTEGRAÇÃO DO PROGRAMA TEST (Extração de Imagens do Vídeo) ---
            ui_button(chart_menu, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVA INTEGRAÇÃO: EXTRAÇÃO DE IMAGENS COM MÁSCARA ---
            ui_button(chart_menu, text="Generate Masked Frames Panel", command=self.gerar_imagens_do_video_com_mascara, fg_color="#28a745").pack(pady=5, padx=20, fill="x")
            
        elif self.current_mode == "SPRAY_IMPACT":
            ui_button(chart_menu, text="Diameter vs. Time", command=lambda: self.plot_graph("DROP_DIA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Diameter", command=lambda: self.plot_graph("DROP_BETA_DIA_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time", command=lambda: self.plot_graph("DROP_BETA_MAX_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time (FIT)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Beta vs Time (Complete)", command=lambda: self.plot_graph("DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY")).pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Diameter X Height X Time", command=lambda: self.plot_graph("DROP_DIA_ALT_SPRAY")).pack(pady=5, padx=20, fill="x")
            # --- NOVAS OPÇÕES DE ANÁLISE DE SPRAY E GOTAS SECUNDÁRIAS ---
            ui_button(chart_menu, text="Spray Cone Angle vs Time", command=lambda: self.plot_graph("DROP_SPRAY_ANGLE"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Secondary Droplet Size Distribution", command=lambda: self.plot_graph("DROP_DROPLET_DIST"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Secondary Droplet Count", command=lambda: self.plot_graph("DROP_TOTAL_COUNT"), fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVOS BOTÕES PARA PLOTAR OS DADOS DA TABELA SECUNDÁRIA ---
            ui_button(chart_menu, text="Secondary Droplets Diam. vs Time", command=lambda: self.plot_graph("SECONDARY_DIAM_TIME"), fg_color="#d35400").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Secondary Droplets Histogram", command=lambda: self.plot_graph("SECONDARY_HISTOGRAM"), fg_color="#d35400").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Secondary Droplet Trajectories (by ID)", command=lambda: self.plot_graph("SECONDARY_TRACKS"), fg_color="#147d78").pack(pady=5, padx=20, fill="x")
            ui_button(chart_menu, text="Maximum Diameter per Droplet", command=lambda: self.plot_graph("SECONDARY_MAX_DIAMETER"), fg_color="#147d78").pack(pady=5, padx=20, fill="x")
            # -------------------------------------------------------------
            # -------------------------------------------------------------
            # --- INTEGRAÇÃO DO PROGRAMA TEST (Extração de Imagens do Vídeo) ---
            ui_button(chart_menu, text="Generate Frames from Video", command=self.gerar_imagens_do_video_test, fg_color="#1f538d").pack(pady=5, padx=20, fill="x")
            # --- NOVA INTEGRAÇÃO: EXTRAÇÃO DE IMAGENS COM MÁSCARA ---
            ui_button(chart_menu, text="Generate Masked Frames Panel", command=self.gerar_imagens_do_video_com_mascara, fg_color="#28a745").pack(pady=5, padx=20, fill="x")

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
        btn_static = ui_button(self.menu_container, text="Static Angle", command=lambda: self.show_sub_menu("WCA"))
        btn_static.pack(pady=10, fill="x")
        Tooltip(btn_static, "Measure the contact angle of a stationary droplet using different fitting methods.")
        btn_hysteresis = ui_button(self.menu_container, text="Hysteresis", command=lambda: self.show_sub_menu("HIS"))
        btn_hysteresis.pack(pady=10, fill="x")
        Tooltip(btn_hysteresis, "Analyze advancing and receding angles to determine surface wettability properties.")
        btn_dropimpact = ui_button(self.menu_container, text="Drop Impact", command=lambda: self.show_sub_menu("DROP"))
        btn_dropimpact.pack(pady=10, fill="x")
        Tooltip(btn_dropimpact, "Calculate the velocity and spreading factor of a droplet during impact.")
        btn_info = ui_button(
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
        
        ui_button(self.menu_container, text="← Return", fg_color="#444", command=self.create_main_menu).pack(pady=(0, 10), fill="x")
        
        for method in titles[mode]:
            if method == "Tangent method":
                btn_normal = ui_button(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static(), self._run_selected_method(self.run_analise_normal)])
                btn_normal.pack(pady=5, fill="x")
                Tooltip(btn_normal, "To measure the equilibrium contact angle of a stationary droplet on a horizontal surface.")
            elif method == "Polynomial Fit":
                btn_fitting = ui_button(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static_pol(), self._run_selected_method(self.run_analise_avancada)])
                btn_fitting.pack(pady=5, fill="x")
                Tooltip(btn_fitting, r"This method uses a second-degree equation to automatically model the droplet's curvature and calculate the tangent at the contact point")            
            elif method == "Three points":
                btn_points = ui_button(self.menu_container, text=method, command=lambda: [self.mostrar_ajustes_static_manual(), self._run_selected_method(self.run_manual_analysis)])
                btn_points.pack(pady=5, fill="x")
                Tooltip(btn_points, r"This manual approach defines the contact angle by connecting three user-selected points to form the base and the slope of the droplet.")
            
            elif method == "Weighted Least Squares":
                btn_run_wls = ui_button(
                    self.menu_container, 
                    text=method, 
                    command=lambda: [self.mostrar_ajustes_histerese(), self._run_selected_method(self.run_histerese_wls)]
                )
                btn_run_wls.pack(pady=5, fill="x")
                Tooltip(btn_run_wls, "Calculate the contact angle using polynomials with Weighted Least Squares (WLS).")
            elif method == "WLS (Pre-deposited Drop)":
                btn_run_wls_novo = ui_button(
                    self.menu_container, 
                    text=method, 
                    command=lambda: [self.mostrar_ajustes_histerese(mostrar_otsu=True), self._run_selected_method(self.run_histerese_wls_primeiro_frame)]
                )
                btn_run_wls_novo.pack(pady=5, fill="x")
                Tooltip(btn_run_wls_novo, "Calculate the contact angle using Weighted Least Squares (WLS) for droplets already deposited on the surface from the first frame, bypassing background subtraction")
               
            
            
            elif method == "Envelope-Diameter Method":
                btn_Third = ui_button(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'DROP'), self.mostrar_ajustes_impact(), self._run_selected_method(self.run_analise_impacto_tres)])
                btn_Third.pack(pady=5, fill="x")
                Tooltip(btn_Third, "This method analyzes droplet impact by tracking the maximum envelope diameter (maximum width) of the droplet during spreading and retraction using image segmentation and contour fitting.")
            elif method == "Interfacial Baseline Method":
                btn_four = ui_button(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'DROP'), self.mostrar_ajustes_impact(), self._run_selected_method(self.run_drop_impact_analysis)])
                btn_four.pack(pady=5, fill="x")
                Tooltip(btn_four, "This method analyzes droplet impact by measuring the droplet diameter at the baseline during spreading using image segmentation.")
            elif method == "Spray & Secondary Droplets":
                btn_spray = ui_button(self.menu_container, text=method, command=lambda: [setattr(self, 'current_mode', 'SPRAY_IMPACT'), self.mostrar_ajustes_impact(), self._run_selected_method(self.run_spray_and_impact_analysis)])
                btn_spray.pack(pady=5, fill="x")
                Tooltip(btn_spray, "Captures spray cone angle, secondary droplet size distribution, and droplet count following high-speed impact using background subtraction.")
            
            else:
                ui_button(self.menu_container, text=method, command=self.load_media).pack(pady=5, fill="x")
