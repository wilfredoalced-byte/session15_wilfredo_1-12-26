"""Ventana principal: Monitor de temperatura del almacén (ThermoWatch)."""
import json
import os
import subprocess
import sys
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
import cv2
import numpy as np
from PIL import Image

import vision
from config import (C, DIR_SALIDAS, INTERVALO_MS, LECTURAS_GRAFICO, PRUEBAS, RUTA_AJUSTES,
                    RUTA_SESION, UMBRAL_ALERTA, ZONAS)
from modelo_tflite import ModeloTFLite, estado_por_regla
from registro import Historial, Lectura
from simulador import SimuladorLecturas
from ui_componentes import (F, KPI, GraficoCurva, GraficoZonas, ListaAlertas, Panel,
                            TablaLecturas, ZonaCard, boton, estilo_tablas, icono, num)

ROTACION = "Rotación automática"
TAM_CAMARA = (448, 252)


def abrir_ruta(ruta):
    """Abre un archivo o carpeta con la aplicación del sistema."""
    if sys.platform.startswith("win"):
        os.startfile(ruta)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        F.iniciar()
        estilo_tablas(self)
        self.title("ThermoWatch · Monitor de temperatura del almacén")
        self.geometry("1440x900")
        self.minsize(1280, 760)
        self.configure(fg_color=C["fondo"])

        # Núcleo
        self.modelo = ModeloTFLite()
        self.sim = SimuladorLecturas()
        self.historial = Historial(RUTA_SESION)
        self.rnd = np.random.default_rng()
        self.ajustes = self._cargar_ajustes()
        self.intervalo = self.ajustes.get("intervalo_ms", INTERVALO_MS)
        self.pausado = False
        self.cola_pruebas = []
        self._job = None
        self._toast_job = None

        self._construir()
        self.mostrar("monitor")
        self._refrescar()
        self._mostrar_frame_inicial()
        if not self.modelo.disponible:
            self.toast("No se pudo cargar el modelo TFLite. Revisa el README.", error=True, ms=8000)
        self._job = self.after(600, self._ciclo)

    # ------------------------------------------------------------------ ajustes
    def _cargar_ajustes(self):
        try:
            return json.loads(RUTA_AJUSTES.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def _guardar_ajustes(self):
        try:
            RUTA_AJUSTES.write_text(json.dumps(self.ajustes, indent=2, ensure_ascii=False),
                                    encoding="utf-8")
        except OSError:
            pass

    # --------------------------------------------------------------- estructura
    def _construir(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._construir_lateral()
        self.contenedor = ctk.CTkFrame(self, fg_color=C["fondo"], corner_radius=0)
        self.contenedor.grid(row=0, column=1, sticky="nsew")
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)
        self.paginas = {
            "monitor": self._pagina_monitor(),
            "historial": self._pagina_historial(),
            "modelo": self._pagina_modelo(),
            "alertas": self._pagina_alertas(),
            "exportar": self._pagina_exportar(),
            "config": self._pagina_config(),
        }
        self.toast_lbl = ctk.CTkLabel(self, text="", font=F.s(13, "bold"), corner_radius=8,
                                      fg_color=C["boton"], text_color=C["texto"], height=40)

    def _pagina_base(self):
        p = ctk.CTkScrollableFrame(self.contenedor, fg_color=C["fondo"], corner_radius=0,
                                   scrollbar_button_color=C["boton"],
                                   scrollbar_button_hover_color=C["boton_hover"])
        p.grid(row=0, column=0, sticky="nsew")
        p.grid_columnconfigure(0, weight=1)
        return p

    def _encabezado(self, pagina, titulo, subtitulo, fila=0, acciones=True):
        cab = ctk.CTkFrame(pagina, fg_color="transparent")
        cab.grid(row=fila, column=0, sticky="ew", padx=24, pady=(22, 14))
        izq = ctk.CTkFrame(cab, fg_color="transparent")
        izq.pack(side="left")
        ctk.CTkLabel(izq, text=subtitulo, font=F.s(12), text_color=C["texto_3"]).pack(anchor="w")
        ctk.CTkLabel(izq, text=titulo, font=F.s(26, "bold"), text_color=C["texto"]).pack(anchor="w")
        der = ctk.CTkFrame(cab, fg_color="transparent", height=1)
        der.pack(side="right")
        return der

    # ----------------------------------------------------------------- lateral
    def _construir_lateral(self):
        lat = ctk.CTkFrame(self, fg_color=C["lateral"], corner_radius=0, width=230,
                           border_width=0)
        lat.grid(row=0, column=0, sticky="nsw")
        lat.grid_propagate(False)
        lat.pack_propagate(False)

        marca = ctk.CTkFrame(lat, fg_color="transparent")
        marca.pack(fill="x", padx=18, pady=(22, 24))
        ctk.CTkLabel(marca, text="", image=icono("termometro", C["acento"], 22), width=40,
                     height=40, corner_radius=10, fg_color="#0f3b3a").pack(side="left")
        txt = ctk.CTkFrame(marca, fg_color="transparent")
        txt.pack(side="left", padx=10)
        ctk.CTkLabel(txt, text="ThermoWatch", font=F.s(16, "bold"),
                     text_color=C["texto"]).pack(anchor="w")
        ctk.CTkLabel(txt, text="Almacén · SENATI", font=F.s(11),
                     text_color=C["texto_3"]).pack(anchor="w")

        self.nav = {}
        items = [("monitor", "Monitor en vivo", "monitor"), ("historial", "Historial", "historial"),
                 ("modelo", "Regla vs modelo", "modelo"), ("alertas", "Alertas", "alertas"),
                 ("exportar", "Exportar evidencias", "exportar"), ("config", "Configuración", "config")]
        for clave, texto, ic in items:
            b = ctk.CTkButton(lat, text=texto, anchor="w", height=42, corner_radius=8,
                              font=F.s(14), fg_color="transparent", hover_color=C["boton"],
                              text_color=C["texto_2"], image=icono(ic, C["texto_2"]),
                              compound="left", command=lambda c=clave: self.mostrar(c))
            b.pack(fill="x", padx=12, pady=2)
            self.nav[clave] = (b, ic)
        self.badge_alertas = ctk.CTkLabel(self.nav["alertas"][0], text="0", width=26, height=20,
                                          corner_radius=10, fg_color="#7c2d12",
                                          text_color="#fed7aa", font=F.s(11, "bold"))

        estado = ctk.CTkFrame(lat, fg_color="#0d1b28", corner_radius=10, border_width=1,
                              border_color=C["borde"])
        estado.pack(side="bottom", fill="x", padx=12, pady=16)
        ctk.CTkLabel(estado, text="ESTADO DEL SISTEMA", font=F.s(11, "bold"),
                     text_color=C["texto_3"]).pack(anchor="w", padx=14, pady=(12, 6))
        self.estado_vals = {}
        for clave, etiqueta in [("camara", "Cámara simulada"), ("modelo", "Modelo TFLite"),
                                ("motor", "Motor"), ("latencia", "Inferencia"),
                                ("intervalo", "Intervalo")]:
            f = ctk.CTkFrame(estado, fg_color="transparent")
            f.pack(fill="x", padx=14, pady=2)
            ctk.CTkLabel(f, text=etiqueta, font=F.s(12), text_color=C["texto_2"]).pack(side="left")
            v = ctk.CTkLabel(f, text="—", font=F.m(12), text_color=C["texto"])
            v.pack(side="right")
            self.estado_vals[clave] = v
        ctk.CTkFrame(estado, height=8, fg_color="transparent").pack()

    def mostrar(self, clave):
        for k, (b, ic) in self.nav.items():
            activo = k == clave
            b.configure(fg_color="#12283a" if activo else "transparent",
                        text_color=C["texto"] if activo else C["texto_2"],
                        font=F.s(14, "bold" if activo else "normal"),
                        image=icono(ic, C["acento"] if activo else C["texto_2"]))
        self.pagina_actual = clave
        pagina = self.paginas[clave]
        getattr(pagina, "_parent_frame", pagina).tkraise()
        self._refrescar()

    # ------------------------------------------------------------ pág. monitor
    def _pagina_monitor(self):
        p = self._pagina_base()
        der = self._encabezado(p, "Monitor de temperatura del almacén",
                               f"Almacén central · Regla de alerta ≥ {num(UMBRAL_ALERTA)} °C")
        self.pill = ctk.CTkLabel(der, text="● En vivo", font=F.s(13, "bold"), corner_radius=16,
                                 height=34, fg_color=C["ok_fondo"], text_color=C["ok_texto"])
        self.pill.pack(side="left", padx=(0, 10))
        self.btn_pausa = boton(der, "Pausar", self.alternar_pausa,
                               icono_img=icono("pausa", C["texto"], 14), width=110, height=42)
        self.btn_pausa.pack(side="left", padx=(0, 10))
        boton(der, "Exportar CSV", lambda: self.exportar("historial"), primario=True,
              icono_img=icono("exportar", C["acento_texto"], 15), height=42).pack(side="left")

        # KPIs
        fk = ctk.CTkFrame(p, fg_color="transparent")
        fk.grid(row=1, column=0, sticky="ew", padx=24)
        for i in range(4):
            fk.grid_columnconfigure(i, weight=1, uniform="kpi")
        self.kpi_lect = KPI(fk, "Lecturas de la sesión")
        self.kpi_alert = KPI(fk, "Alertas registradas")
        self.kpi_coin = KPI(fk, "Coincidencia regla / modelo", barra=True)
        self.kpi_dif = KPI(fk, "Diferencias detectadas")
        for i, k in enumerate([self.kpi_lect, self.kpi_alert, self.kpi_coin, self.kpi_dif]):
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))

        # Zonas
        fz = ctk.CTkFrame(p, fg_color="transparent")
        fz.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        self.tarjetas = {}
        for i, z in enumerate(ZONAS):
            fz.grid_columnconfigure(i, weight=1, uniform="zona")
            t = ZonaCard(fz, z)
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 2 else 7))
            self.tarjetas[z] = t

        # Cámara + gráfico
        fm = ctk.CTkFrame(p, fg_color="transparent")
        fm.grid(row=3, column=0, sticky="ew", padx=24)
        fm.grid_columnconfigure(0, weight=0)
        fm.grid_columnconfigure(1, weight=1)

        cam = Panel(fm, "Visión OpenCV · lectura del display")
        cam.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.lbl_frame_info = ctk.CTkLabel(cam.cabecera, text="FRAME 0", font=F.m(11),
                                           text_color=C["texto_3"])
        self.lbl_frame_info.pack(side="right")
        self.lbl_camara = ctk.CTkLabel(cam, text="", width=TAM_CAMARA[0], height=TAM_CAMARA[1],
                                       fg_color="#03080c", corner_radius=8)
        self.lbl_camara.pack(padx=16)
        ctrl = ctk.CTkFrame(cam, fg_color="transparent")
        ctrl.pack(fill="x", padx=16, pady=(12, 0))
        ctrl.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(ctrl, text="Zona", font=F.s(12, "bold"),
                     text_color=C["texto_2"]).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(ctrl, text="Lectura manual (°C)", font=F.s(12, "bold"),
                     text_color=C["texto_2"]).grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.zona_var = ctk.StringVar(value=ROTACION)
        ctk.CTkOptionMenu(ctrl, values=[ROTACION] + ZONAS, variable=self.zona_var, height=40,
                          font=F.s(13), dropdown_font=F.s(13), fg_color=C["fondo"],
                          button_color=C["boton"], button_hover_color=C["boton_hover"],
                          dropdown_fg_color=C["panel"], dropdown_hover_color=C["boton"],
                          text_color=C["texto"]).grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.entrada = ctk.CTkEntry(ctrl, height=40, font=F.m(14), fg_color=C["fondo"],
                                    border_color=C["boton_borde"], text_color=C["texto"],
                                    placeholder_text="Ej. 24,9")
        self.entrada.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(4, 0))
        self.entrada.bind("<Return>", lambda e: self.lectura_manual())
        btns = ctk.CTkFrame(cam, fg_color="transparent")
        btns.pack(fill="x", padx=16, pady=(10, 0))
        btns.grid_columnconfigure((0, 1), weight=1)
        boton(btns, "Registrar lectura", self.lectura_manual).grid(row=0, column=0, sticky="ew")
        boton(btns, "Cargar 5 pruebas", self.cargar_pruebas).grid(row=0, column=1, sticky="ew",
                                                                   padx=(10, 0))
        self.lbl_msg = ctk.CTkLabel(cam, text="Las lecturas manuales y las pruebas usan la zona elegida.",
                                    font=F.s(12), text_color=C["texto_3"], wraplength=440,
                                    justify="left")
        self.lbl_msg.pack(anchor="w", padx=16, pady=(8, 14))

        gra = Panel(fm, "Temperatura por zona")
        gra.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ley = ctk.CTkFrame(gra.cabecera, fg_color="transparent")
        ley.pack(side="right")
        from config import COLOR_ZONA
        for z in ZONAS:
            linea = tk.Canvas(ley, width=14, height=3, bg=C["panel"], highlightthickness=0, bd=0)
            linea.create_rectangle(0, 0, 14, 3, fill=COLOR_ZONA[z], outline="")
            linea.pack(side="left", padx=(10, 5))
            ctk.CTkLabel(ley, text=z, font=F.s(12), text_color=C["texto_2"]).pack(side="left")
        ctk.CTkLabel(ley, text="- - -", font=F.s(12, "bold"),
                     text_color=C["umbral"]).pack(side="left", padx=(12, 5))
        ctk.CTkLabel(ley, text=f"Umbral {num(UMBRAL_ALERTA)}", font=F.s(12),
                     text_color=C["texto_2"]).pack(side="left")
        self.grafico = GraficoZonas(gra, alto=3.6)
        self.grafico.pack(fill="both", expand=True, padx=12)
        self.lbl_nota_graf = ctk.CTkLabel(
            gra, text=f"Últimas {LECTURAS_GRAFICO} lecturas por zona. Los círculos amarillos marcan lecturas "
                 "donde la regla y el modelo no coinciden.",
            font=F.s(12), text_color=C["texto_3"], wraplength=600, justify="left")
        self.lbl_nota_graf.pack(anchor="w", padx=16, pady=(4, 14))

        # Tabla + alertas
        fb = ctk.CTkFrame(p, fg_color="transparent")
        fb.grid(row=4, column=0, sticky="ew", padx=24, pady=(14, 24))
        fb.grid_columnconfigure(0, weight=3)
        fb.grid_columnconfigure(1, weight=2)
        tab = Panel(fb, "Regla vs. predicción TensorFlow Lite")
        tab.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.filtro_tabla = ctk.CTkSegmentedButton(
            tab.cabecera, values=["Todas", "Solo alertas", "Solo diferencias"],
            command=lambda _: self._refrescar(), font=F.s(12), height=30,
            fg_color=C["fondo"], selected_color=C["boton_hover"],
            selected_hover_color=C["boton_hover"], unselected_color=C["fondo"],
            unselected_hover_color=C["boton"], text_color=C["texto"])
        self.filtro_tabla.set("Todas")
        self.filtro_tabla.pack(side="right")
        self.tabla = TablaLecturas(tab, alto=7)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        ale = Panel(fb, "Registro de alertas")
        ale.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.lista_alertas = ListaAlertas(ale, maximo=4)
        self.lista_alertas.pack(fill="both", expand=True, padx=16)
        ab = ctk.CTkFrame(ale, fg_color="transparent")
        ab.pack(fill="x", padx=16, pady=(8, 16), side="bottom")
        ab.grid_columnconfigure((0, 1), weight=1)
        boton(ab, "Exportar diferencias", lambda: self.exportar("diferencias")).grid(
            row=0, column=0, sticky="ew")
        boton(ab, "Abrir tablero HTML", self.abrir_tablero).grid(row=0, column=1, sticky="ew",
                                                                 padx=(8, 0))
        return p

    # ----------------------------------------------------------- pág. historial
    def _pagina_historial(self):
        p = self._pagina_base()
        der = self._encabezado(p, "Historial de lecturas", "Todas las lecturas de esta sesión")
        boton(der, "Exportar vista actual", lambda: self.exportar("vista"), primario=True,
              icono_img=icono("exportar", C["acento_texto"], 15), height=42).pack(side="left")
        pan = Panel(p)
        pan.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 24))
        filtros = ctk.CTkFrame(pan, fg_color="transparent")
        filtros.pack(fill="x", padx=16, pady=14)
        ctk.CTkLabel(filtros, text="Zona", font=F.s(13, "bold"),
                     text_color=C["texto_2"]).pack(side="left", padx=(0, 8))
        self.h_zona = ctk.StringVar(value="Todas")
        ctk.CTkOptionMenu(filtros, values=["Todas"] + ZONAS, variable=self.h_zona,
                          command=lambda _: self._refrescar(), height=36, font=F.s(13),
                          fg_color=C["fondo"], button_color=C["boton"],
                          button_hover_color=C["boton_hover"], dropdown_fg_color=C["panel"],
                          text_color=C["texto"]).pack(side="left", padx=(0, 18))
        self.h_alertas = ctk.BooleanVar()
        self.h_difs = ctk.BooleanVar()
        for texto, var in [("Solo alertas", self.h_alertas), ("Solo diferencias", self.h_difs)]:
            ctk.CTkCheckBox(filtros, text=texto, variable=var, command=self._refrescar,
                            font=F.s(13), text_color=C["texto"], fg_color=C["acento"],
                            hover_color=C["acento_hover"], border_color=C["boton_borde"],
                            checkmark_color=C["acento_texto"]).pack(side="left", padx=(0, 18))
        self.h_cuenta = ctk.CTkLabel(filtros, text="", font=F.s(13), text_color=C["texto_3"])
        self.h_cuenta.pack(side="right")
        self.h_tabla = TablaLecturas(pan, alto=20, con_fecha=True)
        self.h_tabla.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        return p

    # -------------------------------------------------------------- pág. modelo
    def _pagina_modelo(self):
        p = self._pagina_base()
        self._encabezado(p, "Regla vs. modelo TensorFlow Lite",
                         "Comparación de la regla de 25,0 °C con la predicción del modelo")
        fk = ctk.CTkFrame(p, fg_color="transparent")
        fk.grid(row=1, column=0, sticky="ew", padx=24)
        for i in range(4):
            fk.grid_columnconfigure(i, weight=1, uniform="k2")
        self.m_coin = KPI(fk, "Coincidencia", barra=True)
        self.m_dif = KPI(fk, "Diferencias")
        self.m_regla = KPI(fk, "Umbral de la regla")
        self.m_umbral = KPI(fk, "Umbral aprendido por el modelo")
        for i, k in enumerate([self.m_coin, self.m_dif, self.m_regla, self.m_umbral]):
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))

        cur = Panel(p, "Probabilidad de alerta según la temperatura")
        cur.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        self.curva = GraficoCurva(cur)
        self.curva.pack(fill="both", expand=True, padx=12)
        self.m_explica = ctk.CTkLabel(cur, text="", font=F.s(13), text_color=C["texto_2"],
                                      wraplength=1000, justify="left")
        self.m_explica.pack(anchor="w", padx=16, pady=(6, 16))

        dif = Panel(p, "Lecturas con diferencia (evidencia para el informe)")
        dif.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 24))
        boton(dif.cabecera, "Exportar diferencias", lambda: self.exportar("diferencias"),
              height=34).pack(side="right")
        self.m_tabla = TablaLecturas(dif, alto=8, con_fecha=True)
        self.m_tabla.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self._curva_cache = None
        return p

    # ------------------------------------------------------------- pág. alertas
    def _pagina_alertas(self):
        p = self._pagina_base()
        der = self._encabezado(p, "Alertas", "Zona, hora y temperatura de cada alerta (≥ 25,0 °C)")
        boton(der, "Exportar solo alertas", lambda: self.exportar("alertas"), primario=True,
              icono_img=icono("exportar", C["acento_texto"], 15), height=42).pack(side="left")
        fk = ctk.CTkFrame(p, fg_color="transparent")
        fk.grid(row=1, column=0, sticky="ew", padx=24)
        self.a_kpis = {}
        for i, z in enumerate(ZONAS):
            fk.grid_columnconfigure(i, weight=1, uniform="k3")
            k = KPI(fk, f"Alertas en {z}")
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 2 else 7))
            self.a_kpis[z] = k
        pan = Panel(p, "Registro completo")
        pan.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        self.a_lista = ListaAlertas(pan, maximo=60, ancho_texto=900)
        self.a_lista.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        return p

    # ------------------------------------------------------------ pág. exportar
    def _pagina_exportar(self):
        p = self._pagina_base()
        self._encabezado(p, "Exportar evidencias", f"Los archivos se guardan en: {DIR_SALIDAS}")
        f = ctk.CTkFrame(p, fg_color="transparent")
        f.grid(row=1, column=0, sticky="ew", padx=24)
        f.grid_columnconfigure((0, 1, 2), weight=1, uniform="e")
        opciones = [
            ("historial", "Historial completo", "Todas las lecturas con regla, modelo y lectura OpenCV."),
            ("alertas", "Solo alertas", "Lecturas desde 25,0 °C: zona, hora y temperatura."),
            ("diferencias", "Solo diferencias", "Lecturas donde la regla y el modelo no coinciden."),
        ]
        for i, (clave, titulo, desc) in enumerate(opciones):
            c = Panel(f, titulo)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 2 else 7))
            ctk.CTkLabel(c, text=desc, font=F.s(13), text_color=C["texto_2"], wraplength=300,
                         justify="left").pack(anchor="w", padx=16)
            boton(c, "Exportar CSV", lambda k=clave: self.exportar(k), primario=(i == 0)).pack(
                anchor="w", padx=16, pady=16)
        otros = Panel(p, "Otras acciones")
        otros.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        fila = ctk.CTkFrame(otros, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=(0, 10))
        boton(fila, "Abrir carpeta de salidas", self.abrir_salidas).pack(side="left", padx=(0, 10))
        boton(fila, "Abrir tablero HTML de la clase", self.abrir_tablero).pack(side="left")
        ctk.CTkLabel(otros, text=f"Respaldo automático de la sesión: {RUTA_SESION.name} "
                                 "(se escribe una fila por cada lectura).",
                     font=F.s(12), text_color=C["texto_3"]).pack(anchor="w", padx=16, pady=(0, 16))
        self.lbl_ultimo_export = ctk.CTkLabel(otros, text="", font=F.s(12),
                                              text_color=C["acento_hover"])
        self.lbl_ultimo_export.pack(anchor="w", padx=16, pady=(0, 14))
        return p

    # -------------------------------------------------------------- pág. config
    def _pagina_config(self):
        p = self._pagina_base()
        self._encabezado(p, "Configuración", "Ajustes de la simulación y del tablero")
        sim = Panel(p, "Simulación")
        sim.grid(row=1, column=0, sticky="ew", padx=24)
        f = ctk.CTkFrame(sim, fg_color="transparent")
        f.pack(fill="x", padx=16, pady=(0, 16))
        ctk.CTkLabel(f, text="Intervalo entre lecturas", font=F.s(13),
                     text_color=C["texto_2"]).pack(side="left", padx=(0, 12))
        self.seg_intervalo = ctk.CTkSegmentedButton(
            f, values=["1 s", "2 s", "5 s"], command=self._cambiar_intervalo, font=F.s(13),
            height=34, selected_color=C["acento"], selected_hover_color=C["acento_hover"],
            unselected_color=C["boton"], unselected_hover_color=C["boton_hover"],
            text_color=C["texto"])
        self.seg_intervalo.set(f"{self.intervalo // 1000} s")
        self.seg_intervalo.pack(side="left")
        boton(f, "Reiniciar sesión", self.reiniciar).pack(side="right")

        tab = Panel(p, "Tablero HTML de la clase")
        tab.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        self.lbl_tablero = ctk.CTkLabel(tab, text="", font=F.s(13), text_color=C["texto_2"],
                                        wraplength=900, justify="left")
        self.lbl_tablero.pack(anchor="w", padx=16)
        fb = ctk.CTkFrame(tab, fg_color="transparent")
        fb.pack(fill="x", padx=16, pady=16)
        boton(fb, "Elegir archivo HTML…", self.elegir_tablero).pack(side="left", padx=(0, 10))
        boton(fb, "Abrir tablero", self.abrir_tablero).pack(side="left")

        mod = Panel(p, "Modelo TensorFlow Lite")
        mod.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 24))
        if self.modelo.disponible:
            txt = (f"Archivo: {self.modelo.ruta}\nMotor: {self.modelo.motor}\n"
                   f"Umbral aprendido (P = 0,5): {num(self.modelo.umbral_aprendido, 2)} °C\n"
                   "Para volver a entrenarlo: python entrenar_modelo.py")
        else:
            txt = f"No se pudo cargar el modelo.\n{self.modelo.error}"
        ctk.CTkLabel(mod, text=txt, font=F.m(12), text_color=C["texto_2"],
                     justify="left").pack(anchor="w", padx=16, pady=(0, 16))
        return p

    # =============================================================== lógica
    def _ciclo(self):
        if self.cola_pruebas:
            zona, valor = self.cola_pruebas.pop(0)
            self.procesar(zona, valor, "prueba")
            self._job = self.after(700, self._ciclo)
            return
        if not self.pausado:
            zona = self.zona_var.get()
            if zona == ROTACION:
                zona = self.sim.siguiente_zona()
            self.procesar(zona, self.sim.leer(zona), "simulada")
        self._job = self.after(self.intervalo, self._ciclo)

    def procesar(self, zona, valor, origen):
        """Cámara simulada -> lectura OpenCV -> regla + modelo -> registro."""
        ahora = datetime.now()
        frame = vision.generar_frame(valor, zona, ahora.strftime("%H:%M:%S"), self.rnd)
        leido, conf, roi = vision.leer_display(frame)
        temp = leido if leido is not None else valor
        regla = estado_por_regla(temp)
        prob = self.modelo.probabilidad(temp)
        est_modelo = self.modelo.estado(prob)
        lectura = Lectura(ahora, zona, temp, valor, conf, regla, est_modelo, prob, origen)
        self.historial.agregar(lectura)
        self._poner_frame(vision.anotar_frame(frame, roi, leido, conf, regla, est_modelo,
                                              0.0 if prob != prob else prob))
        self.lbl_frame_info.configure(text=f"FRAME {len(self.historial.lecturas)} · {zona.upper()}")
        self._refrescar()

    def _poner_frame(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        self._img_cam = ctk.CTkImage(light_image=img, dark_image=img, size=TAM_CAMARA)
        self.lbl_camara.configure(image=self._img_cam)

    def _mostrar_frame_inicial(self):
        img = np.full((vision.ALTO, vision.ANCHO, 3), (12, 8, 3), np.uint8)
        cv2.putText(img, "Esperando primera lectura...", (170, 185), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (181, 163, 142), 1, cv2.LINE_AA)
        self._poner_frame(img)

    # ---------------------------------------------------------- acciones
    def alternar_pausa(self):
        self.pausado = not self.pausado
        if self.pausado:
            self.btn_pausa.configure(text="Reanudar", image=icono("play", C["texto"], 13))
        else:
            self.btn_pausa.configure(text="Pausar", image=icono("pausa", C["texto"], 14))
        self._refrescar()

    def _zona_elegida(self):
        zona = self.zona_var.get()
        if zona == ROTACION:
            self.lbl_msg.configure(text="Elige una zona en la lista para registrar lecturas "
                                        "manuales o cargar las pruebas.", text_color=C["alerta_texto"])
            return None
        return zona

    def lectura_manual(self):
        zona = self._zona_elegida()
        if not zona:
            return
        texto = self.entrada.get().strip().replace(",", ".")
        try:
            valor = round(float(texto), 1)
            if not 0 <= valor <= 60:
                raise ValueError
        except ValueError:
            self.lbl_msg.configure(text="Escribe una temperatura válida entre 0 y 60 °C "
                                        "(puedes usar coma o punto).", text_color=C["alerta_texto"])
            return
        self.procesar(zona, valor, "manual")
        self.entrada.delete(0, "end")
        self.lbl_msg.configure(text=f"Lectura manual registrada en {zona}: {num(valor)} °C.",
                               text_color=C["acento_hover"])

    def cargar_pruebas(self):
        zona = self._zona_elegida()
        if not zona:
            return
        self.cola_pruebas.extend((zona, v) for v in PRUEBAS)
        valores = "; ".join(num(v) for v in PRUEBAS)
        self.lbl_msg.configure(text=f"Cargando pruebas en {zona}: {valores} °C.",
                               text_color=C["acento_hover"])
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(100, self._ciclo)

    def exportar(self, tipo):
        h = self.historial
        if tipo == "historial":
            datos, nombre = h.lecturas, "historial"
        elif tipo == "alertas":
            datos, nombre = h.filtrar(solo_alertas=True), "alertas"
        elif tipo == "diferencias":
            datos, nombre = h.filtrar(solo_diferencias=True), "diferencias"
        else:
            datos, nombre = self._filtro_historial(), "historial_filtrado"
        if not datos:
            self.toast("No hay lecturas para exportar todavía.", error=True)
            return
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta = Historial.exportar(datos, DIR_SALIDAS / f"{nombre}_{marca}.csv")
        self.toast(f"CSV guardado: {ruta.name} ({len(datos)} lecturas)")
        self.lbl_ultimo_export.configure(text=f"Último archivo: {ruta}")

    def abrir_salidas(self):
        DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
        abrir_ruta(DIR_SALIDAS)

    def elegir_tablero(self):
        ruta = filedialog.askopenfilename(title="Elige el tablero HTML de la clase",
                                          filetypes=[("Página HTML", "*.html *.htm")])
        if ruta:
            self.ajustes["ruta_tablero"] = ruta
            self._guardar_ajustes()
            self._refrescar()
        return ruta

    def abrir_tablero(self):
        ruta = self.ajustes.get("ruta_tablero")
        if not ruta or not Path(ruta).exists():
            ruta = self.elegir_tablero()
            if not ruta:
                return
        webbrowser.open(Path(ruta).resolve().as_uri())

    def _cambiar_intervalo(self, valor):
        self.intervalo = int(valor.split()[0]) * 1000
        self.ajustes["intervalo_ms"] = self.intervalo
        self._guardar_ajustes()
        self._refrescar()

    def reiniciar(self):
        self.historial = Historial(RUTA_SESION)
        self.cola_pruebas.clear()
        self._mostrar_frame_inicial()
        self.toast("Sesión reiniciada.")
        self._refrescar()

    def toast(self, texto, error=False, ms=4000):
        self.toast_lbl.configure(text=f"   {texto}   ",
                                 fg_color="#7c2d12" if error else "#0f3b3a",
                                 text_color="#fed7aa" if error else C["acento_hover"])
        self.toast_lbl.place(relx=0.99, rely=0.985, anchor="se")
        self.toast_lbl.lift()
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(ms, self.toast_lbl.place_forget)

    # ------------------------------------------------------------- refresco
    def _filtro_historial(self):
        zona = self.h_zona.get()
        return self.historial.filtrar(zona=None if zona == "Todas" else zona,
                                      solo_alertas=self.h_alertas.get(),
                                      solo_diferencias=self.h_difs.get())

    def _refrescar(self):
        h = self.historial
        st = h.estadisticas()
        self._refrescar_estado(st)
        pag = getattr(self, "pagina_actual", "monitor")
        if pag == "monitor":
            self._refrescar_monitor(st)
        elif pag == "historial":
            datos = self._filtro_historial()
            self.h_cuenta.configure(text=f"{len(datos)} de {st['total']} lecturas")
            self.h_tabla.poner(datos, limite=500)
        elif pag == "modelo":
            self._refrescar_modelo(st)
        elif pag == "alertas":
            for z in ZONAS:
                n = sum(1 for l in h.de_zona(z) if l.estado_regla == "ALERTA")
                activa = z in st["activas"]
                self.a_kpis[z].poner(str(n), "Alerta activa" if activa else "Sin alerta activa",
                                     color=C["alerta"] if activa else None, alerta=activa)
            self.a_lista.poner(h.eventos_alerta())
        elif pag == "config":
            ruta = self.ajustes.get("ruta_tablero")
            self.lbl_tablero.configure(
                text=f"Archivo elegido: {ruta}" if ruta else
                "Todavía no eliges el archivo. Usa el tablero HTML que les dio el instructor.")

    def _refrescar_estado(self, st):
        ev = self.estado_vals
        ev["camara"].configure(text="Pausada" if self.pausado else "Activa",
                               text_color=C["diferencia"] if self.pausado else C["ok"])
        ok = self.modelo.disponible
        ev["modelo"].configure(text="Cargado" if ok else "Error",
                               text_color=C["ok"] if ok else C["umbral"])
        motor = (self.modelo.motor or "—").split(" ")[0]
        ev["motor"].configure(text=motor)
        ev["latencia"].configure(text=f"{num(self.modelo.ultima_latencia_ms, 2)} ms")
        ev["intervalo"].configure(text=f"{self.intervalo // 1000} s")
        n = st["alertas"]
        if n:
            self.badge_alertas.configure(text=str(n))
            self.badge_alertas.place(relx=0.94, rely=0.5, anchor="e")
        else:
            self.badge_alertas.place_forget()

    def _refrescar_monitor(self, st):
        h = self.historial
        if self.pausado:
            self.pill.configure(text="  ❚❚ Pausado  ", fg_color=C["diferencia_fondo"],
                                text_color=C["diferencia"])
        else:
            self.pill.configure(text=f"  ● En vivo · {datetime.now():%H:%M:%S}  ",
                                fg_color=C["ok_fondo"], text_color=C["ok_texto"])
        pz = st["por_zona"]
        self.kpi_lect.poner(str(st["total"]), " · ".join(f"{z[:3]}. {pz[z]}" for z in ZONAS))
        activas = st["activas"]
        nota = (f"{len(activas)} activa{'s' if len(activas) != 1 else ''} · " + ", ".join(activas)
                if activas else "Ninguna activa")
        self.kpi_alert.poner(str(st["alertas"]), nota, color=C["alerta"] if activas else None,
                             alerta=bool(activas))
        self.kpi_coin.poner(f"{num(st['pct'])} %" if st["total"] else "—", color=C["acento_hover"])
        self.kpi_coin.barra.set(st["pct"] / 100)
        u = st["ultima_dif"]
        self.kpi_dif.poner(str(st["diferencias"]),
                           f"Última: {u.hora} · {u.zona}" if u else "Sin diferencias",
                           color=C["diferencia"] if u else None)
        for z, tarjeta in self.tarjetas.items():
            tarjeta.actualizar(h.ultima(z), h.de_zona(z, 12))
        self.grafico.poner({z: h.de_zona(z, LECTURAS_GRAFICO) for z in ZONAS})
        filtro = self.filtro_tabla.get()
        datos = h.filtrar(solo_alertas=filtro == "Solo alertas",
                          solo_diferencias=filtro == "Solo diferencias")
        self.tabla.poner(datos, limite=60)
        self.lista_alertas.poner(h.eventos_alerta())

    def _refrescar_modelo(self, st):
        self.m_coin.poner(f"{num(st['pct'])} %" if st["total"] else "—", color=C["acento_hover"])
        self.m_coin.barra.set(st["pct"] / 100)
        self.m_dif.poner(str(st["diferencias"]), f"de {st['total']} lecturas",
                         color=C["diferencia"] if st["diferencias"] else None)
        self.m_regla.poner(f"{num(UMBRAL_ALERTA, 2)} °C", "Temperatura ≥ umbral = ALERTA")
        um = self.modelo.umbral_aprendido
        self.m_umbral.poner(f"{num(um, 2)} °C" if um else "—", "Donde P(alerta) = 0,5",
                            color=C["acento_hover"])
        if self.modelo.disponible:
            if self._curva_cache is None:
                self._curva_cache = self.modelo.curva()
            ts, ps = self._curva_cache
            self.curva.poner(ts, ps, um, self.historial.lecturas)
            if um:
                if um > UMBRAL_ALERTA:
                    zona_gris = (f"entre {num(UMBRAL_ALERTA)} y {num(um, 2)} °C la regla marca "
                                 "ALERTA pero el modelo todavía predice NORMAL")
                elif um < UMBRAL_ALERTA:
                    zona_gris = (f"entre {num(um, 2)} y {num(UMBRAL_ALERTA)} °C el modelo ya "
                                 "predice ALERTA aunque la regla marque NORMAL")
                else:
                    zona_gris = "el modelo y la regla cortan en el mismo punto"
                self.m_explica.configure(
                    text=f"El modelo aprendió su umbral en {num(um, 2)} °C, muy cerca de la regla "
                         f"de {num(UMBRAL_ALERTA)} °C. Por eso las diferencias aparecen solo cerca "
                         f"del umbral: {zona_gris}. Lejos de 25 °C ambos coinciden siempre.")
        self.m_tabla.poner(self.historial.filtrar(solo_diferencias=True))
