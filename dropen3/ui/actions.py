"""Behavior-preserving extraction from Dropen3_new.py.

Method bodies and signatures are mechanically copied without intentional edits.
"""

from ..compat import *
from ..science.legacy_methods import *
from .tooltip import Tooltip
from .branding import brand_plot_windows
from .analysis_plots import plot_secondary_droplets, style_analysis_plots
from .appearance import figure_size, value
from .wls_diagnostics import open_wls_diagnostic, clear_wls_history
from ..workflows.media_types import media_kind, required_media_kind
from ..workflows.wls_runtime import cancel_wls_scheduled_frame


class ActionsMixin:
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

    def reset_analysis(self):
        """
        Limpa todos os dados de medições, reinicia a tabela, o status 
        e remove a mídia da visualização.
        """
        clear_wls_history(self)
        self._reset_media_homes()
        # 1. Parar reprodução de vídeo/loops ativos imediatamente
        if hasattr(self, 'after_id') and self.after_id:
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

    def plot_graph(self, type):
        if type == "HIS_WLS_PAINEL_COMPLETO":
            # The collaborator's six-panel report uses preserved WLS point history,
            # not the video preview or an already transformed Data Table.
            return open_wls_diagnostic(self)
        from dropen3.ui.plot_lifecycle import PlotSession
        if type not in {
            'DROP_BETA',
            'DROP_BETA_DIA',
            'DROP_BETA_DIA_SPRAY',
            'DROP_BETA_MAX',
            'DROP_BETA_MAX_FIT',
            'DROP_BETA_MAX_FIT_BEFORE_AFTER',
            'DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY',
            'DROP_BETA_MAX_FIT_SPRAY',
            'DROP_BETA_MAX_SPRAY',
            'DROP_BETA_SPRAY',
            'DROP_DIA',
            'DROP_DIA_ALT',
            'DROP_DIA_ALT_SPRAY',
            'DROP_DIA_SPRAY',
            'DROP_DROPLET_DIST',
            'DROP_SPRAY_ANGLE',
            'DROP_TOTAL_COUNT',
            'HIS_ANG_AREA',
            'HIS_ANG_DIA',
            'HIS_ANG_DIA_FIT',
            'HIS_ANG_DIA_FIT_FILTER',
            'HIS_DIA_BASE_TIME',
            'HIS_DIA_CA',
            'HIS_DIA_CA_FIT',
            'HIS_DIA_TIME',
            'HIS_MULT',
            'HIS_MULT_FIT',
            'HIS_TIME_CA',
            'SECONDARY_DIAM_TIME',
            'SECONDARY_HISTOGRAM',
            'SECONDARY_MAX_DIAMETER',
            'SECONDARY_TRACKS',
            'WCA_EVO',
            'WCA_EVO_TWO',
            'WCA_HIST',
        }:
            messagebox.showwarning("Warning", f"Unsupported plot: {type}")
            return
        with PlotSession(plt, messagebox) as plot_session:
            previous_figures = plot_session.previous_figures
            if type in ("SECONDARY_TRACKS", "SECONDARY_MAX_DIAMETER"):
                rows = [self.tree_secondary.item(item)['values']
                        for item in self.tree_secondary.get_children()]
                if not plot_secondary_droplets(plt, type, rows):
                    messagebox.showwarning("Warning", "No valid secondary droplet data is available.")
                    return
                if not plot_session.ready():
                    return
                style_analysis_plots(plt, type, previous_figures)
                brand_plot_windows(plt, owner=self)
                plot_session.show()
                return

            # Coleta dados da Treeview (independente de quantos arquivos/linhas existam)
            data = []
            for item in self.tree.get_children():
                data.append(self.tree.item(item)['values'])

            if not data:
                messagebox.showwarning("Warning", "The data table is empty!")
                return

            df = pd.DataFrame(data)


            # These modes create their own figures. Avoid a blank extra window.
            if type not in {"HIS_ANG_DIA", "HIS_MULT", "HIS_MULT_FIT",
                            "HIS_ANG_DIA_FIT", "HIS_ANG_DIA_FIT_FILTER",
                            "HIS_ANG_AREA", "DROP_BETA_MAX_FIT_BEFORE_AFTER_SPRAY"}:
                plt.figure(figsize=figure_size())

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
            elif type == "WCA_HIST":
                angles = pd.to_numeric(df[3], errors='coerce').to_numpy(dtype=float)
                angles = angles[np.isfinite(angles)]
                if not len(angles):
                    messagebox.showwarning("Warning", "No valid contact angle data is available.")
                    return
                plt.hist(angles, bins=20, edgecolor='black', alpha=0.7, color='teal')
                plt.xlabel("Contact Angle (°)")
                plt.ylabel("Number of Measurements")
                plt.title("Distribution of Average Contact Angles")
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

                # Utiliza exclusivamente os dados das gotas secundárias
                sec_data = [
                    self.tree_secondary.item(item)['values']
                    for item in self.tree_secondary.get_children()
                ]

                if not sec_data:
                    messagebox.showwarning(
                        "Warning",
                        "The secondary droplet table is empty!"
                    )
                    return

                df_sec = pd.DataFrame(sec_data)

                # Coluna 2 = ID da gota
                # Coluna 4 = Diâmetro em mm
                df_sec[2] = pd.to_numeric(df_sec[2], errors='coerce')
                df_sec[4] = pd.to_numeric(df_sec[4], errors='coerce')

                df_sec = df_sec.dropna(subset=[2, 4])
                df_sec = df_sec[df_sec[4] > 0]

                if not df_sec.empty:

                    # Cada gota entra apenas uma vez na distribuição.
                    # Utiliza o maior diâmetro registrado durante sua trajetória.
                    diametros_unicos = (
                        df_sec.groupby(2)[4]
                        .max()
                        .values
                    )

                    plt.hist(
                        diametros_unicos,
                        bins=20,
                        color='teal',
                        edgecolor='black',
                        alpha=0.7
                    )

                    plt.xlabel("Maximum Secondary Droplet Diameter (mm)")
                    plt.ylabel("Number of Droplets")
                    plt.title("Size Distribution of Secondary Droplets")
                    plt.grid(True, linestyle='--', alpha=0.5)

                else:
                    messagebox.showwarning(
                        "Warning",
                        "No valid secondary droplet diameter was found."
                    )
                    return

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

                sec_data = []

                for item in self.tree_secondary.get_children():
                    sec_data.append(
                        self.tree_secondary.item(item)['values']
                    )

                if not sec_data:

                    messagebox.showwarning(
                        "Warning",
                        "The secondary droplet table is empty!"
                    )
                    return

                df_sec = pd.DataFrame(sec_data)

                # Colunas:
                # 1 = Tempo
                # 2 = ID da gota
                # 4 = Diâmetro em mm

                df_sec[1] = pd.to_numeric(df_sec[1], errors='coerce')
                df_sec[2] = pd.to_numeric(df_sec[2], errors='coerce')
                df_sec[4] = pd.to_numeric(df_sec[4], errors='coerce')

                df_sec = df_sec.dropna(subset=[1, 2, 4])

                if not df_sec.empty:

                    # Cada ID representa uma trajetória individual
                    for drop_id, grupo in df_sec.groupby(2):

                        grupo = grupo.sort_values(by=1)

                        plt.plot(
                            grupo[1],
                            grupo[4],
                            marker='o',
                            markersize=3,
                            linewidth=1,
                            label=f'Droplet {int(drop_id)}'
                        )

                    plt.xlabel("Time (s)")
                    plt.ylabel("Secondary Droplet Diameter (mm)")
                    plt.title("Individual Secondary Droplet Evolution")
                    plt.grid(True, linestyle='--', alpha=0.5)
                    plt.legend()

                else:

                    messagebox.showwarning(
                        "Warning",
                        "No valid numeric data was found in the secondary droplet table."
                    )


            elif type == "SECONDARY_HISTOGRAM":

                sec_data = [
                    self.tree_secondary.item(item)['values']
                    for item in self.tree_secondary.get_children()
                ]

                if not sec_data:
                    messagebox.showwarning(
                        "Warning",
                        "The secondary droplet table is empty!"
                    )
                    return

                df_sec = pd.DataFrame(sec_data)

                # Coluna 2 = ID da gota
                # Coluna 4 = Diâmetro em mm
                df_sec[2] = pd.to_numeric(df_sec[2], errors='coerce')
                df_sec[4] = pd.to_numeric(df_sec[4], errors='coerce')

                df_sec = df_sec.dropna(subset=[2, 4])
                df_sec = df_sec[df_sec[4] > 0]

                if not df_sec.empty:

                    # Uma única medida representativa por gota
                    diametros_unicos = (
                        df_sec.groupby(2)[4]
                        .max()
                        .values
                    )

                    plt.hist(
                        diametros_unicos,
                        bins=20,
                        color='coral',
                        edgecolor='black',
                        alpha=0.75
                    )

                    plt.xlabel("Maximum Secondary Droplet Diameter (mm)")
                    plt.ylabel("Number of Droplets")
                    plt.title("Secondary Droplets Histogram")
                    plt.grid(True, linestyle='--', alpha=0.5)

                else:
                    messagebox.showwarning(
                        "Warning",
                        "No valid secondary droplet diameter was found."
                    )
                    return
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
                    print("Warning: No valid numeric data was found for DROP_DIA_SPRAY.")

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
                    print("Warning: All data was filtered out (angles > 180°).")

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
                    plt.scatter(t, ang_medio, color='red', s=10, label="Experimental Data")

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
                            plt.plot(t_linha, p(t_linha), "--", color='blue', linewidth=2, label="Linear Trend")

                            # Opcional: Imprime no console os parâmetros do ajuste
                            print(f"Fit completed: y = {z[0]:.4f}x + {z[1]:.4f} (n={len(t)})")

                        except Exception as e:
                            print(f"Error calculating the adjustment: {e}")

                    plt.xlabel("Diameter (mm)")
                    plt.ylabel("Contact Angle (°)")
                    plt.title("Drop Diameter vs Contact Angle")
                    plt.legend() # Adiciona a legenda para identificar dados vs fit
                else:
                    print("Warning: All data has been filtered. (angles > 180°).")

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

                fig, ax1 = plt.subplots(figsize=figure_size())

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
                fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=figure_size(3), sharex=True)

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
                    label="Base Diameter",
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
                fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=figure_size(3), sharex=True)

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
                ax2.scatter(t, diam_base, s=12, color="purple", alpha=0.4, facecolors="none", edgecolors="purple", label="Base Diameter")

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
                    messagebox.showwarning("Warning", "Insufficient data points for segmentation and curve fitting.")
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
                limiar_estatico = 0.02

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
                fig, ax = plt.subplots(figsize=figure_size())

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

                # --- ESTILIZAÇÃO GRÁFICA PADRÃO PERIÓDICO CIENTÍFICO ---
                ax.set_xlabel('Droplet Base Diameter (px)', fontsize=int(value("charts", 'axis_label')), fontweight='bold', labelpad=int(value("charts", "axis_label_padding")))
                ax.set_ylabel('Contact Angle (°)', fontsize=int(value("charts", 'axis_label')), fontweight='bold', labelpad=int(value("charts", "axis_label_padding")))

                ax.grid(True, linestyle=':', alpha=0.6)
                ax.tick_params(axis='both', which='major', labelsize=int(value("charts", "tick_label")))
                ax.legend(loc='lower left', fontsize=int(value("charts", 'legend')), frameon=True, facecolor='#ffffff', edgecolor='#d3d3d3')

                xlim = ax.get_xlim()
                ylim = ax.get_ylim()
                dx_pad = 0.08 * (xlim[1] - xlim[0])
                dy_pad = 0.08 * (ylim[1] - ylim[0])

                def conter_na_caixa(x_val, y_val):
                    x_clamped = np.clip(x_val, xlim[0] + dx_pad, xlim[1] - dx_pad)
                    y_clamped = np.clip(y_val, ylim[0] + dy_pad, ylim[1] - dy_pad)
                    return float(x_clamped), float(y_clamped)

                # --- ANOTAÇÕES DOS CRUZAMENTOS COM AVANÇO ---
                if p_esq_adv is not None and p_esq_inv is not None:
                    m_adv, c_adv = p_esq_adv
                    m_inv, c_inv = p_esq_inv
                    denom = (1 - m_adv * m_inv)
                    if abs(denom) > 1e-6:
                        ang_cru_esq = (m_adv * c_inv + c_adv) / denom
                        diam_cru_esq = m_inv * ang_cru_esq + c_inv
                        xy_pos = conter_na_caixa(diam_cru_esq, ang_cru_esq)
                        xytext_pos = conter_na_caixa(diam_cru_esq - 4, ang_cru_esq + 6)

                        ax.annotate(r'$\theta_{Adv-Left}=$' f'{int(round(ang_cru_esq))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                if p_dir_adv is not None and p_dir_inv is not None:
                    m_adv_d, c_adv_d = p_dir_adv
                    m_inv_d, c_inv_d = p_dir_inv
                    denom_d = (1 - m_adv_d * m_inv_d)
                    if abs(denom_d) > 1e-6:
                        ang_cru_dir = (m_adv_d * c_inv_d + c_adv_d) / denom_d
                        diam_cru_dir = m_inv_d * ang_cru_dir + c_inv_d
                        xy_pos = conter_na_caixa(diam_cru_dir, ang_cru_dir)
                        xytext_pos = conter_na_caixa(diam_cru_dir - 4, ang_cru_dir - 8)

                        ax.annotate(r'$\theta_{Adv-Right}=$'f'{int(round(ang_cru_dir))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                # --- ANOTAÇÕES DOS CRUZAMENTOS COM RECUO ---
                if p_esq_rec is not None and p_esq_inv is not None:
                    m_rec, c_rec = p_esq_rec
                    m_inv, c_inv = p_esq_inv
                    denom_rec = (1 - m_rec * m_inv)
                    if abs(denom_rec) > 1e-6:
                        ang_cru_esq_rec = (m_rec * c_inv + c_rec) / denom_rec
                        diam_cru_esq_rec = m_inv * ang_cru_esq_rec + c_inv
                        xy_pos = conter_na_caixa(diam_cru_esq_rec, ang_cru_esq_rec)
                        xytext_pos = conter_na_caixa(diam_cru_esq_rec - 6, ang_cru_esq_rec - 10)

                        ax.annotate(r'$\theta_{Rec-Left}=$' f'{int(round(ang_cru_esq_rec))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                if p_dir_rec is not None and p_dir_inv is not None:
                    m_rec_d, c_rec_d = p_dir_rec
                    m_inv_d, c_inv_d = p_dir_inv
                    denom_rec_d = (1 - m_rec_d * m_inv_d)
                    if abs(denom_rec_d) > 1e-6:
                        ang_cru_dir_rec = (m_rec_d * c_inv_d + c_rec_d) / denom_rec_d
                        diam_cru_dir_rec = m_inv_d * ang_cru_dir_rec + c_inv_d
                        xy_pos = conter_na_caixa(diam_cru_dir_rec, ang_cru_dir_rec)
                        xytext_pos = conter_na_caixa(diam_cru_dir_rec - 4, ang_cru_dir_rec + 6)

                        ax.annotate(r'$\theta_{Rec-Right}=$' f'{int(round(ang_cru_dir_rec))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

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
                    messagebox.showwarning("Warning", "Insufficient data points for segmentation and curve fitting.")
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
                fig, ax = plt.subplots(figsize=figure_size())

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

                # 6. Estilização Gráfica Padrão Periódico Científico
                ax.set_xlabel('Droplet Base Diameter (px)', fontsize=int(value("charts", 'axis_label')), fontweight='bold', labelpad=int(value("charts", "axis_label_padding")))
                ax.set_ylabel('Contact Angle (°)', fontsize=int(value("charts", 'axis_label')), fontweight='bold', labelpad=int(value("charts", "axis_label_padding")))
                #ax.set_title('WLS Hysteresis Correlation: Contact Angles vs. Base Diameter', fontsize=int(value("charts", 'tick_label')), fontweight='bold', pad=12)

                ax.grid(True, linestyle=':', alpha=0.6)
                ax.tick_params(axis='both', which='major', labelsize=int(value("charts", "tick_label")))
                ax.legend(loc='lower left', fontsize=int(value("charts", 'legend')), frameon=True, facecolor='#ffffff', edgecolor='#d3d3d3')

                xlim = ax.get_xlim()
                ylim = ax.get_ylim()
                dx_pad = 0.08 * (xlim[1] - xlim[0])
                dy_pad = 0.08 * (ylim[1] - ylim[0])

                def conter_na_caixa(x_val, y_val):
                    x_clamped = np.clip(x_val, xlim[0] + dx_pad, xlim[1] - dx_pad)
                    y_clamped = np.clip(y_val, ylim[0] + dy_pad, ylim[1] - dy_pad)
                    return float(x_clamped), float(y_clamped)

                # --- ANOTAÇÕES DOS CRUZAMENTOS COM AVANÇO ---
                if p_esq_adv is not None and p_esq_inv is not None:
                    m_adv, c_adv = p_esq_adv
                    m_inv, c_inv = p_esq_inv
                    denom = (1 - m_adv * m_inv)
                    if abs(denom) > 1e-6:
                        ang_cru_esq = (m_adv * c_inv + c_adv) / denom
                        diam_cru_esq = m_inv * ang_cru_esq + c_inv
                        xy_pos = conter_na_caixa(diam_cru_esq, ang_cru_esq)
                        xytext_pos = conter_na_caixa(diam_cru_esq - 4, ang_cru_esq + 6)

                        ax.annotate(r'$\theta_{Adv-Left}=$' f'{int(round(ang_cru_esq))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                if p_dir_adv is not None and p_dir_inv is not None:
                    m_adv_d, c_adv_d = p_dir_adv
                    m_inv_d, c_inv_d = p_dir_inv
                    denom_d = (1 - m_adv_d * m_inv_d)
                    if abs(denom_d) > 1e-6:
                        ang_cru_dir = (m_adv_d * c_inv_d + c_adv_d) / denom_d
                        diam_cru_dir = m_inv_d * ang_cru_dir + c_inv_d
                        xy_pos = conter_na_caixa(diam_cru_dir, ang_cru_dir)
                        xytext_pos = conter_na_caixa(diam_cru_dir - 4, ang_cru_dir - 8)

                        ax.annotate(r'$\theta_{Adv-Right}=$'f'{int(round(ang_cru_dir))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                # --- ANOTAÇÕES DOS CRUZAMENTOS COM RECUO ---
                if p_esq_rec is not None and p_esq_inv is not None:
                    m_rec, c_rec = p_esq_rec
                    m_inv, c_inv = p_esq_inv
                    denom_rec = (1 - m_rec * m_inv)
                    if abs(denom_rec) > 1e-6:
                        ang_cru_esq_rec = (m_rec * c_inv + c_rec) / denom_rec
                        diam_cru_esq_rec = m_inv * ang_cru_esq_rec + c_inv
                        xy_pos = conter_na_caixa(diam_cru_esq_rec, ang_cru_esq_rec)
                        xytext_pos = conter_na_caixa(diam_cru_esq_rec - 6, ang_cru_esq_rec - 10)

                        ax.annotate(r'$\theta_{Rec-Left}=$' f'{int(round(ang_cru_esq_rec))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                if p_dir_rec is not None and p_dir_inv is not None:
                    m_rec_d, c_rec_d = p_dir_rec
                    m_inv_d, c_inv_d = p_dir_inv
                    denom_rec_d = (1 - m_rec_d * m_inv_d)
                    if abs(denom_rec_d) > 1e-6:
                        ang_cru_dir_rec = (m_rec_d * c_inv_d + c_rec_d) / denom_rec_d
                        diam_cru_dir_rec = m_inv_d * ang_cru_dir_rec + c_inv_d
                        xy_pos = conter_na_caixa(diam_cru_dir_rec, ang_cru_dir_rec)
                        xytext_pos = conter_na_caixa(diam_cru_dir_rec - 4, ang_cru_dir_rec + 6)

                        ax.annotate(r'$\theta_{Rec-Right}=$' f'{int(round(ang_cru_dir_rec))}°',
                                    xy=xy_pos,
                                    xytext=xytext_pos,
                                    ha='right',
                                    arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=6),
                                    fontsize=int(value("charts", 'annotation')), fontweight='bold', clip_on=True,
                                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray", alpha=0.8))

                plt.tight_layout()
            elif type == "HIS_ANG_AREA":

                try:
                    ang_esq = pd.to_numeric(df[3])
                    ang_dir = pd.to_numeric(df[4])
                    area    = pd.to_numeric(df[6])
                except Exception as e:
                    messagebox.showerror("Error", "Insufficient data columns for Area.")
                    return

                fig, ax = plt.subplots(figsize=figure_size())

                # Média dos ângulos para ver a tendência central
                ang_medio = (ang_esq + ang_dir) / 2
                ax.plot(area, ang_medio, color='black', linestyle='--', label='Average', alpha=0.7)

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
                    print("Warning: No valid data was found for DROP_BETA_SPRAY.")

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
                         horizontalalignment='center', fontweight='bold', fontsize=int(value("charts", 'annotation')))

                plt.text(posicao_centro_retraçao, y_text, "Retracting",
                         horizontalalignment='center', fontweight='bold', fontsize=int(value("charts", 'annotation')))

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
                         horizontalalignment='center', color='red', fontweight='bold', fontsize=int(value("charts", 'annotation')))

                # 7. Formatação de Eixos e Títulos
                plt.xlabel("Time (s)")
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
                    messagebox.showwarning("Warning", "There is not enough valid numeric data to plot this chart.")
                    return

                # Start the plot at the first nonzero beta; retain later zeros.
                first_nonzero = np.flatnonzero(beta != 0)
                if first_nonzero.size == 0:
                    messagebox.showwarning("Warning", "No nonzero spreading factor is available to plot this chart.")
                    return
                start = int(first_nonzero[0])
                t = t[start:]
                beta = beta[start:]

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
                plt.figure(figsize=figure_size())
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
                         horizontalalignment='center', fontweight='bold', fontsize=int(value("charts", 'annotation')))

                plt.text(posicao_centro_retraçao, y_text, "Retracting",
                         horizontalalignment='center', fontweight='bold', fontsize=int(value("charts", 'annotation')))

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
                         horizontalalignment='center', color='red', fontweight='bold', fontsize=int(value("charts", 'annotation')))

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
                    print("Warning: No valid data was found for DROP_BETA_DIA_SPRAY.")

            if not plot_session.ready():
                return
            plt.grid(True, alpha=0.3)
            style_analysis_plots(plt, type, previous_figures)
            brand_plot_windows(plt, owner=self)
            plot_session.show()

    def toggle_analysis(self):
        """Single Start / Pause / Continue control for scientific playback."""
        if self._is_analysis_running() and not getattr(self, '_analysis_paused', False):
            self.pause_analysis()
        else:
            self.start_analysis()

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
            from dropen3.ui.workflow_feedback import pulse_analysis_methods
            pulse_analysis_methods(self)
            return

        
        
        required = required_media_kind(self.current_mode)
        if required is not None and media_kind(getattr(self, 'video_path', None)) != required:
            self._warn_incompatible_media(required)
            return

        # --- 3. RETOMADA / EXECUÇÃO DA ANÁLISE ---
        if not self._is_analysis_running():
            was_paused = bool(getattr(self, '_analysis_paused', False) or
                              (getattr(self, 'analysis_active', False) and
                               not getattr(self, 'vel_active', False)))
            self.analysis_active = True
            self.vel_active = True
            self._analysis_paused = False
            self._restore_binary_live_preview()
            self.lbl_status.configure(text='Analysis resumed...' if was_paused else 'Analysis started...')
            self._mark_analysis_started()
            if was_paused:
                # Existing WLS/Impact loops have a scheduled pause-poll tick.
                # Do not start a second callback chain or duplicate measurements.
                return
            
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
        """Pause safely without seeking scientific captures or erasing data."""
        if not getattr(self, 'analysis_active', False):
            return
        self.analysis_active = False
        self.vel_active = False
        self._analysis_paused = True
        self.lbl_status.configure(text='Analysis PAUSED.')
        self._sync_analysis_play_button()

    def reset_all(self):
        """Completely reset the program's state and clear the collected data."""
        clear_wls_history(self)
        self._reset_media_homes()
        # 1. Para qualquer execução ou loop de vídeo ativo
        self.video_playing = False
        self.analysis_active = False
        self.vel_active = False
        self._analysis_paused = False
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
        if modo_atual == "WCA" or media_kind(path_video) != "video":
            messagebox.showwarning("Video Required", "Restart is available for loaded videos only.")
            return

        # A new WLS run must not mix diagnostic points from a previous run.
        # The panel previously picked the *first* duplicate (frame, side), so
        # changing Tangent Points looked ineffective even after Restart.
        is_wls_restart = modo_atual == "HIS" and metodo_atual in (
            "WCA_WLS_DINAMICO", "WCA_WLS_PRIMEIRO_FRAME"
        )
        if is_wls_restart:
            cancel_wls_scheduled_frame(self)
            clear_wls_history(self)
            if hasattr(self, 'ultimo_bin_img'):
                del self.ultimo_bin_img

        # A new run must start with an empty binary history. Keep this inline
        # so the legacy restart callback remains executable in isolation.
        for viewer in tuple(getattr(self, '_binary_viewers', {}).values()):
            viewer.close()
        self._analysis_paused = False
        restore_preview = getattr(self, '_restore_binary_live_preview', None)
        if callable(restore_preview):
            restore_preview()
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

        sync_button = getattr(self, '_sync_analysis_play_button', None)
        if callable(sync_button):
            sync_button()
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
                ("CSV (semicolon-separated)", "*.csv"),
                ("Text (TAB)", "*.txt"),
                ("All files", "*.*")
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
