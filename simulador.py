"""Genera lecturas de temperatura simuladas para cada zona del almacén.

Cada zona sigue un "paseo aleatorio" que vuelve poco a poco a su temperatura
típica. Almacenamiento trabaja cerca del umbral, por eso es la zona que más
alertas genera; Despacho tiene picos ocasionales (puertas abiertas).
"""
import random

from config import ZONAS


class SimuladorLecturas:
    PERFIL = {
        # zona: (temperatura típica, variación por paso, prob. de pico)
        "Recepción": (24.2, 0.25, 0.04),
        "Almacenamiento": (24.9, 0.20, 0.03),
        "Despacho": (23.4, 0.25, 0.06),
    }

    def __init__(self, semilla=None):
        self._rnd = random.Random(semilla)
        self._actual = {z: self.PERFIL[z][0] for z in ZONAS}
        self._indice = 0

    def siguiente_zona(self):
        """Zona que toca leer en modo rotación automática."""
        zona = ZONAS[self._indice % len(ZONAS)]
        self._indice += 1
        return zona

    def leer(self, zona):
        tipica, paso, prob_pico = self.PERFIL[zona]
        t = self._actual[zona]
        t += self._rnd.gauss(0, paso) + 0.25 * (tipica - t)
        if self._rnd.random() < prob_pico:
            t += self._rnd.uniform(0.8, 1.6)
        t = max(18.0, min(30.0, t))
        self._actual[zona] = t
        return round(t, 1)
