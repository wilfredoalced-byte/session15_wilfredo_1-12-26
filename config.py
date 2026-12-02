"""Configuración general del monitor de temperatura del almacén."""
from pathlib import Path

# --- Reglas del ejercicio -------------------------------------------------
UMBRAL_ALERTA = 25.0          # °C: desde este valor se espera ALERTA
ZONAS = ["Recepción", "Almacenamiento", "Despacho"]
PRUEBAS = [23.0, 24.9, 25.0, 25.1, 25.3]   # las cinco pruebas de la actividad
INTERVALO_MS = 2000           # tiempo entre lecturas simuladas
LECTURAS_GRAFICO = 20         # últimas lecturas por zona en el gráfico

# --- Rutas ----------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
RUTA_MODELO = BASE_DIR / "modelo" / "modelo_temp.tflite"
DIR_SALIDAS = BASE_DIR / "salidas"
RUTA_SESION = DIR_SALIDAS / "lecturas_sesion.csv"
RUTA_AJUSTES = BASE_DIR / "ajustes.json"

# --- Paleta (igual a la propuesta aprobada) -------------------------------
C = {
    "fondo": "#0b1520",
    "lateral": "#08111a",
    "panel": "#0f1d2a",
    "panel_alerta": "#1a1310",
    "borde": "#1c2c3b",
    "borde_alerta": "#7c3a17",
    "boton": "#12283a",
    "boton_borde": "#24405a",
    "boton_hover": "#1a3850",
    "texto": "#e6edf3",
    "texto_2": "#a9bccb",
    "texto_3": "#8ea3b5",
    "acento": "#2dd4bf",
    "acento_hover": "#5eead4",
    "acento_texto": "#04201d",
    "ok": "#4ade80",
    "ok_texto": "#86efac",
    "ok_fondo": "#0c2219",
    "ok_borde": "#1f4d3a",
    "alerta": "#fb923c",
    "alerta_fuerte": "#ea580c",
    "alerta_texto": "#fdba74",
    "diferencia": "#fcd34d",
    "diferencia_fondo": "#221c0a",
    "umbral": "#f87171",
}
COLOR_ZONA = {"Recepción": "#2dd4bf", "Almacenamiento": "#fbbf24", "Despacho": "#a78bfa"}
