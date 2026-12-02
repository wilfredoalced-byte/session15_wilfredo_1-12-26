"""Componentes visuales reutilizables de la interfaz (CustomTkinter)."""
import math
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.dates as mdates  # noqa: E402
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from config import C, COLOR_ZONA, UMBRAL_ALERTA, ZONAS  # noqa: E402


# --------------------------------------------------------------------------
# Tipografía
# --------------------------------------------------------------------------
class F:
    """Fuentes; se inicializan cuando ya existe la ventana."""
    sans = "Segoe UI"
    mono = "Consolas"

    @classmethod
    def iniciar(cls):
        familias = set(tkfont.families())
        cls.sans = next((f for f in ["Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue",
                                     "DejaVu Sans"] if f in familias), "TkDefaultFont")
        cls.mono = next((f for f in ["JetBrains Mono", "Cascadia Mono", "Consolas", "Menlo",
                                     "DejaVu Sans Mono"] if f in familias), "TkFixedFont")

    @classmethod
    def s(cls, tam=13, peso="normal"):
        return ctk.CTkFont(family=cls.sans, size=tam, weight=peso)

    @classmethod
    def m(cls, tam=13, peso="normal"):
        return ctk.CTkFont(family=cls.mono, size=tam, weight=peso)


def num(valor, dec=1):
    """Número con coma decimal (formato Perú)."""
    return f"{valor:.{dec}f}".replace(".", ",")


# --------------------------------------------------------------------------
# Íconos de línea dibujados con PIL (sin archivos externos)
# --------------------------------------------------------------------------
def icono(nombre, color, tam=18):
    s = 64
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = 6
    if nombre == "monitor":
        for (x0, y0, x1, y1) in [(8, 8, 28, 34), (36, 8, 56, 22), (36, 30, 56, 56), (8, 42, 28, 56)]:
            d.rounded_rectangle((x0, y0, x1, y1), 3, outline=color, width=w)
    elif nombre == "historial":
        d.ellipse((8, 8, 56, 56), outline=color, width=w)
        d.line((32, 18, 32, 33, 42, 40), fill=color, width=w, joint="curve")
    elif nombre == "modelo":
        d.polygon([(32, 6), (58, 20), (32, 34), (6, 20)], outline=color, width=w)
        d.line((6, 32, 32, 46, 58, 32), fill=color, width=w, joint="curve")
        d.line((6, 44, 32, 58, 58, 44), fill=color, width=w, joint="curve")
    elif nombre == "alertas":
        d.polygon([(32, 6), (60, 56), (4, 56)], outline=color, width=w)
        d.line((32, 24, 32, 40), fill=color, width=w)
        d.ellipse((29, 45, 35, 51), fill=color)
    elif nombre == "exportar":
        d.line((8, 40, 8, 56, 56, 56, 56, 40), fill=color, width=w, joint="curve")
        d.line((32, 6, 32, 42), fill=color, width=w)
        d.line((18, 28, 32, 42, 46, 28), fill=color, width=w, joint="curve")
    elif nombre == "config":
        for k in range(8):
            a = k * math.pi / 4
            d.line((32 + 18 * math.cos(a), 32 + 18 * math.sin(a),
                    32 + 28 * math.cos(a), 32 + 28 * math.sin(a)), fill=color, width=9)
        d.ellipse((12, 12, 52, 52), outline=color, width=w)
        d.ellipse((24, 24, 40, 40), outline=color, width=w)
    elif nombre == "pausa":
        d.line((22, 12, 22, 52), fill=color, width=9)
        d.line((42, 12, 42, 52), fill=color, width=9)
    elif nombre == "play":
        d.polygon([(18, 10), (54, 32), (18, 54)], fill=color)
    elif nombre == "termometro":
        d.rounded_rectangle((24, 4, 40, 44), 8, outline=color, width=w)
        d.ellipse((16, 34, 48, 62), outline=color, width=w)
        d.line((32, 20, 32, 46), fill=color, width=w)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))


# --------------------------------------------------------------------------
# Contenedores
# --------------------------------------------------------------------------
def punto(master, color, tam=10, fondo=None, redondo=True):
    """Punto o cuadrado de color nítido (los CTkLabel vacíos no bajan de cierta altura)."""
    cv = tk.Canvas(master, width=tam, height=tam, bg=fondo or C["panel"],
                   highlightthickness=0, bd=0)
    if redondo:
        cv.create_oval(0, 0, tam - 1, tam - 1, fill=color, outline="")
    else:
        cv.create_rectangle(0, 0, tam, tam, fill=color, outline="")
    return cv


class Panel(ctk.CTkFrame):
    def __init__(self, master, titulo=None, **kw):
        kw.setdefault("fg_color", C["panel"])
        kw.setdefault("border_color", C["borde"])
        super().__init__(master, corner_radius=12, border_width=1, **kw)
        self.cabecera = None
        if titulo:
            self.cabecera = ctk.CTkFrame(self, fg_color="transparent")
            self.cabecera.pack(fill="x", padx=16, pady=(14, 8))
            ctk.CTkLabel(self.cabecera, text=titulo, font=F.s(15, "bold"),
                         text_color=C["texto"]).pack(side="left")


def boton(master, texto, comando, primario=False, icono_img=None, **kw):
    if primario:
        estilo = dict(fg_color=C["acento"], hover_color=C["acento_hover"],
                      text_color=C["acento_texto"], border_width=0)
    else:
        estilo = dict(fg_color=C["boton"], hover_color=C["boton_hover"],
                      text_color=C["texto"], border_width=1, border_color=C["boton_borde"])
    estilo.update(dict(height=40, corner_radius=8, font=F.s(13, "bold")))
    estilo.update(kw)
    return ctk.CTkButton(master, text=texto, command=comando, image=icono_img,
                         compound="left", **estilo)


class Insignia(ctk.CTkLabel):
    ESTILOS = {
        "NORMAL": (C["ok_fondo"], C["ok_texto"]),
        "ALERTA": (C["alerta_fuerte"], "#ffffff"),
        "SIN DATOS": (C["boton"], C["texto_3"]),
        "SIN MODELO": (C["boton"], C["texto_3"]),
    }

    def __init__(self, master, estado="SIN DATOS"):
        super().__init__(master, text="", font=F.s(11, "bold"), corner_radius=10,
                         height=22, width=70)
        self.poner(estado)

    def poner(self, estado):
        fondo, texto = self.ESTILOS.get(estado, self.ESTILOS["SIN DATOS"])
        self.configure(text=f"  {estado}  ", fg_color=fondo, text_color=texto)


# --------------------------------------------------------------------------
# KPI
# --------------------------------------------------------------------------
class KPI(Panel):
    def __init__(self, master, titulo, barra=False):
        super().__init__(master)
        self.lbl_titulo = ctk.CTkLabel(self, text=titulo, font=F.s(12), text_color=C["texto_3"])
        self.lbl_titulo.pack(anchor="w", padx=16, pady=(12, 0))
        self.lbl_valor = ctk.CTkLabel(self, text="—", font=F.m(26, "bold"), text_color=C["texto"])
        self.lbl_valor.pack(anchor="w", padx=16)
        self.barra = None
        if barra:
            self.barra = ctk.CTkProgressBar(self, height=6, fg_color=C["borde"],
                                            progress_color=C["acento"])
            self.barra.set(0)
            self.barra.pack(fill="x", padx=16, pady=(4, 14))
            self.lbl_nota = None
        else:
            self.lbl_nota = ctk.CTkLabel(self, text=" ", font=F.s(12), text_color=C["texto_3"])
            self.lbl_nota.pack(anchor="w", padx=16, pady=(0, 10))

    def poner(self, valor, nota=None, color=None, alerta=False):
        self.lbl_valor.configure(text=valor, text_color=color or C["texto"])
        if self.lbl_nota is not None and nota is not None:
            self.lbl_nota.configure(text=nota)
        self.configure(fg_color=C["panel_alerta"] if alerta else C["panel"],
                       border_color="#5a2a14" if alerta else C["borde"])
        self.lbl_titulo.configure(text_color=C["alerta_texto"] if alerta else C["texto_3"])
        if self.lbl_nota is not None:
            self.lbl_nota.configure(text_color=C["alerta_texto"] if alerta else C["texto_3"])


# --------------------------------------------------------------------------
# Tarjeta de zona con minigráfico
# --------------------------------------------------------------------------
class Sparkline(tk.Canvas):
    def __init__(self, master, color, fondo):
        super().__init__(master, height=48, bg=fondo, highlightthickness=0, bd=0)
        self.color = color
        self.valores = []
        self.bind("<Configure>", lambda e: self.dibujar())

    def poner(self, valores, fondo):
        self.valores = valores
        self.configure(bg=fondo)
        self.dibujar()

    def dibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        vmin = min([22.0] + self.valores) - 0.2
        vmax = max([26.0] + self.valores) + 0.2

        def y(v):
            return h - 4 - (v - vmin) / (vmax - vmin) * (h - 8)

        yu = y(UMBRAL_ALERTA)
        self.create_line(0, yu, w, yu, fill=C["umbral"], dash=(4, 4))
        if len(self.valores) >= 2:
            paso = w / (len(self.valores) - 1)
            pts = []
            for i, v in enumerate(self.valores):
                pts += [i * paso, y(v)]
            self.create_line(*pts, fill=self.color, width=2, smooth=False)
        if self.valores:
            xv = w - 4 if len(self.valores) > 1 else w / 2
            yv = y(self.valores[-1])
            self.create_oval(xv - 4, yv - 4, xv + 4, yv + 4, fill=self.color, outline="")


class ZonaCard(Panel):
    def __init__(self, master, zona):
        super().__init__(master)
        self.zona = zona
        color = COLOR_ZONA[zona]

        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=(14, 0))
        self.cuadro = punto(fila, color, 10, redondo=False)
        self.cuadro.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(fila, text=zona, font=F.s(15, "bold"), text_color=C["texto"]).pack(side="left")
        self.insignia = Insignia(fila)
        self.insignia.pack(side="right")

        fila2 = ctk.CTkFrame(self, fg_color="transparent")
        fila2.pack(fill="x", padx=16, pady=(4, 0))
        self.lbl_temp = ctk.CTkLabel(fila2, text="—", font=F.m(38, "bold"), text_color=C["texto"])
        self.lbl_temp.pack(side="left")
        self.lbl_unidad = ctk.CTkLabel(fila2, text="°C", font=F.s(20), text_color=C["texto_3"])
        self.lbl_unidad.pack(side="left", padx=(4, 0), pady=(10, 0))
        self.lbl_delta = ctk.CTkLabel(fila2, text="Sin lecturas", font=F.s(12),
                                      text_color=C["texto_3"])
        self.lbl_delta.pack(side="left", padx=(12, 0), pady=(12, 0))

        self.spark = Sparkline(self, color, C["panel"])
        self.spark.pack(fill="x", padx=16, pady=(6, 4))

        fila3 = ctk.CTkFrame(self, fg_color="transparent")
        fila3.pack(fill="x", padx=16)
        self.lbl_stats = ctk.CTkLabel(fila3, text="Mín —   Prom —   Máx —", font=F.s(12),
                                      text_color=C["texto_3"])
        self.lbl_stats.pack(side="left")
        self.lbl_hora = ctk.CTkLabel(fila3, text="--:--:--", font=F.m(12), text_color=C["texto_3"])
        self.lbl_hora.pack(side="right")

        fila4 = ctk.CTkFrame(self, fg_color="transparent")
        fila4.pack(fill="x", padx=16, pady=(6, 14))
        self.lbl_p = ctk.CTkLabel(fila4, text="Modelo · P(alerta)", font=F.s(12),
                                  text_color=C["texto_2"])
        self.lbl_p.pack(side="left")
        self.lbl_pval = ctk.CTkLabel(fila4, text="—", font=F.m(12), text_color=C["texto_2"])
        self.lbl_pval.pack(side="right")
        self.barra = ctk.CTkProgressBar(fila4, height=6, fg_color=C["borde"],
                                        progress_color=C["ok"])
        self.barra.set(0)
        self.barra.pack(side="left", fill="x", expand=True, padx=10)

    def actualizar(self, ultima, serie):
        if ultima is None:
            return
        alerta = ultima.estado_regla == "ALERTA"
        fondo = C["panel_alerta"] if alerta else C["panel"]
        self.configure(fg_color=fondo, border_color=C["borde_alerta"] if alerta else C["borde"])
        self.insignia.poner(ultima.estado_regla)
        self.cuadro.configure(bg=fondo)
        self.lbl_temp.configure(text=num(ultima.temperatura),
                                text_color=C["alerta"] if alerta else C["texto"])
        self.lbl_unidad.configure(text_color=C["alerta_texto"] if alerta else C["texto_3"])
        dif = ultima.temperatura - UMBRAL_ALERTA
        if alerta and round(dif, 1) == 0:
            txt, col = "justo en el umbral", C["alerta_texto"]
        elif alerta:
            txt, col = f"+{num(dif)} °C sobre el umbral", C["alerta_texto"]
        else:
            txt = f"a {num(-dif)} °C del umbral"
            col = C["diferencia"] if -dif <= 0.5 else C["texto_3"]
        self.lbl_delta.configure(text=txt, text_color=col)
        valores = [l.temperatura for l in serie]
        self.spark.poner(valores[-12:], fondo)
        col_sec = C["alerta_texto"] if alerta else C["texto_3"]
        self.lbl_stats.configure(
            text=f"Mín {num(min(valores))}   Prom {num(sum(valores) / len(valores))}   "
                 f"Máx {num(max(valores))}", text_color=col_sec)
        self.lbl_hora.configure(text=ultima.hora, text_color=col_sec)
        p = ultima.prob
        if p == p:
            self.barra.set(p)
            self.barra.configure(progress_color=C["alerta"] if p >= 0.5 else C["ok"],
                                 fg_color="#3a2214" if alerta else C["borde"])
            self.lbl_pval.configure(text=num(p, 2))
        self.lbl_p.configure(text_color=C["alerta_texto"] if alerta else C["texto_2"])
        self.lbl_pval.configure(text_color=C["alerta_texto"] if alerta else C["texto_2"])


# --------------------------------------------------------------------------
# Tabla de lecturas (ttk.Treeview con tema oscuro)
# --------------------------------------------------------------------------
def estilo_tablas(raiz):
    st = ttk.Style(raiz)
    st.theme_use("clam")
    st.configure("Oscura.Treeview", background=C["panel"], fieldbackground=C["panel"],
                 foreground=C["texto"], rowheight=32, borderwidth=0, relief="flat",
                 font=(F.sans, 11))
    st.configure("Oscura.Treeview.Heading", background=C["panel"], foreground=C["texto_3"],
                 borderwidth=0, relief="flat", font=(F.sans, 9, "bold"), padding=(6, 8))
    st.map("Oscura.Treeview.Heading", background=[("active", C["panel"])])
    st.map("Oscura.Treeview", background=[("selected", C["boton_hover"])],
           foreground=[("selected", C["texto"])])
    st.layout("Oscura.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    st.configure("Oscura.Vertical.TScrollbar", background=C["boton"], troughcolor=C["panel"],
                 bordercolor=C["panel"], arrowcolor=C["texto_3"], relief="flat")


class TablaLecturas(ctk.CTkFrame):
    COLUMNAS = [("hora", "HORA", 90), ("zona", "ZONA", 140), ("temp", "TEMP. °C", 90),
                ("regla", "REGLA", 90), ("modelo", "MODELO · P(ALERTA)", 170),
                ("resultado", "RESULTADO", 120)]

    def __init__(self, master, alto=8, con_fecha=False):
        super().__init__(master, fg_color="transparent")
        cols = list(self.COLUMNAS)
        if con_fecha:
            cols.insert(0, ("fecha", "FECHA", 100))
        self.con_fecha = con_fecha
        self.tree = ttk.Treeview(self, columns=[c[0] for c in cols], show="headings",
                                 height=alto, style="Oscura.Treeview")
        for clave, titulo, ancho in cols:
            self.tree.heading(clave, text=titulo, anchor="w")
            self.tree.column(clave, width=ancho, anchor="w", stretch=True)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview,
                           style="Oscura.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("dif", background=C["diferencia_fondo"], foreground=C["diferencia"])
        self.tree.tag_configure("alerta", foreground=C["alerta"])
        self.tree.tag_configure("par", background="#0d1a26")
        self.vacio = ctk.CTkLabel(self, text="Todavía no hay lecturas para mostrar.",
                                  font=F.s(13), text_color=C["texto_3"], fg_color=C["panel"])

    def poner(self, lecturas, limite=None):
        self.tree.delete(*self.tree.get_children())
        datos = list(reversed(lecturas))
        if limite:
            datos = datos[:limite]
        if not datos:
            self.vacio.place(relx=0.5, rely=0.5, anchor="center")
            return
        self.vacio.place_forget()
        for i, l in enumerate(datos):
            p = "—" if l.prob != l.prob else num(l.prob, 2)
            fila = [l.hora, l.zona, num(l.temperatura), l.estado_regla,
                    f"{l.estado_modelo}  {p}", "✓ Coincide" if l.coincide else "▲ Diferencia"]
            if self.con_fecha:
                fila.insert(0, l.fecha_hora.strftime("%d/%m/%Y"))
            if not l.coincide:
                tags = ("dif",)
            elif l.estado_regla == "ALERTA":
                tags = ("alerta",)
            else:
                tags = ("par",) if i % 2 else ()
            self.tree.insert("", "end", values=fila, tags=tags)


# --------------------------------------------------------------------------
# Lista de alertas
# --------------------------------------------------------------------------
class ListaAlertas(ctk.CTkFrame):
    def __init__(self, master, maximo=4, ancho_texto=330):
        super().__init__(master, fg_color="transparent")
        self.maximo = maximo
        self.ancho_texto = ancho_texto
        self.filas = []

    def poner(self, eventos):
        for w in self.filas:
            w.destroy()
        self.filas = []
        if not eventos:
            f = ctk.CTkLabel(self, text="Sin alertas por ahora. Las alertas aparecen desde 25,0 °C.",
                             font=F.s(13), text_color=C["texto_3"], wraplength=320, justify="left")
            f.pack(anchor="w", pady=8)
            self.filas.append(f)
            return
        for i, (l, estado) in enumerate(eventos[: self.maximo]):
            fila = ctk.CTkFrame(self, fg_color="transparent")
            fila.pack(fill="x", pady=0)
            if not l.coincide:
                color_punto, col_txt = C["diferencia"], "#fde68a"
                detalle = f"{num(l.temperatura)} °C · {estado} · el modelo predijo {l.estado_modelo}"
            elif estado == "Activa":
                color_punto, col_txt = C["alerta"], C["alerta_texto"]
                detalle = f"{num(l.temperatura)} °C · Activa · regla y modelo coinciden"
            else:
                color_punto, col_txt = "#64748b", C["texto_3"]
                detalle = f"{num(l.temperatura)} °C · {estado}"
            punto(fila, color_punto, 9).pack(side="left", padx=(0, 12), anchor="n", pady=(12, 0))
            cuerpo = ctk.CTkFrame(fila, fg_color="transparent")
            cuerpo.pack(side="left", fill="x", expand=True, pady=6)
            arriba = ctk.CTkFrame(cuerpo, fg_color="transparent")
            arriba.pack(fill="x")
            ctk.CTkLabel(arriba, text=l.zona, font=F.s(14, "bold"),
                         text_color=C["texto"]).pack(side="left")
            ctk.CTkLabel(arriba, text=l.hora, font=F.m(12),
                         text_color=C["texto_2"]).pack(side="right")
            ctk.CTkLabel(cuerpo, text=detalle, font=F.s(12), text_color=col_txt,
                         anchor="w", justify="left", wraplength=self.ancho_texto).pack(fill="x")
            self.filas.append(fila)
            if i < min(len(eventos), self.maximo) - 1:
                sep = ctk.CTkFrame(self, height=1, fg_color="#16242f")
                sep.pack(fill="x")
                self.filas.append(sep)


# --------------------------------------------------------------------------
# Gráficos matplotlib
# --------------------------------------------------------------------------
def _estilo_ejes(ax):
    ax.set_facecolor(C["panel"])
    for lado in ("top", "right", "left", "bottom"):
        ax.spines[lado].set_visible(False)
    ax.tick_params(colors=C["texto_3"], labelsize=8, length=0)
    ax.grid(axis="y", color=C["borde"], linewidth=0.8)


class GraficoZonas(ctk.CTkFrame):
    def __init__(self, master, alto=3.0):
        super().__init__(master, fg_color="transparent")
        self.fig = Figure(figsize=(6.4, alto), dpi=100, facecolor=C["panel"])
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        w = self.canvas.get_tk_widget()
        w.configure(bg=C["panel"], highlightthickness=0)
        w.pack(fill="both", expand=True)

    def poner(self, series):
        """series: {zona: [Lectura, ...]}"""
        ax = self.ax
        ax.clear()
        _estilo_ejes(ax)
        todos = [l.temperatura for s in series.values() for l in s]
        ymin = min([22.0] + todos) - 0.3
        ymax = max([26.0] + todos) + 0.3
        ax.axhspan(UMBRAL_ALERTA, ymax, color=C["umbral"], alpha=0.06, linewidth=0)
        ax.axhline(UMBRAL_ALERTA, color=C["umbral"], linestyle=(0, (6, 4)), linewidth=1.3)
        for zona in ZONAS:
            s = series.get(zona, [])
            if not s:
                continue
            xs = [l.fecha_hora for l in s]
            ys = [l.temperatura for l in s]
            ax.plot(xs, ys, color=COLOR_ZONA[zona], linewidth=2, solid_joinstyle="round")
            ax.plot(xs[-1:], ys[-1:], "o", color=COLOR_ZONA[zona], markersize=5,
                    markeredgecolor=C["panel"], markeredgewidth=1.5)
            difs = [l for l in s if not l.coincide]
            if difs:
                ax.plot([l.fecha_hora for l in difs], [l.temperatura for l in difs], "o",
                        markersize=10, markerfacecolor="none", markeredgecolor=C["diferencia"],
                        markeredgewidth=1.8)
        ax.set_ylim(ymin, ymax)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: num(v)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
        if not todos:
            ax.text(0.5, 0.5, "Esperando lecturas…", transform=ax.transAxes, ha="center",
                    color=C["texto_3"], fontsize=10)
            ax.set_xticks([])
        self.fig.tight_layout(pad=0.6)
        self.canvas.draw_idle()


class GraficoCurva(ctk.CTkFrame):
    """Probabilidad del modelo vs temperatura, comparada con la regla."""

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.fig = Figure(figsize=(6.4, 3.2), dpi=100, facecolor=C["panel"])
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        w = self.canvas.get_tk_widget()
        w.configure(bg=C["panel"], highlightthickness=0)
        w.pack(fill="both", expand=True)

    def poner(self, ts, ps, umbral_modelo, lecturas):
        ax = self.ax
        ax.clear()
        _estilo_ejes(ax)
        ax.step([ts[0], UMBRAL_ALERTA, ts[-1]], [0, 1, 1], where="post", color=C["umbral"],
                linestyle=(0, (6, 4)), linewidth=1.4, label="Regla (≥ 25,0 °C)")
        ax.plot(ts, ps, color=C["acento"], linewidth=2.2, label="Modelo TFLite · P(alerta)")
        ax.axhline(0.5, color=C["texto_3"], linewidth=0.8, linestyle=":")
        if umbral_modelo:
            ax.axvline(umbral_modelo, color=C["acento"], linewidth=0.8, linestyle=":")
            ax.text(umbral_modelo + 0.05, 0.06, f"modelo cruza 0,5 en {num(umbral_modelo, 2)} °C",
                    color=C["acento_hover"], fontsize=8)
        ok = [l for l in lecturas if l.coincide and l.prob == l.prob]
        dif = [l for l in lecturas if not l.coincide and l.prob == l.prob]
        if ok:
            ax.plot([l.temperatura for l in ok], [l.prob for l in ok], "o", markersize=4,
                    color=C["texto_2"], alpha=0.7, label="Lecturas que coinciden")
        if dif:
            ax.plot([l.temperatura for l in dif], [l.prob for l in dif], "o", markersize=9,
                    markerfacecolor="none", markeredgecolor=C["diferencia"], markeredgewidth=1.8,
                    label="Diferencias")
        ax.set_xlim(ts[0], ts[-1])
        ax.set_ylim(-0.05, 1.05)
        ax.set_xlabel("Temperatura (°C)", color=C["texto_3"], fontsize=9)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: num(v)))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: num(v, 1)))
        leg = ax.legend(loc="upper left", fontsize=8, frameon=False)
        for t in leg.get_texts():
            t.set_color(C["texto_2"])
        self.fig.tight_layout(pad=0.6)
        self.canvas.draw_idle()
