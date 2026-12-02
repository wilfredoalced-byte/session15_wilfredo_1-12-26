"""Historial de lecturas, estadísticas, alertas y exportación a CSV."""
import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from config import ZONAS

CAMPOS_CSV = ["fecha_hora", "zona", "temperatura_c", "estado_regla", "estado_modelo",
              "prob_alerta_modelo", "coincide", "lectura_opencv", "confianza_opencv", "origen"]


@dataclass
class Lectura:
    fecha_hora: datetime
    zona: str
    temperatura: float          # temperatura que leyó OpenCV (la que usa el sistema)
    valor_real: float           # valor que mostró el display simulado
    confianza: float            # confianza de la lectura OpenCV
    estado_regla: str
    estado_modelo: str
    prob: float
    origen: str                 # simulada | manual | prueba

    @property
    def coincide(self):
        return self.estado_regla == self.estado_modelo

    @property
    def hora(self):
        return self.fecha_hora.strftime("%H:%M:%S")

    def fila_csv(self):
        return {
            "fecha_hora": self.fecha_hora.strftime("%Y-%m-%d %H:%M:%S"),
            "zona": self.zona,
            "temperatura_c": f"{self.temperatura:.1f}",
            "estado_regla": self.estado_regla,
            "estado_modelo": self.estado_modelo,
            "prob_alerta_modelo": "" if self.prob != self.prob else f"{self.prob:.4f}",
            "coincide": "SI" if self.coincide else "NO",
            "lectura_opencv": f"{self.temperatura:.1f}",
            "confianza_opencv": f"{self.confianza:.3f}",
            "origen": self.origen,
        }


class Historial:
    def __init__(self, ruta_sesion: Path | None = None):
        self.lecturas: list[Lectura] = []
        self.ruta_sesion = ruta_sesion
        if ruta_sesion:
            ruta_sesion.parent.mkdir(parents=True, exist_ok=True)
            with open(ruta_sesion, "w", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, CAMPOS_CSV).writeheader()

    def agregar(self, lectura: Lectura):
        self.lecturas.append(lectura)
        if self.ruta_sesion:   # respaldo continuo por si se cierra el programa
            with open(self.ruta_sesion, "a", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, CAMPOS_CSV).writerow(lectura.fila_csv())

    def limpiar(self):
        self.lecturas.clear()

    # --- consultas ---------------------------------------------------------
    def ultima(self, zona):
        for l in reversed(self.lecturas):
            if l.zona == zona:
                return l
        return None

    def de_zona(self, zona, n=None):
        datos = [l for l in self.lecturas if l.zona == zona]
        return datos[-n:] if n else datos

    def filtrar(self, zona=None, solo_alertas=False, solo_diferencias=False):
        res = self.lecturas
        if zona and zona in ZONAS:
            res = [l for l in res if l.zona == zona]
        if solo_alertas:
            res = [l for l in res if l.estado_regla == "ALERTA"]
        if solo_diferencias:
            res = [l for l in res if not l.coincide]
        return res

    def estadisticas(self):
        total = len(self.lecturas)
        coinciden = sum(1 for l in self.lecturas if l.coincide)
        alertas = sum(1 for l in self.lecturas if l.estado_regla == "ALERTA")
        diferencias = [l for l in self.lecturas if not l.coincide]
        activas = [z for z in ZONAS if (u := self.ultima(z)) and u.estado_regla == "ALERTA"]
        return {
            "total": total,
            "por_zona": {z: len(self.de_zona(z)) for z in ZONAS},
            "alertas": alertas,
            "activas": activas,
            "coinciden": coinciden,
            "pct": (coinciden / total * 100) if total else 0.0,
            "diferencias": len(diferencias),
            "ultima_dif": diferencias[-1] if diferencias else None,
        }

    def eventos_alerta(self):
        """Alertas por regla, la más reciente primero, con su estado actual."""
        eventos = []
        for i, l in enumerate(self.lecturas):
            if l.estado_regla != "ALERTA":
                continue
            siguiente = next((x for x in self.lecturas[i + 1:] if x.zona == l.zona), None)
            if siguiente is None:
                estado = "Activa"
            elif siguiente.estado_regla == "NORMAL":
                estado = f"Normalizada a las {siguiente.hora}"
            else:
                estado = "Continúa"
            eventos.append((l, estado))
        return list(reversed(eventos))

    # --- exportación ---------------------------------------------------------
    @staticmethod
    def exportar(lecturas, ruta: Path):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, CAMPOS_CSV)
            w.writeheader()
            for l in lecturas:
                w.writerow(l.fila_csv())
        return ruta
