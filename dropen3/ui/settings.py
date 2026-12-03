"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from .appearance import font, ui_label, ui_button, ui_entry, ui_checkbox, ui_segmented, tk_label, tk_entry, tk_button, value, figure_size
from ..compat import *
from ..science.legacy_methods import *
from .tooltip import Tooltip


class SettingsMixin:
    def _on_show_binary_toggle(self):
        """Immediately apply the checkbox state to the live binary preview."""
        from .binary_viewer import on_binary_visibility_changed
        on_binary_visibility_changed(self)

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
        ui_label(parent_frame, text="Morphology (Dilate/Erode)", font=font('body', bold=True), text_color="#1f538d").pack(pady=(15, 5))
        
        # Variáveis de controle se não existirem
        if not hasattr(self, 'morph_op_var'):
            self.morph_op_var = ctk.StringVar(value="None")
        if not hasattr(self, 'morph_kernel_var'):
            self.morph_kernel_var = ctk.IntVar(value=3)
        if not hasattr(self, 'morph_iter_var'):
            self.morph_iter_var = ctk.IntVar(value=1)

        # Seletor de Operação
        self.option_morph = ui_segmented(
            parent_frame,
            values=["None", "Dilate", "Erode"],
            variable=self.morph_op_var
        )
        self.option_morph.pack(fill="x", pady=5)

        # Kernel Size
        ui_label(parent_frame, text="Kernel Size:").pack(anchor="w", pady=(5, 0))
        self.slider_kernel = ctk.CTkSlider(parent_frame, from_=1, to=9, number_of_steps=4, command=lambda v: self.morph_kernel_var.set(int(v)))
        self.slider_kernel.set(self.morph_kernel_var.get())
        self.slider_kernel.pack(fill="x", pady=2)

        # Iterations
        ui_label(parent_frame, text="Iterations:").pack(anchor="w", pady=(5, 0))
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

        ui_label(
            painel,
            text="Parameter adjustment",
            font=font('body', bold=True),
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        # --- ADICIONE ESTE BLOCO PARA O CHECKBOX DO VÍDEO BINÁRIO ---
        if not hasattr(self, 'show_binary_var'):
            self.show_binary_var = ctk.BooleanVar(value=True)  # Começa ligado por padrão

        self.chk_show_binary = ui_checkbox(
            painel, 
            text="Show Binary Video", 
            variable=self.show_binary_var,
            command=self._on_show_binary_toggle
        )
        self.chk_show_binary.pack(anchor="w", pady=(5, 10))
        
        # --- Controle de Threshold ---
        ui_label(
            painel,
            text="Threshold:"
        ).pack(anchor="w")

        self.lbl_thresh_val = ui_label(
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

            self.chk_otsu = ui_checkbox(
                master=painel, 
                text="Enable Automatic Otsu Threshold",
                variable=self.use_otsu_var
            )
            self.chk_otsu.pack(anchor="w", pady=(5, 10))
        # --- Controle de Tangent Points ---
        ui_label(
            painel,
            text="Tangent Points:"
        ).pack(anchor="w", pady=(10, 0))

        self.lbl_tangente_val = ui_label(
            painel,
            text=f"{self.n_pontos_tangente_val}"
        )
        self.lbl_tangente_val.pack(anchor="e")

        self.slider_tangente = ctk.CTkSlider(
            painel,
            from_=5,
            to=100,
            number_of_steps=95,  # Integer count, never a fractional point.
            command=self.update_tangente_value
        )
        self.slider_tangente.set(self.n_pontos_tangente_val)
        self.slider_tangente.pack(fill="x", pady=5)

        # --- Controle de Minimum Fit Points ---
        ui_label(
            painel,
            text="Minimum Fit Points:"
        ).pack(anchor="w", pady=(10, 0))

        self.lbl_min_pontos_val = ui_label(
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
        ui_label(
            painel,
            text="Base Reference Mode:"
        ).pack(anchor="w", pady=(10, 0))

        if not hasattr(self, "base_ref_mode"):
            self.base_ref_mode = "y_base"

        self.option_base_ref = ui_segmented(
            painel,
            values=["y_base", "x_contato"],
            command=self.update_base_ref_mode
        )
        self.option_base_ref.set(self.base_ref_mode)
        self.option_base_ref.pack(fill="x", pady=5)

        # --- Controle de Base Correction Pixels ---
        ui_label(
            painel,
            text="Base Correction Pixels:"
        ).pack(anchor="w", pady=(10, 0))

        if not hasattr(self, "base_pixel_tol"):
            self.base_pixel_tol = 2

        self.lbl_base_tol_val = ui_label(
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
        """Update Minimum Fit Points without dereferencing an obsolete label."""
        self.min_pontos_fit = int(val)
        # The panel creates lbl_min_pontos_val (not lbl_min_pontos).
        # A pending slider callback must also tolerate an already closed panel.
        label = self.__dict__.get('lbl_min_pontos_val')
        if label is None:
            return
        try:
            if label.winfo_exists():
                label.configure(text=f"{self.min_pontos_fit}")
        except tk.TclError:
            pass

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
        ui_label(
            painel, 
            text="Parameter adjustment", 
            font=font('body', bold=True), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))
        
        # --- ADICIONE ESTE BLOCO PARA O CHECKBOX DO VÍDEO BINÁRIO ---
        if not hasattr(self, 'show_binary_var'):
            self.show_binary_var = ctk.BooleanVar(value=True)  # Ligado por padrão

        self.chk_show_binary = ui_checkbox(
            painel, 
            text="Show Binary Video", 
            variable=self.show_binary_var,
            command=self._on_show_binary_toggle
        )
        self.chk_show_binary.pack(anchor="w", pady=(5, 10))
        # -----------------------------------------------------------

        # Threshold
        ui_label(painel, text="Threshold:").pack(anchor="w")
        
        self.lbl_thresh_val = ui_label(painel, text=f"{self.threshold_impact}")
        self.lbl_thresh_val.pack(anchor="e")

        self.slider_thresh = ctk.CTkSlider(
            painel, 
            from_=0, 
            to=255, 
            command=self.update_thresh_value_impact
        )
        self.slider_thresh.set(self.threshold_impact)
        self.slider_thresh.pack(fill="x", pady=5)
        
        if getattr(self, "current_mode", None) == "SPRAY_IMPACT":
            # Internal-only global droplet tracking. Keep the default and runtime
            # variable for the spray workflow, without exposing a user toggle.
            if not hasattr(self, "spray_global_matching"):
                self.spray_global_matching = ctk.BooleanVar(value=True)

        # Checkbox Otsu
        if not hasattr(self, 'use_otsu_var'):
            self.use_otsu_var = ctk.BooleanVar(value=True)
        self.chk_otsu = ui_checkbox(
            master=painel, 
            text="Enable Automatic Otsu Thresholding",
            variable=self.use_otsu_var
        )
        self.chk_otsu.pack(padx=10, pady=5, anchor="w")
        
        # --- SELETORES DE ESPESSURA LADO A LADO ---
        ui_label(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ui_label(parent, text=label_text, font=font('caption')).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            # Inicializa a variável se não existir
            if not hasattr(self, var_name):
                setattr(self, var_name, 2)

            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ui_entry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val))  # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ui_button(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ui_button(parent, text="+", width=22, height=22, command=lambda: alterar(1))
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

        ui_label(
            painel,
            text="Parameter adjustment",
            font=font('body', bold=True),
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        ui_label(painel, text="Number of points:").pack(anchor="w")
        
        self.lbl_thresh_val = ui_label(painel, text=f"{self.tangent_static}")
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
        ui_label(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)
        
        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ui_label(parent, text=label_text, font=font('caption')).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ui_entry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val)) # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ui_button(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ui_button(parent, text="+", width=22, height=22, command=lambda: alterar(1))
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

        ui_label(
            painel, 
            text="Parameter adjustment", 
            font=font('body', bold=True), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        ui_label(painel, text="Number of points:").pack(anchor="w")
        
        self.lbl_thresh_val = ui_label(painel, text=f"{self.tangent_static_pol}")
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
        ui_label(painel, text="Number of points base:").pack(anchor="w", pady=(10, 0))
        
        self.lbl_base_pts_val = ui_label(painel, text=f"{self.tangent_static_base_points}")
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
        ui_label(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        # --- INTEGRAÇÃO DA MORFOLOGIA ---
        self.mostrar_ajustes_morfologia(painel)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ui_label(parent, text=label_text, font=font('caption')).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ui_entry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val)) # Limite entre 1 e 10
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ui_button(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ui_button(parent, text="+", width=22, height=22, command=lambda: alterar(1))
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

        ui_label(
            painel, 
            text="Parameter adjustment (Manual)", 
            font=font('body', bold=True), 
            text_color="#1f538d"
        ).pack(pady=(0, 10))

        # Controles de Espessura para as linhas manuais
        ui_label(painel, text="Thickness:").pack(anchor="w", pady=(10, 0))
        thick_frame = ctk.CTkFrame(painel, fg_color="transparent")
        thick_frame.pack(fill="x", pady=5)

        def criar_seletor_linha(parent, label_text, var_name, row):
            ui_label(parent, text=label_text, font=font('caption')).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            
            if not hasattr(self, var_name):
                setattr(self, var_name, 2)

            val_var = tk.StringVar(value=str(getattr(self, var_name)))
            entry = ui_entry(parent, textvariable=val_var, width=35, height=22, justify="center")
            entry.grid(row=row, column=2, padx=2, pady=2)
            
            def alterar(delta):
                try:
                    val = int(val_var.get()) + delta
                    val = max(1, min(10, val))
                    val_var.set(str(val))
                    setattr(self, var_name, val)
                except ValueError:
                    pass

            btn_menos = ui_button(parent, text="-", width=22, height=22, command=lambda: alterar(-1))
            btn_menos.grid(row=row, column=1, padx=1, pady=2)
            
            btn_mais = ui_button(parent, text="+", width=22, height=22, command=lambda: alterar(1))
            btn_mais.grid(row=row, column=3, padx=1, pady=2)

        criar_seletor_linha(thick_frame, "Baseline:", "thick_static_baseline", 0)
        criar_seletor_linha(thick_frame, "Tangent:", "thick_static_tangent", 1)

    def update_thresh_value_static_base_points(self, val):
        """Atualiza o valor da variável e do label em tempo real"""
        self.tangent_static_base_points = int(val)
        self.lbl_thresh_val.configure(text=f"{self.tangent_static_base_points}")
