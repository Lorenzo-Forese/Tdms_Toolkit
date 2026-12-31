import os
import sys
from PIL import Image, ImageTk, ImageOps
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import numpy as np
import pandas as pd
from nptdms import TdmsFile
import scipy.io
from asammdf import MDF, Signal
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class TDMSConverterPlotter:
    def __init__(self, root):
        self.root = root
        self.root.title("TDMS Converter & Plotter")
        self.root.geometry("1150x750")

        self.tdms_path = None
        self.channels_data = {}  # {'Gruppo/Canale': np.array}
        self.time_data = {}      # {'Gruppo/Canale': np.array}

        self._build_ui()

    def _build_ui(self):
        # --- Barra superiore: Caricamento ed Esportazione ---
        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Button(top_frame, text="Carica file .TDMS", command=self.load_tdms).pack(side=tk.LEFT, padx=5)
        self.file_label = ttk.Label(top_frame, text="Nessun file caricato", foreground="gray")
        self.file_label.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)

        ttk.Label(top_frame, text="Esporta come:").pack(side=tk.LEFT, padx=5)
        ttk.Button(top_frame, text=".CSV", command=lambda: self.export_file("csv")).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_frame, text=".MAT", command=lambda: self.export_file("mat")).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_frame, text=".MF4", command=lambda: self.export_file("mf4")).pack(side=tk.LEFT, padx=2)

        # --- Corpo principale diviso in due ---
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Pannello sinistro: Albero canali a cartelle
        left_frame = ttk.LabelFrame(main_pane, text="Canali disponibili (selezione multipla)", padding=5)
        main_pane.add(left_frame, weight=1)

        # 1. Logo in fondo (sotto i due pulsanti)
        logo_path = self._resource_path("logo.png")
        if os.path.exists(logo_path):
            img = Image.open(logo_path).convert("RGBA")
            img.thumbnail((140, 140), Image.Resampling.LANCZOS)

            # Rende trasparenti tutti i pixel bianchi o quasi bianchi (esterno e interno)
            datas = img.getdata()
            new_data = []
            for r, g, b, a in datas:
                if r > 220 and g > 220 and b > 220:
                    new_data.append((255, 255, 255, 0))
                else:
                    new_data.append((r, g, b, a))
            img.putdata(new_data)

            # Converte in grigio tenue al 30% di opacità
            gray = ImageOps.grayscale(img)
            alpha = img.getchannel("A").point(lambda p: int(p * 0.30))
            img_gray = Image.merge("RGBA", (gray, gray, gray, alpha))

            self.logo_tk = ImageTk.PhotoImage(img_gray)  # salva il riferimento su self!
            ttk.Label(left_frame, image=self.logo_tk, anchor="center").pack(side=tk.BOTTOM, pady=(6, 2))

        # 2. Pulsanti subito sopra il logo (una sola volta!)
        btn_frame = ttk.Frame(left_frame, padding=(0, 5))
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(btn_frame, text="Mostra Grafico e Statistiche", command=self.plot_selected).pack(fill=tk.X, pady=2)
        ttk.Button(btn_frame, text="Pulisci Tutto", command=self.clear_plot).pack(fill=tk.X, pady=2)

        # 3. Albero dei canali in alto (occupa tutto lo spazio rimanente)
        list_frame = ttk.Frame(left_frame)
        list_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(list_frame, show="tree", selectmode="extended")
        self.tree.column("#0", minwidth=150, stretch=True)
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.config(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Pannello destro: Grafico + Tabella Statistiche
        right_pane = ttk.PanedWindow(main_pane, orient=tk.VERTICAL)
        main_pane.add(right_pane, weight=3)

        # Area Grafico
        plot_frame = ttk.LabelFrame(right_pane, text="Grafico", padding=5)
        right_pane.add(plot_frame, weight=3)

        self.fig, self.ax = plt.subplots(figsize=(6, 4), dpi=100)
        self.ax.grid(True, linestyle='--', alpha=0.6)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        toolbar = NavigationToolbar2Tk(self.canvas, plot_frame)
        toolbar.update()

        # Area Statistiche in bella vista
        stats_frame = ttk.LabelFrame(right_pane, text="Statistiche Canali Selezionati", padding=5)
        right_pane.add(stats_frame, weight=1)

        cols = ("canale", "media", "varianza", "std", "p50", "p95", "p99", "p99_9", "wcet")
        self.stats_tree = ttk.Treeview(stats_frame, columns=cols, show="headings", height=5)

        headers = {
            "canale": ("Canale", 180, tk.W),
            "media": ("Media", 85, tk.E),
            "varianza": ("Varianza", 85, tk.E),
            "std": ("Dev. Std", 85, tk.E),
            "p50": ("p50", 80, tk.E),
            "p95": ("p95", 80, tk.E),
            "p99": ("p99", 80, tk.E),
            "p99_9": ("p99.9", 80, tk.E),
            "wcet": ("WCET (Max)", 95, tk.E),
        }

        for col_id, (text, width, anchor) in headers.items():
            self.stats_tree.heading(col_id, text=text)
            self.stats_tree.column(col_id, width=width, anchor=anchor, minwidth=60)

        stats_scroll_y = ttk.Scrollbar(stats_frame, orient=tk.VERTICAL, command=self.stats_tree.yview)
        stats_scroll_x = ttk.Scrollbar(stats_frame, orient=tk.HORIZONTAL, command=self.stats_tree.xview)
        self.stats_tree.configure(yscrollcommand=stats_scroll_y.set, xscrollcommand=stats_scroll_x.set)

        self.stats_tree.grid(row=0, column=0, sticky="nsew")
        stats_scroll_y.grid(row=0, column=1, sticky="ns")
        stats_scroll_x.grid(row=1, column=0, sticky="ew")
        stats_frame.rowconfigure(0, weight=1)
        stats_frame.columnconfigure(0, weight=1)

    def load_tdms(self):
        path = filedialog.askopenfilename(filetypes=[("TDMS files", "*.tdms")])
        if not path:
            return

        try:
            tdms_file = TdmsFile.read(path)
            self.channels_data.clear()
            self.time_data.clear()
            for item in self.tree.get_children():
                self.tree.delete(item)

            for group in tdms_file.groups():
                group_id = self.tree.insert(
                    "", tk.END,
                    text=f" {group.name}",
                    open=False
                )

                for channel in group.channels():
                    full_name = f"{group.name}/{channel.name}"
                    data = np.asarray(channel[:])
                    self.channels_data[full_name] = data

                    try:
                        t = channel.time_track()
                        self.time_data[full_name] = np.asarray(t)
                    except KeyError:
                        self.time_data[full_name] = np.arange(len(data))

                    self.tree.insert(
                        group_id, tk.END,
                        iid=full_name,
                        text=f"{channel.name}"
                    )

            self.tdms_path = path
            self.file_label.config(text=os.path.basename(path), foreground="black")
            self.clear_plot()

        except Exception as e:
            messagebox.showerror("Errore di lettura", f"Impossibile leggere il file TDMS:\n{e}")

    def _compute_stats(self, y):
        """Calcola media, varianza, std, percentili e WCET gestendo eventuali NaN."""
        y_float = y.astype(np.float64, copy=False)
        valid = y_float[~np.isnan(y_float)]
        if valid.size == 0:
            return ("NaN",) * 8

        mean = np.mean(valid)
        var = np.var(valid)
        std = np.std(valid)
        p50, p95, p99, p99_9 = np.percentile(valid, [50, 95, 99, 99.9])
        wcet = np.max(valid)

        def fmt(val):
            # Usa notazione scientifica solo per valori molto piccoli o molto grandi
            if val != 0 and (abs(val) < 1e-3 or abs(val) >= 1e5):
                return f"{val:.3e}"
            return f"{val:.4f}"

        return (fmt(mean), fmt(var), fmt(std), fmt(p50), fmt(p95), fmt(p99), fmt(p99_9), fmt(wcet))

    def plot_selected(self):
        selected_ids = self.tree.selection()
        # Tieni solo i canali (nodi foglia presenti in self.channels_data), ignorando le cartelle
        channel_names = [iid for iid in selected_ids if iid in self.channels_data]

        if not channel_names:
            messagebox.showwarning("Attenzione", "Apri una cartella e seleziona almeno un canale.")
            return

        self.ax.clear()
        for row in self.stats_tree.get_children():
            self.stats_tree.delete(row)

        for name in channel_names:
            y = self.channels_data[name]
            x = self.time_data[name]

            if not np.issubdtype(y.dtype, np.number):
                messagebox.showwarning("Canale saltato", f"Il canale '{name}' non contiene dati numerici.")
                continue

            self.ax.plot(x, y, label=name, linewidth=1.2)
            stats = self._compute_stats(y)
            self.stats_tree.insert("", tk.END, values=(name, *stats))

        self.ax.set_xlabel("Tempo (s) / Campioni")
        self.ax.set_ylabel("Valore")
        self.ax.grid(True, linestyle='--', alpha=0.6)
        self.ax.legend(loc="best", fontsize="small")
        self.fig.tight_layout()
        self.canvas.draw()

    def clear_plot(self):
        self.ax.clear()
        self.ax.grid(True, linestyle='--', alpha=0.6)
        self.canvas.draw()
        for row in self.stats_tree.get_children():
            self.stats_tree.delete(row)

    def _sanitize_name(self, name):
        clean = name.replace("/", "_").replace(" ", "_").replace("-", "_")
        return clean[:63]

    def _resource_path(self, relative_path):
        base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_path, relative_path)

    def export_file(self, fmt):
        if not self.channels_data:
            messagebox.showwarning("Attenzione", "Carica prima un file TDMS.")
            return

        default_name = os.path.splitext(os.path.basename(self.tdms_path))[0]
        save_path = filedialog.asksaveasfilename(
            initialfile=f"{default_name}.{fmt}",
            defaultextension=f".{fmt}",
            filetypes=[(f"{fmt.upper()} files", f"*.{fmt}")]
        )
        if not save_path:
            return

        try:
            if fmt == "csv":
                df = pd.DataFrame({k: pd.Series(v) for k, v in self.channels_data.items()})
                df.to_csv(save_path, index=False)

            elif fmt == "mat":
                mat_dict = {self._sanitize_name(k): v for k, v in self.channels_data.items()}
                scipy.io.savemat(save_path, mat_dict)

            elif fmt == "mf4":
                mdf = MDF()
                signals = []
                for name, samples in self.channels_data.items():
                    if not np.issubdtype(samples.dtype, np.number):
                        continue
                    timestamps = self.time_data[name].astype(np.float64)
                    sig = Signal(
                        samples=samples,
                        timestamps=timestamps,
                        name=name
                    )
                    signals.append(sig)
                mdf.append(signals)
                mdf.save(save_path, overwrite=True)

            messagebox.showinfo("Esportazione completata", f"File salvato con successo:\n{save_path}")

        except Exception as e:
            messagebox.showerror("Errore di esportazione", f"Errore durante il salvataggio in .{fmt}:\n{e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = TDMSConverterPlotter(root)
    root.mainloop()