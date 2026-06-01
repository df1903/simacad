"""
SIMACAD-Edge — Interfaz gráfica completa.
Vistas: Dashboard (tiempo real) | Histórico | Estadísticas | Configuración.
"""
from __future__ import annotations

import os
import queue
import sys
import threading
from datetime import datetime, timedelta

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import customtkinter as ctk
import tkinter as tk
from tkinter import ttk

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _BASE)

from backend import database
from backend.serial_reader import SerialReader
import backend.config as cfg

# ─── Tema visual ─────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG      = "#0f172a"
CARD    = "#1e293b"
SIDE    = "#0c1424"
ACCENT  = "#3b82f6"
GREEN   = "#22c55e"
AMBER   = "#f59e0b"
RED     = "#ef4444"
PURPLE  = "#a855f7"
TEXT    = "#f1f5f9"
MUTED   = "#94a3b8"
BORDER  = "#334155"
PLOTBG  = "#162032"

matplotlib.rcParams.update({
    "figure.facecolor": CARD,   "axes.facecolor":  PLOTBG,
    "axes.edgecolor":  BORDER,  "text.color":      TEXT,
    "axes.labelcolor": MUTED,   "xtick.color":     MUTED,
    "ytick.color":     MUTED,   "grid.color":      BORDER,
    "grid.alpha":      0.35,    "font.size":       9,
})


def _co_color(adc: int) -> str:
    if adc > 400: return RED
    if adc > 300: return AMBER
    return GREEN


def _style_tree() -> None:
    st = ttk.Style()
    try:
        st.theme_use("clam")
    except Exception:
        pass
    st.configure("S.Treeview",
        background=CARD, foreground=TEXT, fieldbackground=PLOTBG,
        rowheight=26, font=("Segoe UI", 10), borderwidth=0,
        relief="flat")
    st.configure("S.Treeview.Heading",
        background=SIDE, foreground=MUTED, relief="flat",
        font=("Segoe UI", 10, "bold"))
    st.map("S.Treeview",
        background=[("selected", ACCENT)],
        foreground=[("selected", "white")])


# ─── Widgets reutilizables ────────────────────────────────────────────────────────

class MetricCard(ctk.CTkFrame):
    """Tarjeta de métrica: icono + etiqueta + valor grande."""

    def __init__(self, parent, label: str, icon: str = "●", **kw):
        super().__init__(parent, fg_color=CARD, corner_radius=16, **kw)
        self._icon_lbl = ctk.CTkLabel(self, text=icon, font=("Segoe UI", 28))
        self._icon_lbl.pack(pady=(16, 2))
        ctk.CTkLabel(self, text=label, font=("Segoe UI", 10),
                     text_color=MUTED).pack()
        self._val_lbl = ctk.CTkLabel(self, text="—",
                                     font=("Segoe UI", 28, "bold"),
                                     text_color=TEXT)
        self._val_lbl.pack(pady=(2, 16))

    def set(self, value, color: str = TEXT, icon: str = None) -> None:
        self._val_lbl.configure(text=str(value), text_color=color)
        if icon:
            self._icon_lbl.configure(text=icon)


class NavBtn(ctk.CTkButton):
    def __init__(self, parent, text: str, cmd, **kw):
        super().__init__(parent, text=text, command=cmd, anchor="w",
                         font=("Segoe UI", 13), height=44,
                         fg_color="transparent", text_color=MUTED,
                         hover_color="#1a2744", corner_radius=10, **kw)

    def active(self, on: bool) -> None:
        if on:
            self.configure(fg_color="#1d3461", text_color=TEXT)
        else:
            self.configure(fg_color="transparent", text_color=MUTED)


# ─── Vista: Dashboard ─────────────────────────────────────────────────────────────

class DashboardView(ctk.CTkFrame):

    def __init__(self, parent, reader: SerialReader, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self._reader  = reader
        self._lock    = threading.Lock()
        self._state   = {"co": 0, "pir": 0, "armado": 1, "personas": 0}
        self._alq: queue.Queue = queue.Queue()
        _style_tree()
        self._build()
        self._tick()

    # ── Callbacks desde SerialReader ─────────────────────────────────────────

    def on_data(self, co, pir, armado, personas):
        with self._lock:
            self._state = {"co": co, "pir": pir, "armado": armado, "personas": personas}

    def on_alarm(self, tipo, sev, estado):
        self._alq.put((tipo, sev, estado, datetime.now().strftime("%H:%M:%S")))

    def on_access(self, uid, cred, accion, personas):
        # Actualiza el conteo de personas inmediatamente (sin esperar el próximo DATA)
        with self._lock:
            self._state["personas"] = personas
        ts    = datetime.now().strftime("%H:%M:%S")
        icons = {"ENTRADA": "🚪➡", "SALIDA": "🚪⬅", "DENEGADO": "🚫"}
        icon  = icons.get(accion, "")
        text  = f"{icon} {cred} → {accion}"
        alert = accion == "DENEGADO"
        self.after(0, lambda: self._push_event(ts, text, alert))

    # ── Construcción de la UI ─────────────────────────────────────────────────

    def _build(self):
        # Cabecera
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 0))
        ctk.CTkLabel(hdr, text="Dashboard en tiempo real",
                     font=("Segoe UI", 21, "bold"), text_color=TEXT).pack(side="left")
        self._clock = ctk.CTkLabel(hdr, text="", font=("Segoe UI", 13), text_color=MUTED)
        self._clock.pack(side="right")

        # Zona de banners de alarma activa
        self._alarm_area = ctk.CTkFrame(self, fg_color="transparent")
        self._alarm_area.pack(fill="x", padx=26, pady=(8, 0))

        # Tarjetas de métricas
        crow = ctk.CTkFrame(self, fg_color="transparent")
        crow.pack(fill="x", padx=26, pady=14)
        for i in range(4):
            crow.columnconfigure(i, weight=1, uniform="mc")

        self._c_co      = MetricCard(crow, "Nivel CO (ADC)", "💨")
        self._c_pir     = MetricCard(crow, "Movimiento PIR", "👁")
        self._c_sistema = MetricCard(crow, "Sistema",        "🔒")
        self._c_people  = MetricCard(crow, "Personas Dentro","👥")
        for j, w in enumerate([self._c_co, self._c_pir, self._c_sistema, self._c_people]):
            pl, pr = (0, 7) if j == 0 else (7, 0) if j == 3 else (7, 7)
            w.grid(row=0, column=j, padx=(pl, pr), sticky="ew")

        # Sección central: gráfico + lista de eventos
        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(fill="both", expand=True, padx=26, pady=(0, 22))
        mid.columnconfigure(0, weight=7)
        mid.columnconfigure(1, weight=3)
        mid.rowconfigure(0, weight=1)

        # Gráfico CO
        chart_wrap = ctk.CTkFrame(mid, fg_color=CARD, corner_radius=16)
        chart_wrap.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        ctk.CTkLabel(chart_wrap, text="  Sensor MQ-7 — CO en tiempo real",
                     font=("Segoe UI", 12, "bold"), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(14, 0))

        self._fig = Figure(dpi=96, facecolor=CARD)
        self._fig.subplots_adjust(left=0.08, right=0.98, top=0.95, bottom=0.15)
        self._ax = self._fig.add_subplot(111)
        self._mpl = FigureCanvasTkAgg(self._fig, master=chart_wrap)
        self._mpl.get_tk_widget().pack(fill="both", expand=True, padx=14, pady=(2, 14))

        # Panel de eventos recientes
        evt_wrap = ctk.CTkFrame(mid, fg_color=CARD, corner_radius=16)
        evt_wrap.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        ctk.CTkLabel(evt_wrap, text="  Eventos recientes",
                     font=("Segoe UI", 12, "bold"), text_color=TEXT).pack(
            anchor="w", padx=14, pady=(14, 6))
        self._evt_scroll = ctk.CTkScrollableFrame(evt_wrap, fg_color="transparent")
        self._evt_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 10))

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _push_event(self, ts: str, text: str, alert: bool = False):
        color = RED if alert else ACCENT
        f = ctk.CTkFrame(self._evt_scroll, fg_color=PLOTBG, corner_radius=8)
        f.pack(fill="x", pady=2)
        ctk.CTkLabel(f, text=ts, font=("Segoe UI", 9),
                     text_color=MUTED).pack(anchor="w", padx=10, pady=(5, 0))
        ctk.CTkLabel(f, text=text, font=("Segoe UI", 10, "bold"),
                     text_color=color, wraplength=220).pack(anchor="w", padx=10, pady=(0, 5))
        kids = self._evt_scroll.winfo_children()
        if len(kids) > 30:
            kids[0].destroy()

    def _draw_chart(self, readings: list):
        ax = self._ax
        ax.clear()
        ax.set_facecolor(PLOTBG)
        for sp in ax.spines.values():
            sp.set_edgecolor(BORDER)
        ax.tick_params(colors=MUTED, labelsize=8)

        if not readings:
            ax.text(0.5, 0.5, "Sin datos aún…", ha="center", va="center",
                    color=MUTED, transform=ax.transAxes, fontsize=12)
            self._mpl.draw_idle()
            return

        xs = list(range(len(readings)))
        ys = [r["co_adc"] for r in readings]

        ax.plot(xs, ys, color=ACCENT, linewidth=1.8, zorder=3)
        ax.fill_between(xs, ys, alpha=0.15, color=ACCENT)
        ax.axhline(400, color=RED, linestyle="--", linewidth=1,
                   alpha=0.8, label="Umbral peligro (400)")

        dy = [max(y, 400) for y in ys]
        ax.fill_between(xs, 400, dy, alpha=0.28, color=RED)

        ax.set_ylabel("ADC", fontsize=8)
        ax.set_xlim(0, max(len(xs) - 1, 1))
        ax.set_ylim(0, max(max(ys) + 80, 520))
        ax.grid(True, alpha=0.18)
        ax.legend(fontsize=8, labelcolor=MUTED,
                  facecolor=CARD, edgecolor=BORDER, loc="upper left")
        self._mpl.draw_idle()

    def _show_alarm_popup(self, tipo: str, sev: str):
        try:
            pop = ctk.CTkToplevel(self)
            pop.title("⚠ ALARMA ACTIVA")
            pop.geometry("400x240")
            pop.resizable(False, False)
            pop.attributes("-topmost", True)
            pop.focus_force()

            color = RED if tipo == "GAS" else AMBER
            icon  = "🔥" if tipo == "GAS" else "🚨"
            msg   = "¡GAS CO PELIGROSO!" if tipo == "GAS" else "¡INTRUSIÓN DETECTADA!"

            bg = ctk.CTkFrame(pop, fg_color=color, corner_radius=0)
            bg.pack(fill="both", expand=True)
            ctk.CTkLabel(bg, text=icon, font=("Segoe UI", 56)).pack(pady=(18, 4))
            ctk.CTkLabel(bg, text=msg,
                         font=("Segoe UI", 17, "bold"),
                         text_color="white").pack()
            ctk.CTkLabel(bg, text=f"Severidad: {sev}  |  {datetime.now().strftime('%H:%M:%S')}",
                         font=("Segoe UI", 11), text_color="white").pack(pady=4)
            ctk.CTkButton(bg, text="✓  RECONOCER", command=pop.destroy,
                          fg_color="white", text_color=color,
                          hover_color="#e5e7eb",
                          font=("Segoe UI", 12, "bold"), height=38).pack(pady=14)
            pop.after(15000, lambda: pop.destroy() if pop.winfo_exists() else None)
        except Exception:
            pass

    # ── Ciclo de refresco ────────────────────────────────────────────────────

    def _tick(self):
        self._clock.configure(text=datetime.now().strftime("%d/%m/%Y   %H:%M:%S"))

        with self._lock:
            d = dict(self._state)

        co = d["co"]

        # Durante calentamiento, CO se muestra en gris con advertencia
        warming = self._reader.is_warming_up
        remaining = self._reader.warmup_remaining
        if warming:
            self._c_co.set(f"{co} ADC", MUTED, "⏳")
        else:
            self._c_co.set(f"{co} ADC", _co_color(co),
                           "🔥" if co > 400 else ("⚠️" if co > 300 else "✅"))

        pir_txt = "¡MOVIMIENTO!" if d["pir"] else ("Desarmado" if not d["armado"] else "Normal")
        pir_col = RED if d["pir"] else (MUTED if not d["armado"] else GREEN)
        self._c_pir.set(pir_txt, pir_col)
        self._c_sistema.set("Activo", GREEN)
        p = d["personas"]
        self._c_people.set(p, ACCENT if p > 0 else TEXT)

        # Banners: calentamiento tiene prioridad visual sobre alarmas
        for w in self._alarm_area.winfo_children():
            w.destroy()

        if warming:
            mins = remaining // 60
            secs = remaining % 60
            f = ctk.CTkFrame(self._alarm_area, fg_color="#1e3a5f", corner_radius=8)
            f.pack(fill="x", pady=1)
            ctk.CTkLabel(
                f,
                text=f"  ⏳  Calentando sensor MQ-7 — datos de CO no se guardan aún  "
                     f"({mins}:{secs:02d} restantes)",
                font=("Segoe UI", 11, "bold"),
                text_color="#93c5fd"
            ).pack(side="left", padx=14, pady=7)
        try:
            for al in database.get_alarmas_activas():
                color = RED if al["tipo"] == "GAS" else AMBER
                icon  = "🔥 GAS CO ACTIVO" if al["tipo"] == "GAS" else "🚨 INTRUSIÓN EN CURSO"
                f = ctk.CTkFrame(self._alarm_area, fg_color=color, corner_radius=8)
                f.pack(fill="x", pady=1)
                ctk.CTkLabel(f,
                    text=f"  {icon}  —  desde {al['hora_inicio']}",
                    font=("Segoe UI", 11, "bold"), text_color="white"
                ).pack(side="left", padx=14, pady=7)
        except Exception:
            pass

        # Gráfico CO
        try:
            self._draw_chart(database.get_lecturas_recientes(cfg.CHART_POINTS))
        except Exception:
            pass

        # Procesar cola de alarmas
        while not self._alq.empty():
            tipo, sev, estado, ts = self._alq.get_nowait()
            alert = estado == "INICIO"
            icon  = "🔥" if tipo == "GAS" else "🚨"
            self._push_event(ts, f"{icon} {tipo} — {estado}", alert)
            if alert:
                self.after(80, lambda t=tipo, s=sev: self._show_alarm_popup(t, s))

        self.after(2000, self._tick)


# ─── Vista: Histórico ─────────────────────────────────────────────────────────────

class HistoricoView(ctk.CTkFrame):

    def __init__(self, parent, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        _style_tree()
        self._build()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(hdr, text="Datos Históricos",
                     font=("Segoe UI", 21, "bold"), text_color=TEXT).pack(side="left")

        # Barra de filtros
        fbar = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        fbar.pack(fill="x", padx=26, pady=(0, 12))
        inner = ctk.CTkFrame(fbar, fg_color="transparent")
        inner.pack(padx=18, pady=14)

        ctk.CTkLabel(inner, text="Desde:", text_color=MUTED,
                     font=("Segoe UI", 11)).grid(row=0, column=0, padx=(0, 6))
        self._e_desde = ctk.CTkEntry(inner, width=126, placeholder_text="YYYY-MM-DD")
        self._e_desde.grid(row=0, column=1, padx=(0, 18))
        self._e_desde.insert(0, (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"))

        ctk.CTkLabel(inner, text="Hasta:", text_color=MUTED,
                     font=("Segoe UI", 11)).grid(row=0, column=2, padx=(0, 6))
        self._e_hasta = ctk.CTkEntry(inner, width=126, placeholder_text="YYYY-MM-DD")
        self._e_hasta.grid(row=0, column=3, padx=(0, 18))
        self._e_hasta.insert(0, datetime.now().strftime("%Y-%m-%d"))

        ctk.CTkButton(inner, text="🔍  Buscar", command=self._search,
                       width=110, font=("Segoe UI", 12, "bold")).grid(row=0, column=4)

        ctk.CTkButton(inner, text="Hoy", command=self._set_today,
                       width=70, fg_color="#334155",
                       font=("Segoe UI", 11)).grid(row=0, column=5, padx=(10, 0))

        ctk.CTkButton(inner, text="7 días", command=self._set_week,
                       width=70, fg_color="#334155",
                       font=("Segoe UI", 11)).grid(row=0, column=6, padx=(6, 0))

        # Resumen rápido
        self._summary = ctk.CTkLabel(inner, text="", font=("Segoe UI", 10),
                                     text_color=MUTED)
        self._summary.grid(row=0, column=7, padx=(18, 0))

        # Tabs
        self._tabs = ctk.CTkTabview(self, fg_color=CARD, corner_radius=14,
                                     segmented_button_selected_color=ACCENT,
                                     segmented_button_unselected_color=SIDE,
                                     segmented_button_selected_hover_color="#2563eb")
        self._tabs.pack(fill="both", expand=True, padx=26, pady=(0, 22))

        for name in ("Lecturas Ambientales", "Eventos de Acceso", "Alarmas"):
            self._tabs.add(name)

        self._tree_lect = self._make_tree(
            self._tabs.tab("Lecturas Ambientales"),
            ("id", "timestamp", "co_adc", "pir_raw", "pir_armado", "personas_dentro"),
            ("ID", "Fecha / Hora", "CO (ADC)", "PIR Raw", "PIR Armado", "Personas"))

        self._tree_acc = self._make_tree(
            self._tabs.tab("Eventos de Acceso"),
            ("id", "timestamp", "uid_rfid", "credencial", "accion", "personas_dentro"),
            ("ID", "Fecha / Hora", "UID RFID", "Credencial", "Acción", "Personas"))

        self._tree_al = self._make_tree(
            self._tabs.tab("Alarmas"),
            ("id", "timestamp_inicio", "timestamp_fin", "tipo", "severidad", "duracion_seg"),
            ("ID", "Inicio", "Fin", "Tipo", "Severidad", "Duración (s)"))

        self._search()

    def _make_tree(self, parent, columns: tuple, headings: tuple) -> ttk.Treeview:
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=10, pady=10)

        vsb = ttk.Scrollbar(wrap, orient="vertical")
        hsb = ttk.Scrollbar(wrap, orient="horizontal")
        tree = ttk.Treeview(wrap, columns=columns, show="headings",
                             style="S.Treeview",
                             yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.configure(command=tree.yview)
        hsb.configure(command=tree.xview)

        WIDTHS = {"id": 48, "timestamp": 148, "timestamp_inicio": 148,
                  "timestamp_fin": 148, "uid_rfid": 130}
        for col, hdr in zip(columns, headings):
            tree.heading(col, text=hdr)
            tree.column(col, width=WIDTHS.get(col, 100),
                        anchor="center", minwidth=50)

        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)

        tree.tag_configure("even",  background="#162032")
        tree.tag_configure("odd",   background=CARD)
        tree.tag_configure("alert", background="#3b0f0f", foreground="#fca5a5")
        tree.tag_configure("warn",  background="#2d1f00", foreground="#fde68a")
        return tree

    def _populate(self, tree: ttk.Treeview, rows: list,
                  alert_fn=None, warn_fn=None):
        tree.delete(*tree.get_children())
        for i, row in enumerate(rows):
            if alert_fn and alert_fn(row):
                tag = "alert"
            elif warn_fn and warn_fn(row):
                tag = "warn"
            else:
                tag = "even" if i % 2 == 0 else "odd"
            vals = [row.get(c, "") for c in tree["columns"]]
            tree.insert("", "end", values=vals, tags=(tag,))

    def _search(self):
        desde = self._e_desde.get().strip()
        hasta = self._e_hasta.get().strip()
        if not desde:
            desde = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        if not hasta:
            hasta = datetime.now().strftime("%Y-%m-%d")
        try:
            lect = database.get_lecturas_rango(desde, hasta)
            acc  = database.get_eventos_acceso_rango(desde, hasta)
            al   = database.get_alarmas_rango(desde, hasta)

            self._populate(self._tree_lect, lect,
                           alert_fn=lambda r: r.get("co_adc", 0) > 400,
                           warn_fn =lambda r: 300 < r.get("co_adc", 0) <= 400)
            self._populate(self._tree_acc, acc,
                           alert_fn=lambda r: r.get("accion") == "DENEGADO")
            self._populate(self._tree_al, al,
                           alert_fn=lambda r: r.get("tipo") == "GAS",
                           warn_fn =lambda r: r.get("tipo") == "INTRUSION")

            self._summary.configure(
                text=f"Lecturas: {len(lect)}   Accesos: {len(acc)}   Alarmas: {len(al)}")
        except Exception as exc:
            self._summary.configure(text=f"Error: {exc}", text_color=RED)

    def _set_today(self):
        hoy = datetime.now().strftime("%Y-%m-%d")
        self._e_desde.delete(0, "end"); self._e_desde.insert(0, hoy)
        self._e_hasta.delete(0, "end"); self._e_hasta.insert(0, hoy)
        self._search()

    def _set_week(self):
        self._e_desde.delete(0, "end")
        self._e_desde.insert(0, (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"))
        self._e_hasta.delete(0, "end")
        self._e_hasta.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self._search()


# ─── Vista: Estadísticas ──────────────────────────────────────────────────────────

class EstadisticasView(ctk.CTkFrame):

    def __init__(self, parent, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self._figs    = {}
        self._axes    = {}
        self._canvases = {}
        self._build()
        self._refresh()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(hdr, text="Estadísticas",
                     font=("Segoe UI", 21, "bold"), text_color=TEXT).pack(side="left")
        ctk.CTkButton(hdr, text="↻  Actualizar", command=self._refresh,
                       width=130, font=("Segoe UI", 11)).pack(side="right")

        # Resumen KPIs
        krow = ctk.CTkFrame(self, fg_color="transparent")
        krow.pack(fill="x", padx=26, pady=(0, 14))
        for i in range(5):
            krow.columnconfigure(i, weight=1, uniform="kpi")

        self._k = {}
        specs_k = [
            ("lect",  "Total Lecturas",    "📡"),
            ("co_avg","CO Prom. Hoy",      "💨"),
            ("co_max","CO Máx. Hoy",       "⬆"),
            ("acc",   "Accesos Hoy",       "🔑"),
            ("alm",   "Alarmas Hoy",       "⚠️"),
        ]
        for j, (key, lbl, icon) in enumerate(specs_k):
            pl, pr = (0, 6) if j == 0 else (6, 0) if j == 4 else (6, 6)
            card = MetricCard(krow, lbl, icon)
            card.grid(row=0, column=j, padx=(pl, pr), sticky="ew")
            self._k[key] = card

        # Grilla 2×2 de gráficos
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=26, pady=(0, 22))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        grid.rowconfigure(0, weight=1)
        grid.rowconfigure(1, weight=1)

        chart_specs = [
            ("co_hora", "CO Promedio por Hora (Hoy)",    0, 0),
            ("accesos", "Accesos por Día (últimos 7 días)", 0, 1),
            ("alarmas", "Alarmas por Tipo (últimos 7 días)", 1, 0),
            ("co_hist", "Distribución CO ADC (Hoy)",     1, 1),
        ]
        for key, title, row, col in chart_specs:
            wrap = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=16)
            wrap.grid(row=row, column=col, padx=7, pady=7, sticky="nsew")
            ctk.CTkLabel(wrap, text=f"  {title}",
                         font=("Segoe UI", 11, "bold"), text_color=TEXT).pack(
                anchor="w", padx=14, pady=(12, 0))

            fig = Figure(dpi=96, facecolor=CARD)
            fig.subplots_adjust(left=0.13, right=0.97, top=0.96, bottom=0.22)
            ax  = fig.add_subplot(111)
            cnv = FigureCanvasTkAgg(fig, master=wrap)
            cnv.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=(2, 12))

            self._figs[key]    = fig
            self._axes[key]    = ax
            self._canvases[key] = cnv

    def _ax_reset(self, key: str):
        ax = self._axes[key]
        ax.clear()
        ax.set_facecolor(PLOTBG)
        for sp in ax.spines.values():
            sp.set_edgecolor(BORDER)
        ax.tick_params(colors=MUTED, labelsize=8)
        return ax

    def _no_data(self, key: str, msg: str = "Sin datos"):
        ax = self._ax_reset(key)
        ax.text(0.5, 0.5, msg, ha="center", va="center",
                color=MUTED, transform=ax.transAxes, fontsize=11)
        self._canvases[key].draw_idle()

    def _refresh(self):
        # KPIs
        try:
            st = database.get_estadisticas()
            self._k["lect"].set(st.get("total_lecturas", 0), ACCENT)
            self._k["co_avg"].set(f"{st.get('co_avg_hoy', 0):.0f}", _co_color(int(st.get("co_avg_hoy", 0))))
            self._k["co_max"].set(st.get("co_max_hoy", 0), _co_color(st.get("co_max_hoy", 0)))
            self._k["acc"].set(st.get("accesos_hoy", 0), GREEN)
            alm = st.get("alarmas_hoy", 0)
            self._k["alm"].set(alm, RED if alm > 0 else TEXT)
        except Exception:
            pass

        self._plot_co_hora()
        self._plot_accesos()
        self._plot_alarmas()
        self._plot_co_hist()

    def _plot_co_hora(self):
        try:
            data = database.get_co_por_hora_hoy()
            if not data:
                self._no_data("co_hora", "Sin lecturas hoy")
                return
            ax  = self._ax_reset("co_hora")
            hrs = [int(r["hora_num"]) for r in data]
            avg = [r["avg_co"] for r in data]
            bars = ax.bar(hrs, avg, color=ACCENT, alpha=0.85, width=0.6, zorder=2)
            ax.axhline(400, color=RED, linestyle="--", linewidth=1, alpha=0.8)
            for bar, v in zip(bars, avg):
                if v > 400:   bar.set_facecolor(RED)
                elif v > 300: bar.set_facecolor(AMBER)
            ax.set_xlabel("Hora", fontsize=8)
            ax.set_ylabel("ADC", fontsize=8)
            ax.set_xticks(hrs)
            ax.grid(True, axis="y", alpha=0.22, zorder=0)
        except Exception:
            self._no_data("co_hora", "Error al cargar")
        self._canvases["co_hora"].draw_idle()

    def _plot_accesos(self):
        try:
            data = database.get_accesos_por_dia(7)
            if not data:
                self._no_data("accesos", "Sin accesos en 7 días")
                return
            ax     = self._ax_reset("accesos")
            labels = [r["fecha"][-5:] for r in data]
            totals = [r["total"] for r in data]
            denied = [r["denegados"] for r in data]
            x = list(range(len(labels)))
            ax.bar(x, totals, color=GREEN,  alpha=0.85, label="Total",    width=0.5)
            ax.bar(x, denied, color=RED,    alpha=0.90, label="Denegados",width=0.5)
            ax.set_xticks(x)
            ax.set_xticklabels(labels, rotation=30, ha="right")
            ax.set_ylabel("Eventos", fontsize=8)
            ax.legend(fontsize=8, labelcolor=MUTED, facecolor=CARD, edgecolor=BORDER)
            ax.grid(True, axis="y", alpha=0.22, zorder=0)
        except Exception:
            self._no_data("accesos", "Error al cargar")
        self._canvases["accesos"].draw_idle()

    def _plot_alarmas(self):
        try:
            hoy   = datetime.now().strftime("%Y-%m-%d")
            desde = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
            rows  = database.get_alarmas_rango(desde, hoy)
            gas   = sum(1 for r in rows if r["tipo"] == "GAS")
            intr  = sum(1 for r in rows if r["tipo"] == "INTRUSION")
            ax    = self._ax_reset("alarmas")
            if gas + intr == 0:
                ax.text(0.5, 0.5, "Sin alarmas en 7 días",
                        ha="center", va="center", color=GREEN,
                        transform=ax.transAxes, fontsize=11)
            else:
                wedge_data   = []
                wedge_labels = []
                wedge_colors = []
                if gas:
                    wedge_data.append(gas);   wedge_labels.append(f"Gas\n({gas})");        wedge_colors.append(RED)
                if intr:
                    wedge_data.append(intr);  wedge_labels.append(f"Intrusión\n({intr})"); wedge_colors.append(AMBER)
                ax.pie(wedge_data, labels=wedge_labels, colors=wedge_colors,
                       startangle=90,
                       textprops={"color": TEXT, "fontsize": 9},
                       wedgeprops={"linewidth": 1, "edgecolor": CARD})
                ax.set_aspect("equal")
        except Exception:
            self._no_data("alarmas", "Error al cargar")
        self._canvases["alarmas"].draw_idle()

    def _plot_co_hist(self):
        try:
            vals = database.get_co_serie_hoy()
            if not vals:
                self._no_data("co_hist", "Sin datos hoy")
                return
            ax = self._ax_reset("co_hist")
            n, bins, patches = ax.hist(vals, bins=min(25, len(vals)),
                                       color=ACCENT, alpha=0.85, edgecolor=CARD)
            for patch, left in zip(patches, bins[:-1]):
                if left > 400:   patch.set_facecolor(RED)
                elif left > 300: patch.set_facecolor(AMBER)
            ax.axvline(400, color=RED, linestyle="--", linewidth=1, alpha=0.8,
                       label="Umbral (400)")
            ax.set_xlabel("ADC", fontsize=8)
            ax.set_ylabel("Frecuencia", fontsize=8)
            ax.legend(fontsize=8, labelcolor=MUTED, facecolor=CARD, edgecolor=BORDER)
            ax.grid(True, axis="y", alpha=0.22)
        except Exception:
            self._no_data("co_hist", "Error al cargar")
        self._canvases["co_hist"].draw_idle()


# ─── Vista: Configuración ─────────────────────────────────────────────────────────

class ConfiguracionView(ctk.CTkFrame):

    def __init__(self, parent, reader: SerialReader, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self._reader = reader
        self._build()

    def _section(self, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        card.pack(fill="x", padx=26, pady=(0, 14))
        ctk.CTkLabel(card, text=title, font=("Segoe UI", 13, "bold"),
                     text_color=TEXT).pack(anchor="w", padx=20, pady=(16, 8))
        return card

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 14))
        ctk.CTkLabel(hdr, text="Configuración",
                     font=("Segoe UI", 21, "bold"), text_color=TEXT).pack(side="left")

        # ── Conexión serial ───────────────────────────────────────────────────
        conn = self._section("Conexión Serial")
        row  = ctk.CTkFrame(conn, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkLabel(row, text="Puerto:", text_color=MUTED,
                     font=("Segoe UI", 11)).grid(row=0, column=0, padx=(0, 6), sticky="w")
        self._port_var = ctk.StringVar(value=cfg.DEFAULT_PORT)
        ports = self._reader.list_ports() or [cfg.DEFAULT_PORT]
        self._port_dd = ctk.CTkOptionMenu(row, variable=self._port_var,
                                           values=ports, width=130)
        self._port_dd.grid(row=0, column=1, padx=(0, 8))

        ctk.CTkButton(row, text="↻", width=34,
                       command=self._refresh_ports).grid(row=0, column=2, padx=(0, 18))

        ctk.CTkLabel(row, text="Baudios:", text_color=MUTED,
                     font=("Segoe UI", 11)).grid(row=0, column=3, padx=(0, 6))
        self._baud_var = ctk.StringVar(value=str(cfg.DEFAULT_BAUD))
        ctk.CTkOptionMenu(row, variable=self._baud_var,
                           values=["9600", "57600", "115200"],
                           width=100).grid(row=0, column=4, padx=(0, 18))

        ctk.CTkButton(row, text="▶  Conectar",
                       command=self._connect, fg_color=GREEN,
                       hover_color="#16a34a", width=120,
                       font=("Segoe UI", 12, "bold")).grid(row=0, column=5, padx=(0, 8))

        ctk.CTkButton(row, text="■  Desconectar",
                       command=self._reader.disconnect,
                       fg_color=BORDER, hover_color="#475569",
                       width=130, font=("Segoe UI", 12, "bold")).grid(row=0, column=6)

        # ── Simulación ────────────────────────────────────────────────────────
        sim = self._section("Modo Simulación")
        ctk.CTkLabel(sim, text="Genera datos realistas sin necesitar el hardware Arduino conectado.",
                     text_color=MUTED, font=("Segoe UI", 11)).pack(anchor="w", padx=20)
        ctk.CTkButton(sim, text="▶  Iniciar Simulación",
                       command=self._reader.start_simulation,
                       fg_color=PURPLE, hover_color="#9333ea",
                       width=200, font=("Segoe UI", 12, "bold")).pack(
            anchor="w", padx=20, pady=(10, 16))

        # ── Info base de datos ────────────────────────────────────────────────
        db_sec = self._section("Base de Datos")
        self._db_lbl = ctk.CTkLabel(db_sec, text="…", text_color=MUTED,
                                    font=("Segoe UI", 11), justify="left")
        self._db_lbl.pack(anchor="w", padx=20)
        ctk.CTkButton(db_sec, text="↻  Actualizar info",
                       command=self._refresh_db, width=170).pack(
            anchor="w", padx=20, pady=(10, 16))
        self._refresh_db()

    def _refresh_ports(self):
        ports = self._reader.list_ports()
        if ports:
            self._port_dd.configure(values=ports)
            self._port_var.set(ports[0])

    def _connect(self):
        self._reader.connect(self._port_var.get(), int(self._baud_var.get()))

    def _refresh_db(self):
        try:
            st = database.get_estadisticas()
            txt = (f"Ruta:  {cfg.DB_PATH}\n"
                   f"Total lecturas:  {st['total_lecturas']}\n"
                   f"Accesos hoy:     {st['accesos_hoy']}\n"
                   f"Alarmas hoy:     {st['alarmas_hoy']}")
            self._db_lbl.configure(text=txt, text_color=MUTED)
        except Exception as exc:
            self._db_lbl.configure(text=f"Error: {exc}", text_color=RED)


# ─── Ventana principal ────────────────────────────────────────────────────────────

class SimacadApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("SIMACAD-Edge  —  Monitoreo Ambiental y Control de Acceso")
        self.geometry("1360x840")
        self.minsize(1100, 700)
        self.configure(fg_color=BG)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._reader  = SerialReader()
        self._views: dict[str, ctk.CTkFrame] = {}
        self._nav:   dict[str, NavBtn]        = {}
        self._current = ""

        self._build_layout()
        self._wire_reader()
        self._show("dashboard")

    def _build_layout(self):
        # ── Barra lateral ──────────────────────────────────────────────────────
        self._side = ctk.CTkFrame(self, fg_color=SIDE, width=230, corner_radius=0)
        self._side.pack(side="left", fill="y")
        self._side.pack_propagate(False)

        # Logo
        logo = ctk.CTkFrame(self._side, fg_color="transparent")
        logo.pack(fill="x", padx=18, pady=(30, 22))
        ctk.CTkLabel(logo, text="SIMACAD", font=("Segoe UI", 20, "bold"),
                     text_color=ACCENT).pack()
        ctk.CTkLabel(logo, text="EDGE  v1.0", font=("Segoe UI", 10),
                     text_color=MUTED).pack()

        ctk.CTkFrame(self._side, fg_color=BORDER, height=1).pack(
            fill="x", padx=18, pady=(0, 14))

        # Navegación
        nav_items = [
            ("dashboard",    "  📊   Dashboard"),
            ("historico",    "  📋   Histórico"),
            ("estadisticas", "  📈   Estadísticas"),
            ("config",       "  ⚙    Configuración"),
        ]
        for key, label in nav_items:
            btn = NavBtn(self._side, text=label, cmd=lambda k=key: self._show(k))
            btn.pack(fill="x", padx=10, pady=2)
            self._nav[key] = btn

        # Separador + status en la parte inferior
        ctk.CTkFrame(self._side, fg_color=BORDER, height=1).pack(
            fill="x", padx=18, pady=(18, 10), side="bottom")
        self._status_lbl = ctk.CTkLabel(
            self._side, text="●  Sin conexión",
            font=("Segoe UI", 10), text_color=MUTED)
        self._status_lbl.pack(side="bottom", padx=18, pady=(0, 18))

        # ── Área de contenido ─────────────────────────────────────────────────
        self._content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self._content.pack(side="left", fill="both", expand=True)

    def _wire_reader(self):
        def on_status(connected, msg):
            color = GREEN if connected else RED
            self.after(0, lambda: self._status_lbl.configure(
                text=f"●  {msg}", text_color=color))

        def on_data(co, pir, armado, personas):
            if "dashboard" in self._views:
                self._views["dashboard"].on_data(co, pir, armado, personas)

        def on_alarm(tipo, sev, estado):
            if "dashboard" in self._views:
                self._views["dashboard"].on_alarm(tipo, sev, estado)

        def on_access(uid, cred, accion, personas):
            if "dashboard" in self._views:
                self._views["dashboard"].on_access(uid, cred, accion, personas)

        self._reader.on_status = on_status
        self._reader.on_data   = on_data
        self._reader.on_alarm  = on_alarm
        self._reader.on_access = on_access

    def _show(self, name: str):
        if self._current:
            self._views[self._current].pack_forget()
            self._nav[self._current].active(False)

        if name not in self._views:
            if name == "dashboard":
                self._views[name] = DashboardView(self._content, self._reader)
            elif name == "historico":
                self._views[name] = HistoricoView(self._content)
            elif name == "estadisticas":
                self._views[name] = EstadisticasView(self._content)
            elif name == "config":
                self._views[name] = ConfiguracionView(self._content, self._reader)

        self._views[name].pack(fill="both", expand=True)
        self._nav[name].active(True)
        self._current = name

    def _on_close(self):
        self._reader.disconnect()
        self.destroy()
