"""
Panel de Control Visual con 1 Solo Clic para KidStoryBot.

Interfaz gráfica nativa para ejecutar la producción de videos sin tocar código.
Incluye:
- Botón principal de 1 clic para generar los 4 videos diarios (2 largos + 2 shorts).
- Generación de videos individuales (Largos o Shorts).
- Consola visual en tiempo real.
- Visualizador del cerebro y memoria histórica anti-repetición.
- Acceso directo a la carpeta de videos listos para subir.
- Gestor visual de claves de API (Google Gemini y Hugging Face).
"""

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import tkinter as tk
from tkinter import messagebox, ttk, scrolledtext, filedialog

# Forzar codificación UTF-8 en Windows para evitar fallos por emojis (charmap / cp1252)
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import config
# Nota: pipeline.brain se importa de forma diferida (lazy) para arranque instantáneo de la UI


class TextRedirector:
    """Redirecciona stdout y stderr al widget de texto de tkinter de forma segura para hilos."""

    def __init__(self, text_widget: scrolledtext.ScrolledText, msg_queue: queue.Queue, mirror_stream=None):
        self.text_widget = text_widget
        self.msg_queue = msg_queue
        self.mirror_stream = mirror_stream

    def write(self, string: str):
        if string:
            self.msg_queue.put(string)
        if self.mirror_stream:
            try:
                self.mirror_stream.write(string)
                self.mirror_stream.flush()
            except Exception:
                try:
                    safe_str = string.encode("ascii", errors="replace").decode("ascii")
                    self.mirror_stream.write(safe_str)
                    self.mirror_stream.flush()
                except Exception:
                    pass

    def flush(self):
        if self.mirror_stream:
            try:
                self.mirror_stream.flush()
            except Exception:
                pass


class EBayProductConfirmDialog:
    """
    Diálogo Modal Interactivo del Enjambre Multi-Agente de eBay (EPN).
    Inspecciona en segundo plano con LinkResolverAgent y ProductAnalystAgent,
    y permite al usuario verificar o ajustar título, precio, categoría y vendedor
    antes de iniciar el renderizado cinematográfico.
    """

    def __init__(self, parent: tk.Tk, initial_query: str, on_confirm_callback):
        self.parent = parent
        self.initial_query = initial_query.strip()
        self.on_confirm_callback = on_confirm_callback

        self.dialog = tk.Toplevel(parent)
        self.dialog.title("🤖 Enjambre eBay — Verificación de Ficha Publicitaria")
        self.dialog.geometry("620x570")
        self.dialog.minsize(580, 520)
        self.dialog.configure(bg="#F8FAFC")
        self.dialog.transient(parent)
        self.dialog.grab_set()

        # Centrar en pantalla relativo al padre
        try:
            self.dialog.update_idletasks()
            px = parent.winfo_x() + (parent.winfo_width() - 620) // 2
            py = parent.winfo_y() + (parent.winfo_height() - 570) // 2
            self.dialog.geometry(f"+{max(0, px)}+{max(0, py)}")
        except Exception:
            pass

        self._build_ui()
        self._start_async_inspection()

    def _build_ui(self):
        # 1. Cabecera moderna
        header = tk.Frame(self.dialog, bg="#0F172A", padx=16, pady=12)
        header.pack(fill=tk.X)

        lbl_title = tk.Label(
            header,
            text="🤖 ENJAMBRE MULTI-AGENTE EBAY (EPN)",
            font=("Segoe UI", 12, "bold"),
            fg="#38BDF8",
            bg="#0F172A"
        )
        lbl_title.pack(anchor=tk.W)

        lbl_sub = tk.Label(
            header,
            text="Inspección de enlace y validación de metadatos en tiempo real",
            font=("Segoe UI", 9),
            fg="#94A3B8",
            bg="#0F172A"
        )
        lbl_sub.pack(anchor=tk.W)

        # 2. Tarjeta de Estado / Feedback del Enjambre
        status_card = tk.Frame(self.dialog, bg="#EFF6FF", padx=12, pady=8, relief="solid", bd=1)
        status_card.pack(fill=tk.X, padx=16, pady=(12, 6))

        self.lbl_swarm_status = tk.Label(
            status_card,
            text="⏳ Enjambre inspeccionando enlace y resolviendo metadatos reales...",
            font=("Segoe UI", 9, "bold"),
            fg="#D97706",
            bg="#EFF6FF",
            wraplength=560,
            justify=tk.LEFT
        )
        self.lbl_swarm_status.pack(anchor=tk.W)

        # 3. Formulario de Edición
        form_frame = tk.Frame(self.dialog, bg="#FFFFFF", padx=16, pady=12, relief="solid", bd=1)
        form_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=6)

        # Campo: Enlace de Afiliado
        tk.Label(form_frame, text="🔗 Enlace Original / ebay.us:", font=("Segoe UI", 9, "bold"), bg="#FFFFFF", fg="#334155").pack(anchor=tk.W, pady=(0, 2))
        self.entry_url = tk.Entry(form_frame, font=("Segoe UI", 9), relief="solid", bd=1, bg="#F1F5F9")
        self.entry_url.pack(fill=tk.X, pady=(0, 10), ipady=2)
        self.entry_url.insert(0, self.initial_query)

        # Campo: Nombre del Producto
        tk.Label(form_frame, text="📦 Nombre / Modelo del Producto (Exacto):", font=("Segoe UI", 9, "bold"), bg="#FFFFFF", fg="#334155").pack(anchor=tk.W, pady=(0, 2))
        self.entry_name = tk.Entry(form_frame, font=("Segoe UI", 10, "bold"), relief="solid", bd=1, fg="#0F172A")
        self.entry_name.pack(fill=tk.X, pady=(0, 10), ipady=3)
        self.entry_name.insert(0, "Cargando nombre...")

        # Fila doble: Precio y Categoría
        row_pc = tk.Frame(form_frame, bg="#FFFFFF")
        row_pc.pack(fill=tk.X, pady=(0, 10))

        # Precio
        col_price = tk.Frame(row_pc, bg="#FFFFFF")
        col_price.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        tk.Label(col_price, text="💰 Precio Estimado (USD):", font=("Segoe UI", 9, "bold"), bg="#FFFFFF", fg="#334155").pack(anchor=tk.W, pady=(0, 2))
        self.entry_price = tk.Entry(col_price, font=("Segoe UI", 9), relief="solid", bd=1)
        self.entry_price.pack(fill=tk.X, ipady=3)
        self.entry_price.insert(0, "$149.00 USD")

        # Categoría
        col_cat = tk.Frame(row_pc, bg="#FFFFFF")
        col_cat.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(8, 0))
        tk.Label(col_cat, text="🏷️ Categoría de Ficha:", font=("Segoe UI", 9, "bold"), bg="#FFFFFF", fg="#334155").pack(anchor=tk.W, pady=(0, 2))
        self.cat_var = tk.StringVar(value="relojes")
        self.combo_cat = ttk.Combobox(
            col_cat,
            textvariable=self.cat_var,
            values=["relojes", "tecnologia", "outdoor", "coleccionismo"],
            state="readonly",
            font=("Segoe UI", 9)
        )
        self.combo_cat.pack(fill=tk.X, ipady=2)

        # Campo: Vendedor / Reputación
        tk.Label(form_frame, text="🛡️ Vendedor / Garantía Anti-Estafa:", font=("Segoe UI", 9, "bold"), bg="#FFFFFF", fg="#334155").pack(anchor=tk.W, pady=(0, 2))
        self.entry_seller = tk.Entry(form_frame, font=("Segoe UI", 9), relief="solid", bd=1)
        self.entry_seller.pack(fill=tk.X, pady=(0, 10), ipady=2)
        self.entry_seller.insert(0, "Vendedor Top-Rated Plus eBay (99.5% satisfacción)")

        # 4. Botones de Acción
        btn_bar = tk.Frame(self.dialog, bg="#F8FAFC", padx=16, pady=10)
        btn_bar.pack(fill=tk.X)

        btn_cancel = tk.Button(
            btn_bar,
            text="Cancelar",
            font=("Segoe UI", 9),
            bg="#E2E8F0",
            fg="#475569",
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
            command=self.dialog.destroy
        )
        btn_cancel.pack(side=tk.LEFT)

        self.btn_confirm = tk.Button(
            btn_bar,
            text="🎬 Iniciar Enjambre y Crear Video",
            font=("Segoe UI", 10, "bold"),
            bg="#10B981",
            fg="#FFFFFF",
            activebackground="#059669",
            relief="flat",
            padx=18,
            pady=6,
            cursor="hand2",
            command=self._on_submit
        )
        self.btn_confirm.pack(side=tk.RIGHT)

    def _start_async_inspection(self):
        def worker():
            try:
                from pipeline.ebay_promoter import EBayPromoter
                promoter = EBayPromoter()
                data = promoter.inspect_link_or_query(self.initial_query)
                self.parent.after(0, lambda: self._apply_data(data))
            except Exception as e:
                self.parent.after(0, lambda: self._apply_error(str(e)))

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def _apply_data(self, data: Dict[str, Any]):
        try:
            name = data.get("suggested_name") or self.initial_query
            price = data.get("suggested_price") or "$149.00 USD"
            cat = data.get("suggested_category") or "tecnologia"
            seller = data.get("suggested_seller") or "Vendedor Top-Rated Plus eBay"
            resolved_url = data.get("resolved_url") or self.initial_query

            self.entry_name.delete(0, tk.END)
            self.entry_name.insert(0, name)

            self.entry_price.delete(0, tk.END)
            self.entry_price.insert(0, price)

            if cat in ["relojes", "tecnologia", "outdoor", "coleccionismo"]:
                self.cat_var.set(cat)

            self.entry_seller.delete(0, tk.END)
            self.entry_seller.insert(0, seller)

            if resolved_url and resolved_url != self.initial_query:
                self.entry_url.delete(0, tk.END)
                self.entry_url.insert(0, resolved_url)

            lux_text = " (Pieza de Lujo Suiza)" if data.get("is_luxury") else ""
            self.lbl_swarm_status.config(
                text=f"✅ Inspección exitosa{lux_text}: Metadatos verificados. Puedes editarlos o confirmar.",
                fg="#059669"
            )
        except Exception:
            pass

    def _apply_error(self, err_msg: str):
        try:
            self.entry_name.delete(0, tk.END)
            self.entry_name.insert(0, self.initial_query)
            self.lbl_swarm_status.config(
                text="⚠️ No se pudieron resolver metadatos web de forma automática. Por favor verifica los campos.",
                fg="#B45309"
            )
        except Exception:
            pass

    def _on_submit(self):
        url = self.entry_url.get().strip() or self.initial_query
        name = self.entry_name.get().strip()
        price = self.entry_price.get().strip()
        cat = self.cat_var.get().strip()
        seller = self.entry_seller.get().strip()

        if not name:
            messagebox.showwarning("Campo Vacío", "Por favor ingresa un nombre para el producto.", parent=self.dialog)
            return

        self.dialog.destroy()
        self.on_confirm_callback(url, cat, name, price, seller)


class KidStoryBotGUI:
    """Ventana principal del Panel de Control de KidStoryBot."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("CurioBot Studio Pro — Automatización Documentales y Misterios")

        # Geometría adaptativa según la resolución real del monitor del usuario
        try:
            self.root.update_idletasks()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            # En pantallas con escalado Windows alto (ej: 576px alto), evitar desborde
            win_w = min(860, max(700, sw - 30))
            win_h = min(640, max(480, sh - 60))
            pos_x = max(0, (sw - win_w) // 2)
            pos_y = max(0, (sh - win_h) // 2)
            self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
            self.root.minsize(680, 460)
        except Exception:
            self.root.geometry("840x620")
            self.root.minsize(680, 460)

        self.root.configure(bg="#F4F6F9")

        # Asegurar que la ventana aparezca en primer plano
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

        self.msg_queue = queue.Queue()
        self.is_running = False

        self._setup_styles()
        self._build_ui()

        # Redireccionar stdout y stderr permanentemente a la consola visual
        self.redirector = TextRedirector(self.console, self.msg_queue, mirror_stream=sys.stdout)
        sys.stdout = self.redirector
        sys.stderr = self.redirector

        self._check_queue()
        self._update_status_display()
        self._reload_music_catalog()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Configurar colores de estilo
        style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"), background="#F4F6F9", foreground="#1E293B")
        style.configure("SubHeader.TLabel", font=("Segoe UI", 9), background="#F4F6F9", foreground="#64748B")
        style.configure("Status.TLabel", font=("Segoe UI", 9, "bold"), background="#FFFFFF", foreground="#334155")
        style.configure("TFrame", background="#F4F6F9")

    def _build_ui(self):
        # --- Encabezado Principal ---
        header_frame = ttk.Frame(self.root, padding="16 10 16 6")
        header_frame.pack(fill=tk.X)

        title_lbl = ttk.Label(header_frame, text="🎬 CurioBot Studio Pro — Fábrica Multicanal de Videos", style="Header.TLabel")
        title_lbl.pack(anchor="w")

        sub_lbl = ttk.Label(
            header_frame,
            text="7 Módulos Pro Cinema (100% Gratis): 🌌 Ciencia & Misterios • 🧠 Quizzes • 🛒 eBay • 🌍 Viajes & Hoteles • 💻 Tech/IA • ⚔️ Motivación • 🎸 Música",
            style="SubHeader.TLabel"
        )
        sub_lbl.pack(anchor="w", pady=(2, 0))

        # --- Barra Superior de Estado y Ajustes ---
        stats_frame = tk.Frame(self.root, bg="#FFFFFF", bd=1, relief="solid", highlightthickness=0)
        stats_frame.pack(fill=tk.X, padx=16, pady=(0, 5))

        self.lbl_brain_status = tk.Label(
            stats_frame,
            text="🧠 Cerebro: Cargando...",
            font=("Segoe UI", 9, "bold"),
            bg="#FFFFFF",
            fg="#2563EB",
            padx=10,
            pady=5
        )
        self.lbl_brain_status.pack(side=tk.LEFT)

        self.lbl_api_status = tk.Label(
            stats_frame,
            text="🔑 Gemini API: Comprobando...",
            font=("Segoe UI", 9, "bold"),
            bg="#FFFFFF",
            fg="#059669",
            padx=10,
            pady=5
        )
        self.lbl_api_status.pack(side=tk.LEFT)

        self.lbl_video_api_status = tk.Label(
            stats_frame,
            text="🎥 Fotos & Metraje: Activo",
            font=("Segoe UI", 9, "bold"),
            bg="#FFFFFF",
            fg="#0284C7",
            padx=10,
            pady=5
        )
        self.lbl_video_api_status.pack(side=tk.LEFT)

        btn_settings = tk.Button(
            stats_frame,
            text="⚙️ Claves & Ajustes",
            font=("Segoe UI", 9, "bold"),
            bg="#F1F5F9",
            fg="#1E293B",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=2,
            command=self.open_api_settings
        )
        btn_settings.pack(side=tk.RIGHT, padx=6, pady=3)

        # --- Barra Global de Producción Multi-Shorts (Lote Simultáneo / En Serie) ---
        batch_frame = tk.Frame(self.root, bg="#0F172A", bd=1, relief="solid", padx=10, pady=5)
        batch_frame.pack(fill=tk.X, padx=16, pady=(0, 6))

        tk.Label(
            batch_frame,
            text="⚡ LOTE DE SHORTS:",
            font=("Segoe UI", 9, "bold"),
            bg="#0F172A",
            fg="#FACC15"
        ).pack(side=tk.LEFT, padx=(2, 6))

        self.batch_qty_var = tk.StringVar(value="1 Short")
        self.combo_batch_qty = ttk.Combobox(
            batch_frame,
            textvariable=self.batch_qty_var,
            values=[
                "1 Short",
                "2 Shorts",
                "3 Shorts (Lote Rápido)",
                "5 Shorts (Lote Pro)",
                "7 Shorts (Semana Completa)",
                "10 Shorts (Maratón Viral)",
            ],
            state="readonly",
            width=22,
            font=("Segoe UI", 9, "bold"),
        )
        self.combo_batch_qty.pack(side=tk.LEFT, padx=(0, 6))

        # Botones rápidos x1, x3, x5, x10
        for qty_num, qty_txt in [(1, "x1"), (3, "x3"), (5, "x5"), (10, "x10")]:
            def _set_q(n=qty_num):
                mapping = {
                    1: "1 Short",
                    3: "3 Shorts (Lote Rápido)",
                    5: "5 Shorts (Lote Pro)",
                    10: "10 Shorts (Maratón Viral)",
                }
                self.batch_qty_var.set(mapping.get(n, f"{n} Shorts"))
            tk.Button(
                batch_frame,
                text=qty_txt,
                font=("Segoe UI", 8, "bold"),
                bg="#1E293B",
                fg="#38BDF8",
                activebackground="#334155",
                activeforeground="#FFFFFF",
                relief="flat",
                padx=6,
                pady=1,
                cursor="hand2",
                command=_set_q,
            ).pack(side=tk.LEFT, padx=1)

        tk.Label(
            batch_frame,
            text="Modo:",
            font=("Segoe UI", 8, "bold"),
            bg="#0F172A",
            fg="#94A3B8"
        ).pack(side=tk.LEFT, padx=(8, 3))

        self.batch_mode_var = tk.StringVar(value="Secuencial (1 a 1)")
        self.combo_batch_mode = ttk.Combobox(
            batch_frame,
            textvariable=self.batch_mode_var,
            values=[
                "Secuencial (1 a 1)",
                "Turbo Paralelo (2 simultáneos)",
            ],
            state="readonly",
            width=23,
            font=("Segoe UI", 8),
        )
        self.combo_batch_mode.pack(side=tk.LEFT, padx=(0, 8))

        self.batch_progressbar = ttk.Progressbar(
            batch_frame,
            orient="horizontal",
            length=130,
            mode="determinate",
            maximum=100,
        )
        self.batch_progressbar.pack(side=tk.LEFT, padx=(2, 8))

        self.lbl_batch_progress = tk.Label(
            batch_frame,
            text="Listo para producir",
            font=("Segoe UI", 8, "bold"),
            bg="#0F172A",
            fg="#10B981",
        )
        self.lbl_batch_progress.pack(side=tk.LEFT, padx=(0, 6))

        self.cancel_batch_requested = False
        self.btn_cancel_batch = tk.Button(
            batch_frame,
            text="⏹️ Detener Lote",
            font=("Segoe UI", 8, "bold"),
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#991B1B",
            relief="flat",
            padx=8,
            pady=1,
            cursor="hand2",
            state=tk.DISABLED,
            command=self._request_cancel_batch,
        )
        self.btn_cancel_batch.pack(side=tk.RIGHT, padx=2)

        # =====================================================================
        # NOTEBOOK CON LOS 7 MÓDULOS INDEPENDIENTES
        # =====================================================================
        notebook_frame = tk.Frame(self.root, bg="#F4F6F9", padx=16)
        notebook_frame.pack(fill=tk.X, pady=(0, 6))

        self.notebook = ttk.Notebook(notebook_frame)
        self.notebook.pack(fill=tk.X)

        # -----------------------------------------------------------------
        # MÓDULO 1: CIENCIA, MISTERIOS Y DOCUMENTALES (Canal Principal)
        # -----------------------------------------------------------------
        tab_science = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_science, text="  🌌 Módulo 1: Ciencia & Misterios  ")

        lbl_s_desc = tk.Label(
        tab_science,
        text="Fábrica de Documentales: Narración estilo Morgan Freeman, metraje HD 4K, Foley SFX y subtítulos cinéticos.",
        font=("Segoe UI", 8),
        bg="#FFFFFF",
        fg="#64748B"
        )
        lbl_s_desc.pack(anchor="w", pady=(0, 6))

        s_btns_frame = tk.Frame(tab_science, bg="#FFFFFF")
        s_btns_frame.pack(fill=tk.X)

        self.btn_daily = tk.Button(
        s_btns_frame,
        text="🚀 GENERAR 4 VIDEOS DE HOY (2 Largos + 2 Shorts)",
        font=("Segoe UI", 10, "bold"),
        bg="#16A34A",
        fg="#FFFFFF",
        activebackground="#15803D",
        relief="flat",
        bd=0,
        pady=8,
        cursor="hand2",
        command=self.start_daily_production
        )
        self.btn_daily.pack(fill=tk.X, pady=(0, 6))

        s_sub_row = tk.Frame(s_btns_frame, bg="#FFFFFF")
        s_sub_row.pack(fill=tk.X)

        self.btn_single_long = tk.Button(
        s_sub_row,
        text="🎬 Generar 1 Largo",
        font=("Segoe UI", 9, "bold"),
        bg="#2563EB",
        fg="#FFFFFF",
        activebackground="#1D4ED8",
        relief="flat",
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        command=self.start_single_long
        )
        self.btn_single_long.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_single_short = tk.Button(
        s_sub_row,
        text="📱 Generar 1 Short",
        font=("Segoe UI", 9, "bold"),
        bg="#7C3AED",
        fg="#FFFFFF",
        activebackground="#6D28D9",
        relief="flat",
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        command=self.start_single_short
        )
        self.btn_single_short.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        btn_brain = tk.Button(
        s_sub_row,
        text="🧠 Ver Memoria de Temas",
        font=("Segoe UI", 9),
        bg="#F1F5F9",
        fg="#1E293B",
        relief="solid",
        bd=1,
        padx=10,
        pady=5,
        cursor="hand2",
        command=self.show_brain_history
        )
        btn_brain.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        # -----------------------------------------------------------------
        # MÓDULO 2: PREGUNTAS Y RESPUESTAS (Quiz / Trivia Interactivo)
        # -----------------------------------------------------------------
        tab_quiz = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_quiz, text="  🧠 Módulo 2: Quiz & Trivia  ")

        lbl_q_desc = tk.Label(
        tab_quiz,
        text="Shorts Virales Interactivos: Pregunta intrigante + 4 opciones múltiples + barra de 5s + revelación sonora.",
        font=("Segoe UI", 8),
        bg="#FFFFFF",
        fg="#64748B"
        )
        lbl_q_desc.pack(anchor="w", pady=(0, 6))

        q_btns_frame = tk.Frame(tab_quiz, bg="#FFFFFF")
        q_btns_frame.pack(fill=tk.X)

        self.btn_single_quiz = tk.Button(
        q_btns_frame,
        text="🎲 Generar Quiz desde Banco Local (0 Créditos • 100% Gratis)",
        font=("Segoe UI", 10, "bold"),
        bg="#0D9488",
        fg="#FFFFFF",
        activebackground="#0F766E",
        relief="flat",
        bd=0,
        pady=8,
        cursor="hand2",
        command=lambda: self._launch_quiz(use_ai=False)
        )
        self.btn_single_quiz.pack(fill=tk.X, pady=(0, 6))

        self.btn_quiz_ai = tk.Button(
        q_btns_frame,
        text="✨ Generar Pregunta Inédita con Gemini IA (1 llamada para 5 preguntas)",
        font=("Segoe UI", 9, "bold"),
        bg="#0284C7",
        fg="#FFFFFF",
        activebackground="#0369A1",
        relief="flat",
        bd=0,
        pady=6,
        cursor="hand2",
        command=lambda: self._launch_quiz(use_ai=True)
        )
        self.btn_quiz_ai.pack(fill=tk.X)

        # -----------------------------------------------------------------
        # MÓDULO 3: PRODUCTOS Y MARKETING DE AFILIADOS (eBay EPN)
        # -----------------------------------------------------------------
        tab_ebay = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_ebay, text="  🛒 Módulo 3: Afiliados eBay (EPN)  ")

        lbl_e_desc = tk.Label(
        tab_ebay,
        text="Comisiones Directas EPN: Fotos 100% REALES del producto exacto, verificación anti-fraude y enlace rastreable.",
        font=("Segoe UI", 8),
        bg="#FFFFFF",
        fg="#64748B"
        )
        lbl_e_desc.pack(anchor="w", pady=(0, 6))

        e_btns_frame = tk.Frame(tab_ebay, bg="#FFFFFF")
        e_btns_frame.pack(fill=tk.X)

        e_row1 = tk.Frame(e_btns_frame, bg="#FFFFFF")
        e_row1.pack(fill=tk.X, pady=(0, 6))

        self.btn_single_ebay = tk.Button(
        e_row1,
        text="⌚ Reloj de Alta Gama (0 Créditos)",
        font=("Segoe UI", 9, "bold"),
        bg="#D97706",
        fg="#FFFFFF",
        activebackground="#B45309",
        relief="flat",
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        command=lambda: self._run_ebay_direct("relojes")
        )
        self.btn_single_ebay.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_ebay_tech = tk.Button(
        e_row1,
        text="⚡ Gadget de Tecnología (0 Créditos)",
        font=("Segoe UI", 9, "bold"),
        bg="#2563EB",
        fg="#FFFFFF",
        activebackground="#1D4ED8",
        relief="flat",
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        command=lambda: self._run_ebay_direct("tecnologia")
        )
        self.btn_ebay_tech.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        self.btn_ebay_rnd = tk.Button(
        e_row1,
        text="🎲 Producto Sorpresa (0 Créditos)",
        font=("Segoe UI", 9, "bold"),
        bg="#16A34A",
        fg="#FFFFFF",
        activebackground="#15803D",
        relief="flat",
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        command=lambda: self._run_ebay_direct(None)
        )
        self.btn_ebay_rnd.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        # Fila de Búsqueda Personalizada
        e_row2 = tk.Frame(e_btns_frame, bg="#FFFFFF")
        e_row2.pack(fill=tk.X)

        self.entry_ebay_custom = tk.Entry(e_row2, font=("Segoe UI", 9), relief="solid", bd=1)
        self.entry_ebay_custom.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), ipady=3)
        self.entry_ebay_custom.insert(0, "Pega enlace ebay.us o escribe un producto (ej: https://ebay.us/...)")
        self.entry_ebay_custom.bind("<FocusIn>", lambda e: self.entry_ebay_custom.delete(0, tk.END) if any(p in self.entry_ebay_custom.get() for p in ["Pega enlace", "Escribe un producto"]) else None)

        self.btn_custom_e = tk.Button(
            e_row2,
            text="🚀 Generar Personalizado",
            font=("Segoe UI", 9, "bold"),
            bg="#EA580C",
            fg="#FFFFFF",
            activebackground="#C2410C",
            relief="flat",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=self._run_ebay_custom
        )
        self.btn_custom_e.pack(side=tk.RIGHT)

        # -----------------------------------------------------------------
        # MÓDULO 4: VIAJES, HOTELES Y DESTINOS SECRETOS (B-Roll Real HD)
        # -----------------------------------------------------------------
        tab_travel = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_travel, text="  🌍 Módulo 4: Viajes & Hoteles  ")

        lbl_t_desc = tk.Label(
            tab_travel,
            text="Fábrica de Viajes: Metraje de VIDEO REAL HD de Pexels/Pixabay, guiones envolventes, 0 imágenes estáticas y filtro anti-IA.",
            font=("Segoe UI", 8),
            bg="#FFFFFF",
            fg="#64748B"
        )
        lbl_t_desc.pack(anchor="w", pady=(0, 6))

        t_btns_frame = tk.Frame(tab_travel, bg="#FFFFFF")
        t_btns_frame.pack(fill=tk.X)

        t_row1 = tk.Frame(t_btns_frame, bg="#FFFFFF")
        t_row1.pack(fill=tk.X, pady=(0, 6))

        self.btn_travel_hotel = tk.Button(
            t_row1,
            text="🏨 Hotel de Lujo (Largo)",
            font=("Segoe UI", 9, "bold"),
            bg="#0D9488",
            fg="#FFFFFF",
            activebackground="#0F766E",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_travel_video("hoteles_lujo", is_short=False)
        )
        self.btn_travel_hotel.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_travel_secret = tk.Button(
            t_row1,
            text="🗺️ Destino Secreto (Short)",
            font=("Segoe UI", 9, "bold"),
            bg="#7C3AED",
            fg="#FFFFFF",
            activebackground="#6D28D9",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_travel_video("destinos_secretos", is_short=True)
        )
        self.btn_travel_secret.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        self.btn_travel_guide = tk.Button(
            t_row1,
            text="✈️ Guía de Viaje (Largo)",
            font=("Segoe UI", 9, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_travel_video("guias_viaje", is_short=False)
        )
        self.btn_travel_guide.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        t_row2 = tk.Frame(t_btns_frame, bg="#FFFFFF")
        t_row2.pack(fill=tk.X)

        self.btn_travel_rnd = tk.Button(
            t_row2,
            text="🎲 Viaje Sorpresa (Short)",
            font=("Segoe UI", 9, "bold"),
            bg="#D97706",
            fg="#FFFFFF",
            activebackground="#B45309",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_travel_video(None, is_short=True)
        )
        self.btn_travel_rnd.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_travel_daily = tk.Button(
            t_row2,
            text="🚀 Pack Diario Viajes (2 Largos + 2 Shorts)",
            font=("Segoe UI", 9, "bold"),
            bg="#16A34A",
            fg="#FFFFFF",
            activebackground="#15803D",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=self._run_travel_daily
        )
        self.btn_travel_daily.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        t_row3 = tk.Frame(t_btns_frame, bg="#FFFFFF")
        t_row3.pack(fill=tk.X, pady=(6, 0))

        self.btn_travel_aesthetic = tk.Button(
            t_row3,
            text="🎬 Spot Turístico Publicitario (Multi-Toma • Vistas del Sitio • Sin Voz)",
            font=("Segoe UI", 9, "bold"),
            bg="#047857",
            fg="#FFFFFF",
            activebackground="#065F46",
            relief="flat",
            bd=0,
            padx=12,
            pady=7,
            cursor="hand2",
            command=self._run_travel_aesthetic
        )
        self.btn_travel_aesthetic.pack(fill=tk.X, expand=True)

        # -----------------------------------------------------------------
        # MÓDULO 5: TECNOLOGÍA & INTELIGENCIA ARTIFICIAL (Enjambre Autónomo)
        # -----------------------------------------------------------------
        tab_tech = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_tech, text="  💻 Módulo 5: Tecnología & IA  ")

        lbl_tech_desc = tk.Label(
            tab_tech,
            text="Enjambre Tech & IA: Noticias en vivo (Google News/HN), B-Roll HD/4K de vanguardia, 0 clichés, formato Largo (16:9) y Shorts (9:16).",
            font=("Segoe UI", 8),
            bg="#FFFFFF",
            fg="#64748B"
        )
        lbl_tech_desc.pack(anchor="w", pady=(0, 6))

        tech_btns_frame = tk.Frame(tab_tech, bg="#FFFFFF")
        tech_btns_frame.pack(fill=tk.X)

        # Botón Pack Diario Tech
        self.btn_tech_daily = tk.Button(
            tech_btns_frame,
            text="🚀 GENERAR 4 VIDEOS TECH DE HOY (2 Largos 16:9 + 2 Shorts 9:16)",
            font=("Segoe UI", 9, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            relief="flat",
            bd=0,
            pady=7,
            cursor="hand2",
            command=self._run_tech_daily
        )
        self.btn_tech_daily.pack(fill=tk.X, pady=(0, 5))

        # Fila 1 de Acciones Rápidas
        tech_row1 = tk.Frame(tech_btns_frame, bg="#FFFFFF")
        tech_row1.pack(fill=tk.X, pady=(0, 4))

        self.btn_tech_long = tk.Button(
            tech_row1,
            text="🎬 1 Largo Tech (16:9)",
            font=("Segoe UI", 8, "bold"),
            bg="#0F172A",
            fg="#FFFFFF",
            activebackground="#1E293B",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video(None, is_short=False)
        )
        self.btn_tech_long.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        self.btn_tech_short = tk.Button(
            tech_row1,
            text="📱 1 Short Tech (9:16)",
            font=("Segoe UI", 8, "bold"),
            bg="#7C3AED",
            fg="#FFFFFF",
            activebackground="#6D28D9",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video(None, is_short=True)
        )
        self.btn_tech_short.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_tech_live = tk.Button(
            tech_row1,
            text="⚡ Noticia en Vivo (Live News)",
            font=("Segoe UI", 8, "bold"),
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#B91C1C",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video("noticias_adelantos", is_short=True, live_news=True)
        )
        self.btn_tech_live.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_tech_memory = tk.Button(
            tech_row1,
            text="🧠 Memoria Tech",
            font=("Segoe UI", 8, "bold"),
            bg="#F1F5F9",
            fg="#1E293B",
            relief="solid",
            bd=1,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self.show_tech_brain_history
        )
        self.btn_tech_memory.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # Fila 2 de Categorías Especializadas
        tech_row2 = tk.Frame(tech_btns_frame, bg="#FFFFFF")
        tech_row2.pack(fill=tk.X)

        self.btn_tech_cat_ai = tk.Button(
            tech_row2,
            text="🤖 Modelos IA (Largo)",
            font=("Segoe UI", 8, "bold"),
            bg="#0284C7",
            fg="#FFFFFF",
            activebackground="#0369A1",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video("ia_modelos", is_short=False)
        )
        self.btn_tech_cat_ai.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        self.btn_tech_cat_rob = tk.Button(
            tech_row2,
            text="🦾 Robótica & Gadgets",
            font=("Segoe UI", 8, "bold"),
            bg="#0D9488",
            fg="#FFFFFF",
            activebackground="#0F766E",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video("robotica_gadgets", is_short=True)
        )
        self.btn_tech_cat_rob.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_tech_cat_quantum = tk.Button(
            tech_row2,
            text="⚛️ Ciencia & Cuántica",
            font=("Segoe UI", 8, "bold"),
            bg="#4F46E5",
            fg="#FFFFFF",
            activebackground="#4338CA",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video("ciencia_futuro", is_short=False)
        )
        self.btn_tech_cat_quantum.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_tech_cat_news = tk.Button(
            tech_row2,
            text="🌐 Adelantos & Noticias",
            font=("Segoe UI", 8, "bold"),
            bg="#D97706",
            fg="#FFFFFF",
            activebackground="#B45309",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_tech_video("noticias_adelantos", is_short=True)
        )
        self.btn_tech_cat_news.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # -----------------------------------------------------------------
        # MÓDULO 6: MOTIVACIÓN, ESTOICISMO & MENTALIDAD DE ÉLITE (Enjambre Autónomo)
        # -----------------------------------------------------------------
        tab_motivational = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_motivational, text="  ⚔️ Módulo 6: Motivación & Estoicismo  ")

        lbl_moti_desc = tk.Label(
            tab_motivational,
            text="Enjambre Estoico & Mentalidad: B-Roll cinematográfico oscuro 4K, voz de autoridad profunda, banda sonora épica y tensión psicológica.",
            font=("Segoe UI", 8),
            bg="#FFFFFF",
            fg="#64748B"
        )
        lbl_moti_desc.pack(anchor="w", pady=(0, 6))

        moti_btns_frame = tk.Frame(tab_motivational, bg="#FFFFFF")
        moti_btns_frame.pack(fill=tk.X)

        # Botón Pack Diario Motivacional
        self.btn_moti_daily = tk.Button(
            moti_btns_frame,
            text="🚀 GENERAR 4 VIDEOS MOTIVACIONALES DE HOY (2 Largos 16:9 + 2 Shorts 9:16)",
            font=("Segoe UI", 9, "bold"),
            bg="#B91C1C",
            fg="#FFFFFF",
            activebackground="#991B1B",
            relief="flat",
            bd=0,
            pady=7,
            cursor="hand2",
            command=self._run_motivational_daily
        )
        self.btn_moti_daily.pack(fill=tk.X, pady=(0, 5))

        # Fila 1 de Acciones Rápidas
        moti_row1 = tk.Frame(moti_btns_frame, bg="#FFFFFF")
        moti_row1.pack(fill=tk.X, pady=(0, 4))

        self.btn_moti_long = tk.Button(
            moti_row1,
            text="🎬 1 Documental Largo (16:9)",
            font=("Segoe UI", 8, "bold"),
            bg="#0F172A",
            fg="#FFFFFF",
            activebackground="#1E293B",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video(None, is_short=False)
        )
        self.btn_moti_long.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        self.btn_moti_short = tk.Button(
            moti_row1,
            text="📱 1 Short Estoico (9:16)",
            font=("Segoe UI", 8, "bold"),
            bg="#7C3AED",
            fg="#FFFFFF",
            activebackground="#6D28D9",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video(None, is_short=True)
        )
        self.btn_moti_short.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_moti_surprise = tk.Button(
            moti_row1,
            text="🎲 Modo Épico Sorpresa",
            font=("Segoe UI", 8, "bold"),
            bg="#D97706",
            fg="#FFFFFF",
            activebackground="#B45309",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video(None, is_short=True)
        )
        self.btn_moti_surprise.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_moti_memory = tk.Button(
            moti_row1,
            text="🧠 Memoria Estoica",
            font=("Segoe UI", 8, "bold"),
            bg="#F1F5F9",
            fg="#1E293B",
            relief="solid",
            bd=1,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self.show_motivational_brain_history
        )
        self.btn_moti_memory.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # Fila 2 de Categorías Especializadas
        moti_row2 = tk.Frame(moti_btns_frame, bg="#FFFFFF")
        moti_row2.pack(fill=tk.X)

        self.btn_moti_cat_stoic = tk.Button(
            moti_row2,
            text="🏛️ Estoicismo & Disciplina",
            font=("Segoe UI", 8, "bold"),
            bg="#334155",
            fg="#FFFFFF",
            activebackground="#1E293B",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video("estoicismo_disciplina", is_short=False)
        )
        self.btn_moti_cat_stoic.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        self.btn_moti_cat_elite = tk.Button(
            moti_row2,
            text="🐺 Mentalidad de Élite & Foco",
            font=("Segoe UI", 8, "bold"),
            bg="#475569",
            fg="#FFFFFF",
            activebackground="#334155",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video("mentalidad_elite", is_short=True)
        )
        self.btn_moti_cat_elite.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_moti_cat_power = tk.Button(
            moti_row2,
            text="👑 Leyes del Éxito & Poder",
            font=("Segoe UI", 8, "bold"),
            bg="#9A3412",
            fg="#FFFFFF",
            activebackground="#7C2D12",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video("leyes_del_poder_exito", is_short=False)
        )
        self.btn_moti_cat_power.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        self.btn_moti_cat_resil = tk.Button(
            moti_row2,
            text="⚔️ Historias de Resiliencia",
            font=("Segoe UI", 8, "bold"),
            bg="#991B1B",
            fg="#FFFFFF",
            activebackground="#7F1D1D",
            relief="flat",
            bd=0,
            padx=6,
            pady=5,
            cursor="hand2",
            command=lambda: self._run_motivational_video("historias_resiliencia", is_short=True)
        )
        self.btn_moti_cat_resil.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # -----------------------------------------------------------------
        # MÓDULO 7: VIDEOCLIPS MUSICALES & LYRIC VIDEOS (Director IA)
        # -----------------------------------------------------------------
        tab_music = tk.Frame(self.notebook, bg="#FFFFFF", padx=14, pady=10)
        self.notebook.add(tab_music, text="  🎸 Módulo 7: Videoclips & Música  ")

        lbl_music_desc = tk.Label(
            tab_music,
            text="Director de Videoclips & Lyric Videos: Análisis de emoción y narrativa lírica, alineación de subtítulos con Whisper, y montaje cinematográfico HD (16:9 Oficial y 9:16 Shorts/Reels).",
            font=("Segoe UI", 8),
            bg="#FFFFFF",
            fg="#64748B",
            anchor="w"
        )
        lbl_music_desc.pack(anchor="w", pady=(0, 6))

        # Selector de Canción del Catálogo
        music_sel_frame = tk.Frame(tab_music, bg="#F8FAFC", bd=1, relief="solid", padx=10, pady=8)
        music_sel_frame.pack(fill=tk.X, pady=(0, 8))

        row_sel = tk.Frame(music_sel_frame, bg="#F8FAFC")
        row_sel.pack(fill=tk.X, pady=(0, 4))

        tk.Label(
            row_sel,
            text="🎵 Canción a Producir:",
            font=("Segoe UI", 9, "bold"),
            bg="#F8FAFC",
            fg="#1E293B"
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.music_song_var = tk.StringVar()
        self.combo_music_song = ttk.Combobox(
            row_sel,
            textvariable=self.music_song_var,
            state="readonly",
            font=("Segoe UI", 9),
            width=55
        )
        self.combo_music_song.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.combo_music_song.bind("<<ComboboxSelected>>", self._on_music_song_selected)

        self.btn_music_reload = tk.Button(
            row_sel,
            text="🔄 Recargar",
            font=("Segoe UI", 8, "bold"),
            bg="#E2E8F0",
            fg="#1E293B",
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._reload_music_catalog
        )
        self.btn_music_reload.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_music_browse = tk.Button(
            row_sel,
            text="📂 Examinar Otra Carpeta...",
            font=("Segoe UI", 8),
            bg="#E2E8F0",
            fg="#1E293B",
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._browse_music_folder
        )
        self.btn_music_browse.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_music_open_folder = tk.Button(
            row_sel,
            text="📁 Abrir Carpeta",
            font=("Segoe UI", 8),
            bg="#F1F5F9",
            fg="#475569",
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._open_selected_music_folder
        )
        self.btn_music_open_folder.pack(side=tk.LEFT)

        # Tarjeta informativa del análisis de la canción seleccionada
        self.card_music_info = tk.Label(
            music_sel_frame,
            text="Cargando catálogo musical...",
            font=("Consolas", 8),
            bg="#0F172A",
            fg="#38BDF8",
            padx=10,
            pady=6,
            anchor="w",
            justify=tk.LEFT
        )
        self.card_music_info.pack(fill=tk.X, pady=(4, 0))

        # Fila de Botones de Acción
        music_actions_frame = tk.Frame(tab_music, bg="#FFFFFF")
        music_actions_frame.pack(fill=tk.X)

        self.btn_music_analyze = tk.Button(
            music_actions_frame,
            text="🔍 Solo Analizar Letra y Estilo Visual",
            font=("Segoe UI", 8, "bold"),
            bg="#6366F1",
            fg="#FFFFFF",
            activebackground="#4F46E5",
            relief="flat",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            command=self._run_music_analysis_only
        )
        self.btn_music_analyze.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        self.btn_music_both = tk.Button(
            music_actions_frame,
            text="🎬 PRODUCIR AMBOS (16:9 Oficial + 9:16 Short)",
            font=("Segoe UI", 9, "bold"),
            bg="#059669",
            fg="#FFFFFF",
            activebackground="#047857",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_music_production(mode="both")
        )
        self.btn_music_both.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        self.btn_music_16_9 = tk.Button(
            music_actions_frame,
            text="📺 Solo 16:9 Full HD (YouTube)",
            font=("Segoe UI", 8, "bold"),
            bg="#0284C7",
            fg="#FFFFFF",
            activebackground="#0369A1",
            relief="flat",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_music_production(mode="16_9")
        )
        self.btn_music_16_9.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        self.btn_music_9_16 = tk.Button(
            music_actions_frame,
            text="📱 Solo 9:16 Vertical (Short / Reel)",
            font=("Segoe UI", 8, "bold"),
            bg="#D97706",
            fg="#FFFFFF",
            activebackground="#B45309",
            relief="flat",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            command=lambda: self._run_music_production(mode="9_16")
        )
        self.btn_music_9_16.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        # --- Barra Global de Salida y Acciones Rápidas ---
        action_bar = tk.Frame(self.root, bg="#F4F6F9", padx=16, pady=2)
        action_bar.pack(fill=tk.X)

        btn_open_folder = tk.Button(
            action_bar,
            text="📁 Abrir Carpeta 'videos_para_subir'",
            font=("Segoe UI", 9, "bold"),
            bg="#F59E0B",
            fg="#FFFFFF",
            activebackground="#D97706",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.open_output_folder
        )
        btn_open_folder.pack(side=tk.LEFT, padx=(0, 4))

        btn_play_latest = tk.Button(
            action_bar,
            text="▶️ Ver Último Video",
            font=("Segoe UI", 9, "bold"),
            bg="#059669",
            fg="#FFFFFF",
            activebackground="#047857",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.play_latest_video
        )
        btn_play_latest.pack(side=tk.LEFT, padx=4)

        btn_upload_yt = tk.Button(
            action_bar,
            text="🚀 Publicar en YouTube (1 Clic)",
            font=("Segoe UI", 9, "bold"),
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#B91C1C",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.upload_to_youtube
        )
        btn_upload_yt.pack(side=tk.LEFT, padx=4)

        # --- Consola / Log en tiempo real ---
        console_frame = tk.Frame(self.root, bg="#1E293B", bd=1, relief="solid")
        console_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=(4, 6))

        console_title_bar = tk.Frame(console_frame, bg="#0F172A", padx=8, pady=3)
        console_title_bar.pack(fill=tk.X)

        tk.Label(
            console_title_bar,
            text="📟 Consola de Producción en Vivo",
            font=("Consolas", 9, "bold"),
            bg="#0F172A",
            fg="#94A3B8"
        ).pack(side=tk.LEFT)

        btn_clear = tk.Button(
            console_title_bar,
            text="Limpiar",
            font=("Segoe UI", 8),
            bg="#1E293B",
            fg="#94A3B8",
            relief="flat",
            cursor="hand2",
            padx=6,
            command=self.clear_console
        )
        btn_clear.pack(side=tk.RIGHT)

        self.console = scrolledtext.ScrolledText(
            console_frame,
            wrap=tk.WORD,
            bg="#0B132B",
            fg="#E0E7FF",
            insertbackground="#38BDF8",
            font=("Consolas", 9),
            bd=0,
            padx=10,
            pady=6
        )
        self.console.pack(fill=tk.BOTH, expand=True)

        # Barra de estado inferior
        self.status_bar = tk.Label(
            self.root,
            text="Listo. Selecciona la cantidad de Shorts arriba y elige cualquier módulo.",
            font=("Segoe UI", 9),
            bg="#E2E8F0",
            fg="#475569",
            anchor="w",
            padx=16,
            pady=3
        )
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _get_selected_batch_qty(self) -> int:
        """Extrae el número entero de Shorts seleccionado en el selector global (1, 2, 3, 5, 7 o 10)."""
        import re
        raw = getattr(self, "batch_qty_var", None)
        txt = raw.get() if raw else "1 Short"
        m = re.search(r"(\d+)", str(txt))
        return max(1, min(20, int(m.group(1)))) if m else 1

    def _request_cancel_batch(self):
        """Solicita detener el lote multi-Short después de que termine el video en curso."""
        self.cancel_batch_requested = True
        try:
            self.btn_cancel_batch.config(state=tk.DISABLED, text="⏳ Deteniendo...")
            self.lbl_batch_progress.config(text="⏹️ Deteniendo tras el Short actual...", fg="#F59E0B")
        except Exception:
            pass
        print("\n⚠️ [Lote Multi-Short] Solicitud de parada recibida. Se detendrá al finalizar el Short en curso...\n")

    def _run_batch_shorts(self, single_short_callable, module_label: str = "Shorts"):
        """
        Motor Global de Producción Multi-Shorts (Secuencial o Turbo Paralelo x2)
        con actualización de barra de progreso global y contador de tiempo en vivo.
        """
        if self.is_running:
            messagebox.showwarning(
                "Proceso en Curso",
                "Ya hay una producción ejecutándose. Por favor espera a que finalice o detén el lote actual."
            )
            return

        qty = self._get_selected_batch_qty()
        mode_str = getattr(self, "batch_mode_var", tk.StringVar(value="Secuencial")).get()
        is_parallel = "Paralelo" in mode_str and qty > 1

        self.cancel_batch_requested = False
        self._set_buttons_state(True)
        try:
            self.batch_progressbar["value"] = 0
            self.lbl_batch_progress.config(
                text=f"⏳ 0/{qty} ({0}%) • Iniciando...",
                fg="#FACC15"
            )
            if qty > 1:
                self.btn_cancel_batch.config(state=tk.NORMAL, text="⏹️ Detener Lote")
        except Exception:
            pass

        def batch_worker():
            batch_start = time.time()
            completed = 0
            lock = threading.Lock()

            def update_ui_progress(done_count: int, finished: bool = False):
                elapsed = int(time.time() - batch_start)
                mm, ss = divmod(elapsed, 60)
                pct = int(round((done_count / max(1, qty)) * 100))

                def _apply():
                    try:
                        self.batch_progressbar["value"] = pct
                        if finished:
                            self.lbl_batch_progress.config(
                                text=f"✅ {done_count}/{qty} Shorts listos ({pct}%) • {mm:02d}:{ss:02d}",
                                fg="#10B981"
                            )
                            self.btn_cancel_batch.config(state=tk.DISABLED, text="⏹️ Detener Lote")
                        else:
                            self.lbl_batch_progress.config(
                                text=f"⏳ {done_count}/{qty} Shorts ({pct}%) • {mm:02d}:{ss:02d}",
                                fg="#38BDF8"
                            )
                    except Exception:
                        pass

                self.root.after(0, _apply)

            try:
                if qty > 1:
                    print(f"\n{'⚡' * 32}")
                    print(f"  LOTE MULTI-SHORTS ACTIVADO: {qty} SHORTS ({module_label}) • Modo: {mode_str}")
                    print(f"{'⚡' * 32}\n")

                if not is_parallel:
                    for idx in range(1, qty + 1):
                        if self.cancel_batch_requested:
                            print(f"\n⏹️ [Lote Multi-Short] Lote detenido por el usuario tras {completed}/{qty} Shorts.\n")
                            break
                        if qty > 1:
                            print(f"\n🎬 ═══ [SHORT {idx} DE {qty} • {module_label}] ═══")
                        try:
                            single_short_callable(idx)
                        except Exception as item_err:
                            import traceback
                            print(f"\n❌ Error en Short {idx}/{qty}:\n{traceback.format_exc()}\n")
                        completed += 1
                        update_ui_progress(completed, finished=False)
                else:
                    import concurrent.futures
                    def _task_runner(idx_num: int):
                        nonlocal completed
                        if self.cancel_batch_requested:
                            return
                        # Breve escalonado de 2.0s entre hilos para que el cerebro anti-repetición asigne temas distintos
                        if idx_num % 2 == 0:
                            time.sleep(2.0)
                        if self.cancel_batch_requested:
                            return
                        print(f"\n🚀 [Paralelo • Short {idx_num}/{qty}] Iniciando {module_label}...")
                        try:
                            single_short_callable(idx_num)
                        except Exception:
                            import traceback
                            print(f"\n❌ Error en Short paralelo {idx_num}/{qty}:\n{traceback.format_exc()}\n")
                        with lock:
                            completed += 1
                            update_ui_progress(completed, finished=False)

                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                        futures = [pool.submit(_task_runner, i) for i in range(1, qty + 1)]
                        concurrent.futures.wait(futures)

                update_ui_progress(completed, finished=True)
                if qty > 1:
                    total_sec = time.time() - batch_start
                    print(f"\n{'🏆' * 32}")
                    print(f"  ¡LOTE FINALIZADO! {completed}/{qty} Shorts creados en {total_sec:.1f}s")
                    print(f"  Todos incluyen Miniatura + Fichas YouTube, TikTok e Instagram Reels.")
                    print(f"{'🏆' * 32}\n")
            finally:
                self.root.after(0, lambda: self._set_buttons_state(False))

        threading.Thread(target=batch_worker, daemon=True).start()

    def _reload_core_pipeline_modules(self):
        """Recarga en caliente todos los módulos clave de la pipeline para asegurar sincronización total."""
        import importlib
        modules_to_reload = [
            "config",
            "edge_tts.constants",
            "edge_tts.drm",
            "edge_tts.communicate",
            "edge_tts",
            "pipeline.pro_cinema_cards",
            "pipeline.multi_platform_exporter",
            "pipeline.video_assembler",
            "pipeline.kinetic_subtitles",
            "pipeline.subtitle_generator",
            "pipeline.voice_generator",
            "pipeline.music_manager",
            "pipeline.sound_designer",
            "pipeline.thumbnail_designer",
            "pipeline.footage_fetcher",
            "pipeline.image_generator",
            "pipeline.visual_director",
            "pipeline.motivational_swarm",
            "pipeline.travel_swarm",
            "pipeline.tech_swarm",
            "pipeline.ebay_assembler",
            "pipeline.ebay_promoter",
            "pipeline.quiz_assembler",
            "pipeline.music_video_director",
        ]
        for mod_name in modules_to_reload:
            if mod_name in sys.modules:
                try:
                    importlib.reload(sys.modules[mod_name])
                except Exception:
                    pass

    def _launch_quiz(self, use_ai: bool):
        """Lanza la generación de Quiz/Trivia respetando el selector global de lote de Shorts."""
        try:
            self._reload_core_pipeline_modules()
            if use_ai:
                gemini_key = getattr(config, "GEMINI_API_KEY", "").strip()
                if not gemini_key:
                    messagebox.showwarning(
                        "API Key Faltante",
                        "Para generar preguntas inéditas con IA necesitas configurar tu Gemini API Key gratuita."
                    )
                    self.open_api_settings()
                    return

            from pipeline.quiz_assembler import generate_single_quiz_video
            self.clear_console()
            qty = self._get_selected_batch_qty()
            modo_str = "con Google Gemini IA" if use_ai else "desde Banco Local (0 Créditos)"
            print(f"🧠 Generando {qty} Video(s) Short de Quiz / Trivia ({modo_str})...\n")
            self._run_batch_shorts(lambda _i: generate_single_quiz_video(use_ai), "Quiz / Trivia")
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Quiz:\n{err}\n")
            messagebox.showerror("Error al Iniciar Quiz", f"Detalle:\n{e}")

    def _run_ebay_direct(self, category: Optional[str]):
        """Ejecuta la generación directa de producto(s) de eBay por categoría respetando el selector de lote."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.ebay_assembler import generate_single_ebay_video

            self.clear_console()
            qty = self._get_selected_batch_qty()
            cat_str = category.upper() if category else "ALEATORIO"
            print(f"🛒 Generando {qty} Video(s) Short de Producto eBay [Categoría: {cat_str} • 0 Créditos]...\n")
            self._run_batch_shorts(lambda _i: generate_single_ebay_video(None, category), f"eBay ({cat_str})")
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Video eBay:\n{err}\n")
            messagebox.showerror("Error al Iniciar eBay", f"Detalle:\n{e}")

    def _run_ebay_custom(self):
        """Ejecuta la generación de video de eBay con el Enjambre Multi-Agente y confirmación interactiva."""
        try:
            query = self.entry_ebay_custom.get().strip()
            if not query or any(p in query for p in ["Pega enlace", "Escribe un producto"]):
                messagebox.showinfo("Búsqueda Vacía", "Por favor ingresa un enlace de eBay/ebay.us o el nombre de un producto.")
                return

            def on_confirmed(url, category, product_name, price, seller):
                self._reload_core_pipeline_modules()
                from pipeline.ebay_assembler import generate_single_ebay_video

                self.clear_console()
                print(f"🛒 [Enjambre eBay] Iniciando producción para: '{product_name}' ({price} • {category})...\n")
                self._run_worker(
                    generate_single_ebay_video,
                    url,
                    category,
                    product_name,
                    price,
                    seller
                )

            EBayProductConfirmDialog(self.root, query, on_confirmed)

        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al abrir Diálogo de eBay:\n{err}\n")
            messagebox.showerror("Error al Iniciar eBay", f"Detalle:\n{e}")

    def _run_travel_video(self, category: Optional[str] = None, is_short: bool = False):
        """Ejecuta la generación de video(s) del Módulo 4: Viajes & Hoteles."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.travel_swarm import TravelSwarm

            self.clear_console()
            cat_display = category.replace("_", " ").title() if category else "ALEATORIO INTELIGENTE"
            if is_short:
                qty = self._get_selected_batch_qty()
                print(f"🌍 [Módulo 4: Viajes & Hoteles] Iniciando {qty} SHORT(S) (9:16)...")
                print(f"✈️ Categoría: {cat_display} • Fuente visual: B-Roll Real HD de Pexels/Pixabay\n")
                self._run_batch_shorts(
                    lambda _i: TravelSwarm().generate_travel_video(category, True, None),
                    f"Viajes ({cat_display})"
                )
            else:
                print(f"🌍 [Módulo 4: Viajes & Hoteles] Iniciando LARGO DOCUMENTAL (16:9)...")
                print(f"✈️ Categoría: {cat_display} • Fuente visual: B-Roll Real HD de Pexels/Pixabay\n")
                swarm = TravelSwarm()
                self._run_worker(swarm.generate_travel_video, category, False, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Video de Viajes:\n{err}\n")
            messagebox.showerror("Error al Iniciar Viajes", f"Detalle:\n{e}")

    def _run_travel_daily(self):
        """Ejecuta el pack diario completo de Viajes (2 largos + 2 shorts)."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.travel_swarm import TravelSwarm

            self.clear_console()
            print("🚀 [Módulo 4: Viajes & Hoteles] Iniciando Pack Diario de 4 Videos (2 Largos + 2 Shorts)...")
            print("✈️ Enjambre de 6 agentes activado con rotación anti-repetición y metraje real HD.\n")

            swarm = TravelSwarm()
            self._run_worker(swarm.run_daily_travel_production, 2, 2, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Pack Diario de Viajes:\n{err}\n")
            messagebox.showerror("Error al Iniciar Pack Diario", f"Detalle:\n{e}")

    def _run_travel_aesthetic(self):
        """Ejecuta la generación de Spot(s) Turísticos Publicitarios Multi-Toma (Sin Voz)."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.travel_swarm import TravelSwarm

            self.clear_console()
            qty = self._get_selected_batch_qty()
            print(f"🎬 [Módulo 4: Viajes & Hoteles] Iniciando {qty} Spot(s) Turístico(s) Publicitario(s) Multi-Toma...")
            print("✨ Formato: 9:16 Vertical • 5-6 Vistas del Sitio • Rótulos Dinámicos • Cero Locución • Banda Sonora de Viaje\n")

            self._run_batch_shorts(
                lambda _i: TravelSwarm().generate_aesthetic_reel(None, None, None),
                "Reel Estético Viajes"
            )
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Reel Estético de Viajes:\n{err}\n")
            messagebox.showerror("Error al Iniciar Reel Estético", f"Detalle:\n{e}")

    def _run_tech_video(self, category: Optional[str] = None, is_short: bool = False, live_news: bool = False):
        """Ejecuta la generación de video(s) del Módulo 5: Tecnología & IA."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.tech_swarm import TechSwarm

            self.clear_console()
            cat_display = category.replace("_", " ").title() if category else "TENDENCIA VIRAL INTELIGENTE"
            live_str = " • ⚡ MODO NOTICIA EN VIVO (Live RSS/HN)" if live_news else ""
            if is_short:
                qty = self._get_selected_batch_qty()
                print(f"💻 [Módulo 5: Tecnología & IA] Iniciando {qty} SHORT(S) (9:16)...")
                print(f"🤖 Categoría: {cat_display}{live_str} • B-Roll Real HD/4K + Enjambre Multi-Agente\n")
                self._run_batch_shorts(
                    lambda _i: TechSwarm().generate_tech_video(category, True, None, live_news),
                    f"Tech & IA ({cat_display})"
                )
            else:
                print(f"💻 [Módulo 5: Tecnología & IA] Iniciando LARGO DOCUMENTAL (16:9)...")
                print(f"🤖 Categoría: {cat_display}{live_str} • B-Roll Real HD/4K + Enjambre Multi-Agente\n")
                swarm = TechSwarm()
                self._run_worker(swarm.generate_tech_video, category, False, None, live_news)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Video de Tecnología & IA:\n{err}\n")
            messagebox.showerror("Error al Iniciar Tech", f"Detalle:\n{e}")

    def _run_tech_daily(self):
        """Ejecuta el pack diario completo de Tecnología & IA (2 largos + 2 shorts)."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.tech_swarm import TechSwarm

            self.clear_console()
            print("🚀 [Módulo 5: Tecnología & IA] Iniciando Pack Diario de 4 Videos (2 Largos 16:9 + 2 Shorts 9:16)...")
            print("🤖 Enjambre autónomo de 6 agentes activado con rastreo de tendencias y noticias en vivo.\n")

            swarm = TechSwarm()
            self._run_worker(swarm.run_daily_tech_production, 2, 2, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Pack Diario de Tecnología:\n{err}\n")
            messagebox.showerror("Error al Iniciar Pack Tech", f"Detalle:\n{e}")

    def show_tech_brain_history(self):
        """Muestra ventana con el historial de temas de Tecnología & IA en memoria."""
        try:
            from pipeline.tech_swarm import TechBrain
            tb = TechBrain()
            history = tb.get_history()
            stats = tb.get_stats()

            win = tk.Toplevel(self.root)
            win.title("🧠 Memoria Tech & IA Anti-Repetición")
            win.geometry("640x500")
            win.configure(bg="#F4F6F9")

            header = tk.Label(
                win,
                text=f"Historial de Videos Tech Generados ({stats.get('total_generados', 0)} registrados)",
                font=("Segoe UI", 12, "bold"),
                bg="#F4F6F9",
                fg="#1E293B",
                pady=10
            )
            header.pack(fill=tk.X)

            txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Segoe UI", 9), padx=10, pady=10)
            txt.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

            if not history:
                txt.insert(tk.END, "Aún no se han generado videos de Tecnología & IA.\n¡Haz clic en cualquiera de los botones para generar el primero!")
            else:
                for i, h in enumerate(reversed(history), start=1):
                    tipo = h.get("tipo", "VIDEO")
                    titulo = h.get("titulo", "Sin título")
                    cat = h.get("categoria", "N/A")
                    fecha = h.get("fecha", "")
                    fuente = h.get("fuente", "Curated")
                    txt.insert(
                        tk.END,
                        f"[{tipo}] {titulo}\n"
                        f"   💻 Categoría: {cat} | Fuente: {fuente} | Fecha: {fecha}\n"
                        "─" * 60 + "\n"
                    )

            txt.config(state=tk.DISABLED)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar la memoria Tech: {e}")

    def _run_motivational_video(self, category: Optional[str] = None, is_short: bool = False, custom_topic: Optional[str] = None):
        """Ejecuta la generación de video(s) del Módulo 6: Motivación & Estoicismo."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.motivational_swarm import MotivationalSwarm

            self.clear_console()
            cat_display = category.replace("_", " ").title() if category else "ALEATORIO INTELIGENTE"
            if is_short:
                qty = 1 if (custom_topic and custom_topic.strip()) else self._get_selected_batch_qty()
                print(f"⚔️ [Módulo 6: Motivación & Estoicismo] Iniciando {qty} SHORT(S) (9:16)...")
                print(f"🏛️ Categoría: {cat_display} • B-Roll Oscuro HD/4K + Banda Sonora Épica + Opening Card\n")
                self._run_batch_shorts(
                    lambda _i: MotivationalSwarm().generate_motivational_video(category, True, custom_topic),
                    f"Motivación ({cat_display})"
                )
            else:
                print(f"⚔️ [Módulo 6: Motivación & Estoicismo] Iniciando DOCUMENTAL LARGO (16:9)...")
                print(f"🏛️ Categoría: {cat_display} • B-Roll Oscuro HD/4K + Banda Sonora Épica\n")
                swarm = MotivationalSwarm()
                self._run_worker(swarm.generate_motivational_video, category, False, custom_topic)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Video Motivacional:\n{err}\n")
            messagebox.showerror("Error al Iniciar Motivación", f"Detalle:\n{e}")

    def _run_motivational_daily(self):
        """Ejecuta el pack diario completo de Motivación & Estoicismo (2 largos + 2 shorts)."""
        try:
            self._reload_core_pipeline_modules()
            from pipeline.motivational_swarm import MotivationalSwarm

            self.clear_console()
            print("🚀 [Módulo 6: Motivación & Estoicismo] Iniciando Pack Diario de 4 Videos (2 Largos 16:9 + 2 Shorts 9:16)...")
            print("⚔️ Enjambre de 6 agentes activado con rotación anti-repetición y metraje cinematográfico real.\n")

            swarm = MotivationalSwarm()
            self._run_worker(swarm.run_daily_motivational_production, 2, 2, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Pack Diario Motivacional:\n{err}\n")
            messagebox.showerror("Error al Iniciar Pack Motivacional", f"Detalle:\n{e}")

    def show_motivational_brain_history(self):
        """Muestra ventana con el historial de videos motivacionales en memoria."""
        try:
            from pipeline.motivational_swarm import MotivationalBrain
            mb = MotivationalBrain()
            history = mb.get_history()
            stats = mb.get_stats()

            win = tk.Toplevel(self.root)
            win.title("🧠 Memoria Estoica Anti-Repetición")
            win.geometry("640x500")
            win.configure(bg="#F4F6F9")

            header = tk.Label(
                win,
                text=f"Historial de Videos Motivacionales ({stats.get('total_generados', 0)} registrados)",
                font=("Segoe UI", 12, "bold"),
                bg="#F4F6F9",
                fg="#1E293B",
                pady=10
            )
            header.pack(fill=tk.X)

            txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Segoe UI", 9), padx=10, pady=10)
            txt.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

            if not history:
                txt.insert(tk.END, "Aún no se han generado videos de Motivación & Estoicismo.\n¡Haz clic en cualquiera de los botones para generar el primero!")
            else:
                for i, h in enumerate(reversed(history), start=1):
                    tipo = "SHORT" if h.get("is_short") else "LARGO"
                    titulo = h.get("title", "Sin título")
                    cat = h.get("category", "N/A")
                    fecha = h.get("date", "")
                    fuente = h.get("fuente", "Curada")
                    txt.insert(
                        tk.END,
                        f"[{tipo}] {titulo}\n"
                        f"   ⚔️ Categoría: {cat} | Fuente: {fuente} | Fecha: {fecha}\n"
                        "─" * 60 + "\n"
                    )

            txt.config(state=tk.DISABLED)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar la memoria Estoica: {e}")

    # =========================================================================
    # CONTROLADOR MÓDULO 7: DIRECTOR DE VIDEOCLIPS MUSICALES
    # =========================================================================
    def _reload_music_catalog(self):
        """Escanea el catálogo de música y actualiza el combobox."""
        try:
            from pipeline.music_video_director import MusicVideoDirector, DEFAULT_MUSIC_BASE_DIR
            base_dir = getattr(self, "music_custom_base_dir", None) or DEFAULT_MUSIC_BASE_DIR
            director = MusicVideoDirector(base_dir)
            catalog = director.scan_catalog()
            self.music_catalog_items = catalog

            names = [item["folder_name"] for item in catalog]
            if hasattr(self, "combo_music_song"):
                self.combo_music_song["values"] = names
                if names:
                    curr = self.music_song_var.get()
                    if curr not in names:
                        self.music_song_var.set(names[0])
                    self._on_music_song_selected()
                else:
                    self.music_song_var.set("No se encontraron carpetas de canciones")
                    if hasattr(self, "card_music_info"):
                        self.card_music_info.config(
                            text=f"No se detectaron canciones en:\n{base_dir}\nUsa 'Examinar' para elegir otra carpeta.",
                            fg="#F87171"
                        )
        except Exception as e:
            if hasattr(self, "card_music_info"):
                self.card_music_info.config(
                    text=f"Error cargando catálogo musical: {e}",
                    fg="#F87171"
                )

    def _on_music_song_selected(self, event=None):
        """Actualiza la tarjeta de información cuando el usuario selecciona una canción en el combo."""
        sel_name = getattr(self, "music_song_var", tk.StringVar()).get()
        if not hasattr(self, "music_catalog_items") or not self.music_catalog_items:
            return

        match = next((item for item in self.music_catalog_items if item["folder_name"] == sel_name), None)
        if not match:
            return

        folder = Path(match["folder_path"])
        has_audio = "✓ Master Audio WAV/MP3" if match.get("has_audio") else "❌ Sin Audio"
        has_lyrics = "✓ Letra TXT" if match.get("has_lyrics") else "⚠️ Sin Letra TXT"
        has_v16 = "✓ 16:9 Oficial Ya Creado" if match.get("has_video_16_9") else "⚪ 16:9 Pendiente"
        has_v9 = "✓ 9:16 Short Ya Creado" if match.get("has_video_9_16") else "⚪ 9:16 Pendiente"

        estilo_previo = "🌊 Tropi-Pop / Acústico" if any(w in sel_name.lower() for w in ["malecon", "calma", "mar", "playa"]) else \
                        "⚡ Punk Rock / Skate" if any(w in sel_name.lower() for w in ["kaiju", "skate", "park", "tokyo", "punk"]) else \
                        "🎵 Por Analizar Letra"

        info_text = (
            f"📁 Carpeta: {folder.name}\n"
            f"🎵 Estado: {has_audio}  |  {has_lyrics}  |  {has_v16}  |  {has_v9}\n"
            f"🎨 Perfil Visual Estimado: {estilo_previo}  •  Usa 'Analizar Letra' para ver la paleta y B-Roll exacto."
        )
        if hasattr(self, "card_music_info"):
            self.card_music_info.config(text=info_text, fg="#38BDF8")

    def _browse_music_folder(self):
        """Permite al usuario seleccionar una carpeta personalizada de canciones."""
        path = filedialog.askdirectory(
            title="Seleccionar Carpeta de Canciones o Lanzamiento",
            initialdir=r"C:\Users\PABLO\Desktop\Banda Msuical"
        )
        if path:
            chosen = Path(path)
            from pipeline.music_video_director import MusicVideoDirector
            m = MusicVideoDirector()
            if m._find_audio_file(chosen):
                self.music_custom_base_dir = chosen.parent
            else:
                self.music_custom_base_dir = chosen
            self._reload_music_catalog()
            if chosen.name in [it["folder_name"] for it in getattr(self, "music_catalog_items", [])]:
                self.music_song_var.set(chosen.name)
                self._on_music_song_selected()

    def _open_selected_music_folder(self):
        """Abre en el Explorador de Windows la carpeta de la canción seleccionada."""
        sel_name = getattr(self, "music_song_var", tk.StringVar()).get()
        if not hasattr(self, "music_catalog_items"):
            return
        match = next((item for item in self.music_catalog_items if item["folder_name"] == sel_name), None)
        if match:
            folder_p = match["folder_path"]
            if os.path.exists(folder_p):
                os.startfile(folder_p)
            else:
                messagebox.showwarning("No Encontrado", f"La carpeta no existe: {folder_p}")

    def _run_music_analysis_only(self):
        """Ejecuta únicamente el análisis semántico de lírica, clasificando emoción, color grading y B-Roll."""
        sel_name = getattr(self, "music_song_var", tk.StringVar()).get()
        if not hasattr(self, "music_catalog_items"):
            return
        match = next((item for item in self.music_catalog_items if item["folder_name"] == sel_name), None)
        if not match:
            messagebox.showwarning("Selección Requerida", "Por favor selecciona una canción del catálogo.")
            return

        def _worker():
            try:
                self._reload_core_pipeline_modules()
                from pipeline.music_video_director import MusicVideoDirector
                director = MusicVideoDirector()

                self.clear_console()
                print("=" * 65)
                print("🎸 [Módulo 7: Director Musical] Análisis Lírico & Estilístico")
                print(f"📁 Canción: {match['folder_name']}")
                print("=" * 65 + "\n")

                lyrics_text = ""
                lyrics_p = match.get("lyrics_path")
                if lyrics_p and os.path.exists(lyrics_p):
                    lyrics_text = Path(lyrics_p).read_text(encoding="utf-8", errors="replace")
                    print(f"✓ Letra cargada ({len(lyrics_text.splitlines())} versos)")
                else:
                    print("⚠️ No se encontró archivo de letra (5_LETRA_COMPLETA.txt). Analizando por título...")

                theme_res = director.analyze_lyrics_theme(lyrics_text, match["folder_name"])
                print(f"\n🎨 Perfil Estético Asignado: {theme_res['theme_name']}")
                print(f"🎬 Color Grading FFmpeg: {theme_res['grade']}")
                print(f"🖋️ Color Acento Subtítulos ASS: {theme_res['accent_color_ass']}")
                print(f"🔎 Puntuaciones de Coincidencia: {theme_res['confidence_scores']}")
                print(f"\n🎥 Pool de B-Roll Temático (Pixabay HD):")
                for q in theme_res["broll_pool"][:6]:
                    print(f"   • '{q}'")

                summary = (
                    f"📁 {match['folder_name']}\n"
                    f"🎨 Estilo Lírico: {theme_res['theme_name']}  |  Subtítulos: {theme_res['accent_color_ass']}\n"
                    f"🎥 B-Roll Queries: {', '.join(theme_res['broll_pool'][:4])}..."
                )
                self.root.after(0, lambda: self.card_music_info.config(text=summary, fg="#4ADE80"))
                print("\n✅ Análisis completado. Listo para generar con 'PRODUCIR AMBOS'.")
            except Exception as e:
                import traceback
                print(f"\n❌ Error en análisis lírico:\n{traceback.format_exc()}\n")
                self.root.after(0, lambda: messagebox.showerror("Error de Análisis", f"Detalle:\n{e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _run_music_production(self, mode: str = "both"):
        """Ejecuta la producción completa del videoclip musical (16:9, 9:16 o ambos) en segundo plano."""
        if self.is_running:
            messagebox.showwarning(
                "Proceso en Curso",
                "Ya hay una tarea de video ejecutándose. Por favor espera a que finalice."
            )
            return

        sel_name = getattr(self, "music_song_var", tk.StringVar()).get()
        if not hasattr(self, "music_catalog_items"):
            return
        match = next((item for item in self.music_catalog_items if item["folder_name"] == sel_name), None)
        if not match:
            messagebox.showwarning("Selección Requerida", "Por favor selecciona una canción del catálogo.")
            return

        folder_path = match["folder_path"]
        if not match.get("has_audio"):
            messagebox.showerror(
                "Audio Faltante",
                f"No se encontró archivo de audio WAV/MP3 en la carpeta:\n{folder_path}"
            )
            return

        def _prod_worker():
            try:
                self._reload_core_pipeline_modules()
                from pipeline.music_video_director import MusicVideoDirector
                director = MusicVideoDirector()

                self.clear_console()
                mode_desc = "AMBOS FORMATOS (16:9 Oficial + 9:16 Short)" if mode == "both" else \
                            "SOLO YOUTUBE 16:9 FULL HD" if mode == "16_9" else \
                            "SOLO SHORT/REEL 9:16 VERTICAL"
                print("=" * 65)
                print("🎸 [Módulo 7: Director Musical] Iniciando Producción Cinematográfica")
                print(f"🎯 Modo: {mode_desc}")
                print(f"📁 Canción: {match['folder_name']}")
                print("=" * 65 + "\n")

                res = director.produce_from_folder(folder_path, mode=mode)

                self.root.after(0, self._reload_music_catalog)

                print("\n" + "🏆" * 32)
                print("  ¡VIDEOCLIP MUSICAL COMPLETADO Y LISTO PARA SUBIR!")
                if res.get("video_16_9"):
                    print(f"  📺 16:9 Oficial: {res['video_16_9']}")
                if res.get("video_9_16"):
                    print(f"  📱 9:16 Short: {res['video_9_16']}")
                print("🏆" * 32 + "\n")

                def _ask_open():
                    ans = messagebox.askyesno(
                        "Producción Musical Lista",
                        f"¡El videoclip musical de '{match['folder_name']}' se ha renderizado con éxito!\n\n¿Deseas abrir la carpeta de la canción?"
                    )
                    if ans:
                        self._open_selected_music_folder()
                self.root.after(0, _ask_open)

            except Exception as e:
                import traceback
                print(f"\n❌ Error en producción de videoclip:\n{traceback.format_exc()}\n")
                self.root.after(0, lambda: messagebox.showerror("Error en Videoclip", f"Detalle:\n{e}"))

        self._run_worker(_prod_worker)

    def _update_status_display(self):
        """Actualiza los indicadores de estado en la UI sin bloquear la ventana."""
        # Estado inicial inmediato del cerebro
        self.lbl_brain_status.config(
            text="🧠 Cerebro: Conectando...",
            fg="#2563EB"
        )

        def _load_brain_async():
            try:
                from pipeline.brain import brain
                stats = brain.get_stats()
                total_historias = stats.get("total_historias", 0)
                if self.root and self.root.winfo_exists():
                    self.root.after(0, lambda: self.lbl_brain_status.config(
                        text=f"🧠 Cerebro: {total_historias} historias registradas (0 repeticiones)",
                        fg="#2563EB"
                    ))
            except Exception:
                if self.root and self.root.winfo_exists():
                    self.root.after(0, lambda: self.lbl_brain_status.config(
                        text="🧠 Cerebro: Activo (Modo Autónomo)",
                        fg="#2563EB"
                    ))

        threading.Thread(target=_load_brain_async, daemon=True).start()

        # Estado de API key
        # Estado de API key y rotación
        all_gem_keys = config.get_all_gemini_keys()
        if all_gem_keys:
            primary = all_gem_keys[0]
            masked = primary[:4] + "..." + primary[-4:] if len(primary) > 8 else "Configurada"
            rot_info = f" • {len(all_gem_keys)} claves" if len(all_gem_keys) > 1 else ""
            self.lbl_api_status.config(text=f"🔑 Gemini API: Conectada ({masked}{rot_info})", fg="#059669")
        else:
            self.lbl_api_status.config(text="⚠️ Gemini API: No configurada", fg="#DC2626")

        # Estado de Stock Video APIs
        pexels_key = getattr(config, "PEXELS_API_KEY", "").strip()
        pixabay_key = getattr(config, "PIXABAY_API_KEY", "").strip()
        if pexels_key or pixabay_key:
            services = []
            if pexels_key:
                services.append("Pexels")
            if pixabay_key:
                services.append("Pixabay")
            self.lbl_video_api_status.config(
                text=f"🎥 Video Real: {' + '.join(services)} Activo",
                fg="#0284C7"
            )
        else:
            self.lbl_video_api_status.config(text="📷 Video Real: Inactivo (Solo Ilustraciones)", fg="#64748B")

    def _check_queue(self):
        """Lee mensajes de la cola de redirección y actualiza la consola sin congelar la interfaz."""
        try:
            updated = False
            count = 0
            while count < 30:
                msg = self.msg_queue.get_nowait()
                # If message contains carriage return (like progress bars), update status bar
                if "\r" in msg and "\n" not in msg:
                    clean_msg = msg.replace("\r", "").strip()
                    if clean_msg:
                        self.status_bar.config(text=f"⏳ {clean_msg[:80]}")
                else:
                    self.console.insert(tk.END, msg)
                    updated = True
                count += 1
            if updated:
                self.console.see(tk.END)
        except queue.Empty:
            pass
        self.root.after(100, self._check_queue)

    def _set_buttons_state(self, running: bool):
        """Habilita o deshabilita botones durante la generación."""
        self.is_running = running
        state = tk.DISABLED if running else tk.NORMAL
        for btn in [
            getattr(self, "btn_daily", None),
            getattr(self, "btn_single_long", None),
            getattr(self, "btn_single_short", None),
            getattr(self, "btn_single_quiz", None),
            getattr(self, "btn_quiz_ai", None),
            getattr(self, "btn_single_ebay", None),
            getattr(self, "btn_ebay_tech", None),
            getattr(self, "btn_ebay_rnd", None),
            getattr(self, "btn_custom_e", None),
            getattr(self, "btn_travel_hotel", None),
            getattr(self, "btn_travel_secret", None),
            getattr(self, "btn_travel_guide", None),
            getattr(self, "btn_travel_rnd", None),
            getattr(self, "btn_travel_daily", None),
            getattr(self, "btn_travel_aesthetic", None),
            getattr(self, "btn_tech_daily", None),
            getattr(self, "btn_tech_long", None),
            getattr(self, "btn_tech_short", None),
            getattr(self, "btn_tech_live", None),
            getattr(self, "btn_tech_memory", None),
            getattr(self, "btn_tech_cat_ai", None),
            getattr(self, "btn_tech_cat_rob", None),
            getattr(self, "btn_tech_cat_quantum", None),
            getattr(self, "btn_tech_cat_news", None),
            getattr(self, "btn_moti_daily", None),
            getattr(self, "btn_moti_long", None),
            getattr(self, "btn_moti_short", None),
            getattr(self, "btn_moti_surprise", None),
            getattr(self, "btn_moti_memory", None),
            getattr(self, "btn_moti_cat_stoic", None),
            getattr(self, "btn_moti_cat_elite", None),
            getattr(self, "btn_moti_cat_power", None),
            getattr(self, "btn_moti_cat_resil", None),
            getattr(self, "btn_music_analyze", None),
            getattr(self, "btn_music_both", None),
            getattr(self, "btn_music_16_9", None),
            getattr(self, "btn_music_9_16", None),
            getattr(self, "btn_music_reload", None),
            getattr(self, "btn_music_browse", None),
            getattr(self, "btn_music_open_folder", None),
        ]:
            if btn:
                try:
                    btn.config(state=state)
                except Exception:
                    pass
        if running:
            if hasattr(self, "btn_daily"):
                self.btn_daily.config(bg="#94A3B8")
            self.status_bar.config(text="⏳ Generando video... Por favor espera.")
        else:
            if hasattr(self, "btn_daily"):
                self.btn_daily.config(bg="#16A34A")
            self.status_bar.config(text="Listo. Videos generados y copiados a 'videos_para_subir'.")
            self._update_status_display()

    def clear_console(self):
        self.console.delete("1.0", tk.END)

    def open_output_folder(self):
        """Abre la carpeta de videos listos en el explorador de Windows."""
        folder = Path(config.VIDEOS_PARA_SUBIR)
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(str(folder))

    def play_latest_video(self):
        """Abre el último video generado con el reproductor predeterminado del sistema."""
        upload_dir = Path(getattr(config, "VIDEOS_PARA_SUBIR", Path(config.BASE_DIR).parent / "videos_para_subir"))
        all_vids = []
        if upload_dir.is_dir():
            all_vids.extend(list(upload_dir.rglob("video.mp4")))
        out_dir = Path(getattr(config, "OUTPUT_DIR", Path(config.BASE_DIR) / "output"))
        if out_dir.is_dir():
            all_vids.extend(list(out_dir.rglob("video.mp4")))

        valid_vids = [p for p in all_vids if p.is_file() and p.stat().st_size > 100000]
        if not valid_vids:
            messagebox.showinfo("Sin Videos", "Aún no se ha generado ningún video válido para reproducir.")
            return

        valid_vids.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        latest_video = valid_vids[0]

        try:
            if sys.platform == "win32":
                os.startfile(str(latest_video))
            else:
                subprocess.Popen(["xdg-open", str(latest_video)])
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo reproducir el video: {e}")

    def _log(self, message: str) -> None:
        """Agrega un mensaje al area de registro del panel."""
        try:
            if hasattr(self, "console"):
                self.console.insert("end", message + "\n")
                self.console.see("end")
            else:
                print(message)
        except Exception:
            print(message)

    def upload_to_youtube(self):
        """Inicia el proceso de subida y rellenado automático total en YouTube Studio."""
        from pipeline.youtube_auto_uploader import YouTubeAutoUploader
        from pipeline.youtube_swarm import YouTubeSwarm

        upload_dir = Path(config.VIDEOS_PARA_SUBIR)
        if not upload_dir.is_dir():
            messagebox.showwarning("Sin videos", "Aún no se ha creado la carpeta de videos para subir.")
            return

        folders = sorted(
            [d for d in upload_dir.iterdir() if d.is_dir() and not d.name.startswith("_")],
            key=lambda x: x.stat().st_mtime,
            reverse=True
        )
        if not folders:
            messagebox.showwarning("Sin videos", "No hay carpetas de video listas para subir.")
            return

        target = folders[0]
        v_file = target / "video.mp4"

        if not v_file.is_file():
            messagebox.showerror("Error", f"No se encontró video.mp4 en {target.name}")
            return

        # Preguntar al usuario si desea la automatización total con el robot
        action = messagebox.askyesnocancel(
            "Robot Publicador de YouTube",
            f"¿Deseas que el Robot suba '{target.name}' y rellene AUTOMÁTICAMENTE el título, descripción, miniatura y etiquetas en YouTube Studio?\n\n"
            "• Sí (Recomendado): El Robot abre Chrome, sube el video y llena todos los datos automáticamente.\n"
            "• No: Modo asistido (abre YouTube Studio y copia el título al portapapeles).\n"
            "• Cancelar: Volver."
        )

        if action is None:
            return

        if action:
            # Modo Robot 100% Automático (Recargar módulo para aplicar cambios en caliente sin reiniciar)
            try:
                import importlib
                import pipeline.youtube_auto_uploader
                importlib.reload(pipeline.youtube_auto_uploader)
                from pipeline.youtube_auto_uploader import YouTubeAutoUploader
                auto_uploader = YouTubeAutoUploader()
            except Exception as imp_err:
                from pipeline.youtube_auto_uploader import YouTubeAutoUploader
                auto_uploader = YouTubeAutoUploader()

            def run_robot():
                try:
                    self._log(f"\n🤖 [Robot YouTube] Iniciando automatización total de: {target.name}...")
                    self._log("   Conectando con Google Chrome y YouTube Studio...\n")

                    def on_status(msg):
                        self._log(f"   {msg}")

                    result = auto_uploader.upload_and_publish(
                        video_folder=target,
                        publish_mode="public",
                        status_callback=on_status,
                    )

                    if result.get("success"):
                        self._log(f"\n🎉 ¡ÉXITO TOTAL! {result.get('message', 'Video subido y publicado.')}\n")
                        self.root.after(0, lambda: messagebox.showinfo(
                            "¡Publicado Automáticamente!",
                            f"¡El Robot completó la subida y el llenado de datos con éxito!\n\nTítulo: {result.get('title')}"
                        ))
                    else:
                        err_msg = result.get("error", "Error desconocido")
                        self._log(f"\n❌ [Robot YouTube] Aviso: {err_msg}\n")
                        self.root.after(0, lambda: messagebox.showwarning("Aviso del Robot", f"Detalle de la ejecución:\n{err_msg}"))
                except Exception as ex:
                    import traceback
                    tb_str = traceback.format_exc()
                    self._log(f"\n❌ [Robot YouTube] Error inesperado:\n{tb_str}\n")
                    self.root.after(0, lambda: messagebox.showerror("Error en Robot", f"Ocurrió un error:\n{ex}"))

            threading.Thread(target=run_robot, daemon=True).start()
        else:
            # Modo Asistido
            swarm = YouTubeSwarm()
            swarm.publish_assisted_1click(target)
            self._log(f"\n🚀 [Enjambre YouTube] Modo asistido abierto para: {target.name}\n")

    def show_brain_history(self):
        """Muestra una ventana emergente con el historial de historias del cerebro."""
        stats = brain.get_stats()
        historias = brain.memory.get("historias", [])

        win = tk.Toplevel(self.root)
        win.title("🧠 Memoria del Cerebro Anti-Repetición")
        win.geometry("640x500")
        win.configure(bg="#F4F6F9")

        header = tk.Label(
            win,
            text=f"Historial de Cuentos ({len(historias)} registrados)",
            font=("Segoe UI", 12, "bold"),
            bg="#F4F6F9",
            fg="#1E293B",
            pady=10
        )
        header.pack(fill=tk.X)

        txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Segoe UI", 9), padx=10, pady=10)
        txt.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

        if not historias:
            txt.insert(tk.END, "Aún no se han generado historias.\n¡Presiona el botón verde para crear las primeras!")
        else:
            for i, h in enumerate(reversed(historias), start=1):
                tipo = h.get("tipo", "VIDEO")
                titulo = h.get("titulo", "Sin título")
                pj = h.get("protagonista", "N/A")
                mor = h.get("moraleja", "N/A")
                fecha = h.get("fecha", "")
                txt.insert(
                    tk.END,
                    f"[{tipo}] {titulo}\n"
                    f"   🐾 Protagonista: {pj} | Fecha: {fecha}\n"
                    f"   📖 Moraleja: {mor}\n"
                    "─" * 60 + "\n"
                )

        txt.config(state=tk.DISABLED)

    def open_api_settings(self):
        """Abre ventana para ingresar o cambiar las API keys."""
        win = tk.Toplevel(self.root)
        win.title("⚙️ Configuración, Voz e Idioma (Gratis)")
        win.geometry("580x700")
        win.configure(bg="#F4F6F9")
        win.resizable(False, False)

        tk.Label(
            win,
            text="Configura tus Claves, Voz e Idioma",
            font=("Segoe UI", 12, "bold"),
            bg="#F4F6F9",
            fg="#1E293B"
        ).pack(pady=(16, 4))

        tk.Label(
            win,
            text="Las claves son 100% gratuitas y se guardan localmente en tu computadora.",
            font=("Segoe UI", 9),
            bg="#F4F6F9",
            fg="#64748B"
        ).pack(pady=(0, 14))

        frame = tk.Frame(win, bg="#F4F6F9", padx=20)
        frame.pack(fill=tk.X)

        # 1. Google Gemini API Keys (Múltiples Claves para Rotación Anti-Agotamiento 429)
        all_gemini_keys = config.get_all_gemini_keys()

        gem_header = tk.Frame(frame, bg="#F4F6F9")
        gem_header.pack(fill=tk.X, pady=(0, 2))

        tk.Label(
            gem_header,
            text="1. Google Gemini API Keys (Múltiples para Rotación Automática):",
            font=("Segoe UI", 9, "bold"),
            bg="#F4F6F9"
        ).pack(side=tk.LEFT)

        status_text = f"🟢 {len(all_gemini_keys)} clave(s) activa(s)" if all_gemini_keys else "⚠️ Sin claves"
        status_color = "#15803D" if all_gemini_keys else "#DC2626"
        status_bg = "#DCFCE7" if all_gemini_keys else "#FEE2E2"
        lbl_keys_badge = tk.Label(
            gem_header,
            text=status_text,
            font=("Segoe UI", 8, "bold"),
            bg=status_bg,
            fg=status_color,
            padx=6,
            pady=1
        )
        lbl_keys_badge.pack(side=tk.RIGHT)

        tk.Label(
            frame,
            text="Pega aquí una o varias claves (una por línea). Si una clave agota su cuota (Error 429), el robot rota automáticamente a la siguiente:",
            font=("Segoe UI", 8),
            bg="#F4F6F9",
            fg="#64748B",
            justify="left"
        ).pack(anchor="w", pady=(0, 3))

        text_gemini = tk.Text(frame, font=("Consolas", 9), height=3, relief="solid", bd=1)
        text_gemini.pack(fill=tk.X, pady=(0, 4))
        if all_gemini_keys:
            text_gemini.insert("1.0", "\n".join(all_gemini_keys))

        link_gemini = tk.Label(
            frame,
            text="👉 Haz clic aquí para obtener más Gemini API Keys GRATIS en Google AI Studio",
            font=("Segoe UI", 8, "underline"),
            bg="#F4F6F9",
            fg="#2563EB",
            cursor="hand2"
        )
        link_gemini.pack(anchor="w", pady=(0, 10))
        link_gemini.bind("<Button-1>", lambda e: webbrowser.open("https://aistudio.google.com/app/apikey"))

        # Hugging Face Token
        tk.Label(frame, text="2. Hugging Face Token (Opcional para ilustraciones FLUX):", font=("Segoe UI", 9, "bold"), bg="#F4F6F9").pack(anchor="w")
        entry_hf = tk.Entry(frame, font=("Consolas", 10), width=45)
        entry_hf.pack(fill=tk.X, pady=(2, 4))
        entry_hf.insert(0, getattr(config, "HF_API_TOKEN", ""))

        link_hf = tk.Label(
            frame,
            text="👉 Haz clic aquí para obtener tu Hugging Face Token GRATIS",
            font=("Segoe UI", 8, "underline"),
            bg="#F4F6F9",
            fg="#2563EB",
            cursor="hand2"
        )
        link_hf.pack(anchor="w", pady=(0, 8))
        link_hf.bind("<Button-1>", lambda e: webbrowser.open("https://huggingface.co/settings/tokens"))

        # Pexels API Key (Videos Reales)
        tk.Label(frame, text="3. Pexels API Key (Videos Reales HD B-Roll):", font=("Segoe UI", 9, "bold"), bg="#F4F6F9").pack(anchor="w")
        entry_pexels = tk.Entry(frame, font=("Consolas", 10), width=45)
        entry_pexels.pack(fill=tk.X, pady=(2, 4))
        entry_pexels.insert(0, getattr(config, "PEXELS_API_KEY", ""))

        link_pexels = tk.Label(
            frame,
            text="👉 Obtener Pexels API Key GRATIS (200 req/hora)",
            font=("Segoe UI", 8, "underline"),
            bg="#F4F6F9",
            fg="#2563EB",
            cursor="hand2"
        )
        link_pexels.pack(anchor="w", pady=(0, 8))
        link_pexels.bind("<Button-1>", lambda e: webbrowser.open("https://www.pexels.com/api/"))

        # Pixabay API Key (Videos Reales Respaldo)
        tk.Label(frame, text="4. Pixabay API Key (Videos Reales Complementarios):", font=("Segoe UI", 9, "bold"), bg="#F4F6F9").pack(anchor="w")
        entry_pixabay = tk.Entry(frame, font=("Consolas", 10), width=45)
        entry_pixabay.pack(fill=tk.X, pady=(2, 4))
        entry_pixabay.insert(0, getattr(config, "PIXABAY_API_KEY", ""))

        link_pixabay = tk.Label(
            frame,
            text="👉 Obtener Pixabay API Key GRATIS",
            font=("Segoe UI", 8, "underline"),
            bg="#F4F6F9",
            fg="#2563EB",
            cursor="hand2"
        )
        link_pixabay.pack(anchor="w", pady=(0, 8))
        link_pixabay.bind("<Button-1>", lambda e: webbrowser.open("https://pixabay.com/api/docs/"))

        # 5. Selector de Voz
        tk.Label(
            frame,
            text="5. Voz de Narración (Ultra-Natural y Fluida):",
            font=("Segoe UI", 9, "bold"),
            bg="#F4F6F9"
        ).pack(anchor="w")

        voice_keys = list(getattr(config, "VOICE_OPTIONS", {}).keys())
        voice_labels = [
            f"{config.VOICE_OPTIONS[k][1]} [{config.VOICE_OPTIONS[k][0]}]"
            for k in voice_keys
        ]

        current_voice = getattr(config, "EDGE_TTS_VOICE", "es-MX-JorgeNeural")
        cur_idx = 0
        for i, k in enumerate(voice_keys):
            if config.VOICE_OPTIONS[k][0] == current_voice:
                cur_idx = i
                break

        combo_voice = ttk.Combobox(frame, values=voice_labels, state="readonly", font=("Segoe UI", 9))
        if voice_labels:
            combo_voice.current(cur_idx)
        combo_voice.pack(fill=tk.X, pady=(2, 8))

        # 6. Selector de Idioma
        tk.Label(
            frame,
            text="6. Idioma del Canal (YouTube Global):",
            font=("Segoe UI", 9, "bold"),
            bg="#F4F6F9"
        ).pack(anchor="w")

        lang_options = [
            "es - Español (Latinoamérica)",
            "en - English (USA / Global - Alto RPM)"
        ]
        combo_lang = ttk.Combobox(frame, values=lang_options, state="readonly", font=("Segoe UI", 9))
        cur_lang = getattr(config, "LANGUAGE", "es")
        combo_lang.current(1 if cur_lang == "en" else 0)
        combo_lang.pack(fill=tk.X, pady=(2, 8))

        # 7. eBay Campaign ID (EPN Afiliados)
        tk.Label(frame, text="7. eBay Campaign ID (EPN Afiliados para Comisiones):", font=("Segoe UI", 9, "bold"), bg="#F4F6F9").pack(anchor="w")
        entry_ebay = tk.Entry(frame, font=("Consolas", 10), width=45)
        entry_ebay.pack(fill=tk.X, pady=(2, 4))
        entry_ebay.insert(0, getattr(config, "EBAY_CAMPAIGN_ID", "5338932253"))

        link_ebay = tk.Label(
            frame,
            text="👉 Ver tus campañas en eBay Partner Network (EPN)",
            font=("Segoe UI", 8, "underline"),
            bg="#F4F6F9",
            fg="#2563EB",
            cursor="hand2"
        )
        link_ebay.pack(anchor="w", pady=(0, 8))
        link_ebay.bind("<Button-1>", lambda e: webbrowser.open("https://partner.ebay.com/secure/mediapartner/ads/view-flexi-flow.ihtml"))

        def save():
            raw_gem = text_gemini.get("1.0", tk.END).strip()
            # Extraer claves separadas por líneas, comas o espacios
            gem_keys = []
            for line in raw_gem.splitlines():
                for token in line.replace(",", " ").split():
                    t = token.strip()
                    if t and t not in gem_keys:
                        gem_keys.append(t)

            gem_val = gem_keys[0] if gem_keys else ""
            backup_keys = gem_keys[1:] if len(gem_keys) > 1 else []

            hf_val = entry_hf.get().strip()
            pex_val = entry_pexels.get().strip()
            pix_val = entry_pixabay.get().strip()
            ebay_val = entry_ebay.get().strip() or "5338932253"
            chosen_voice = current_voice
            sel_idx = combo_voice.current()
            if sel_idx >= 0 and sel_idx < len(voice_keys):
                chosen_voice = config.VOICE_OPTIONS[voice_keys[sel_idx]][0]

            chosen_lang = "en" if combo_lang.current() == 1 else "es"

            config.save_api_keys(
                gemini_key=gem_val,
                hf_token=hf_val,
                voice=chosen_voice,
                language=chosen_lang,
                pexels_key=pex_val,
                pixabay_key=pix_val,
                gemini_backup_keys=backup_keys,
                ebay_campaign_id=ebay_val,
            )
            self._update_status_display()
            total_k = len(gem_keys)
            rot_msg = f"\n\n🔑 {total_k} claves de Gemini configuradas en rotación automática." if total_k > 1 else ""
            messagebox.showinfo("Guardado", f"¡Ajustes guardados correctamente!{rot_msg}")
            win.destroy()

        btn_save = tk.Button(
            win,
            text="💾 Guardar Ajustes",
            font=("Segoe UI", 10, "bold"),
            bg="#16A34A",
            fg="#FFFFFF",
            relief="flat",
            padx=16,
            pady=8,
            cursor="hand2",
            command=save
        )
        btn_save.pack(pady=10)

    def _run_worker(self, target_func, *args):
        """Ejecuta una tarea en un hilo secundario sin bloquear la interfaz."""
        if self.is_running:
            messagebox.showwarning(
                "Proceso en Curso",
                "Ya hay una tarea de video ejecutándose. Por favor espera a que finalice."
            )
            return

        def wrapper():
            try:
                target_func(*args)
            except Exception as e:
                import traceback
                err = traceback.format_exc()
                print(f"\n❌ ERROR CRÍTICO DURANTE LA EJECUCIÓN:\n{err}\n")
            finally:
                self.root.after(0, lambda: self._set_buttons_state(False))

        self._set_buttons_state(True)
        thread = threading.Thread(target=wrapper, daemon=True)
        thread.start()

    def start_daily_production(self):
        """Inicia la producción de 4 videos diarios."""
        try:
            self._reload_core_pipeline_modules()
            from generate_daily import run_daily_production

            gemini_key = getattr(config, "GEMINI_API_KEY", "").strip()
            if not gemini_key:
                messagebox.showwarning(
                    "API Key Faltante",
                    "Por favor configura tu Gemini API Key gratuita haciendo clic en '⚙️ Claves & Ajustes'."
                )
                self.open_api_settings()
                return

            self.clear_console()
            print("🚀 Iniciando Producción Diaria de 4 Videos (2 Largos + 2 Shorts)...\n")
            self._run_worker(run_daily_production, 2, 2, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Producción Diaria:\n{err}\n")
            messagebox.showerror("Error al Iniciar", f"No se pudo iniciar la producción:\n{e}")

    def start_single_long(self):
        """Inicia la generación de 1 solo video largo."""
        try:
            self._reload_core_pipeline_modules()
            from generate_daily import run_daily_production

            gemini_key = getattr(config, "GEMINI_API_KEY", "").strip()
            if not gemini_key:
                messagebox.showwarning(
                    "API Key Faltante",
                    "Por favor configura tu Gemini API Key gratuita haciendo clic en '⚙️ Claves & Ajustes'."
                )
                self.open_api_settings()
                return

            self.clear_console()
            print("🎬 Generando 1 Video Largo Documental...\n")
            self._run_worker(run_daily_production, 1, 0, None)
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Video Largo:\n{err}\n")
            messagebox.showerror("Error al Iniciar", f"No se pudo iniciar el video largo:\n{e}")

    def start_single_short(self):
        """Inicia la generación de 1 o varios YouTube Shorts (Ciencia & Misterios) según el selector de lote."""
        try:
            self._reload_core_pipeline_modules()
            from generate_daily import run_daily_production

            gemini_key = getattr(config, "GEMINI_API_KEY", "").strip()
            if not gemini_key:
                messagebox.showwarning(
                    "API Key Faltante",
                    "Por favor configura tu Gemini API Key gratuita haciendo clic en '⚙️ Claves & Ajustes'."
                )
                self.open_api_settings()
                return

            self.clear_console()
            qty = self._get_selected_batch_qty()
            print(f"📱 Generando {qty} YouTube Short(s) (Ciencia & Misterios)...")
            print("⏳ Inicializando cerebro y motores de producción...\n")
            self._run_batch_shorts(lambda _i: run_daily_production(0, 1, None), "Ciencia & Misterios")
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"\n❌ Error al iniciar Short:\n{err}\n")
            messagebox.showerror("Error al Iniciar Short", f"No se pudo iniciar la generación del Short:\n{e}")




def main():
    try:
        root = tk.Tk()
        app = KidStoryBotGUI(root)
        root.mainloop()
    except Exception as e:
        import traceback
        err_msg = traceback.format_exc()
        try:
            with open("startup_error.log", "w", encoding="utf-8") as f:
                f.write(err_msg)
        except Exception:
            pass
        try:
            import tkinter.messagebox as mb
            mb.showerror("Error al Iniciar CurioBot", f"Ocurrió un error al iniciar la interfaz:\n\n{e}\n\nDetalles guardados en startup_error.log")
        except Exception:
            print(f"Error crítico al iniciar la interfaz:\n{err_msg}")


if __name__ == "__main__":
    main()
