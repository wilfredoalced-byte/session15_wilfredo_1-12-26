"""Visión por computadora con OpenCV.

1. ``generar_frame`` dibuja lo que vería una cámara apuntando al display
   digital del termómetro de la zona (con ruido, como una cámara real).
2. ``leer_display`` lee la temperatura de esa imagen: aísla los dígitos
   ámbar por color (HSV), los separa por contornos y reconoce cada uno por
   comparación con plantillas (template matching).
3. ``anotar_frame`` dibuja sobre la imagen el recuadro ROI y los resultados.
"""
import cv2
import numpy as np

ANCHO, ALTO = 640, 360
FUENTE = cv2.FONT_HERSHEY_DUPLEX
ESCALA, GROSOR = 2.6, 5
COLOR_DIGITO = (60, 146, 251)          # BGR del ámbar #fb923c
TAM_PLANTILLA = (24, 36)               # ancho, alto

# Rango HSV del ámbar de los dígitos (OpenCV: H 0-180)
HSV_MIN = np.array([5, 120, 170])
HSV_MAX = np.array([25, 255, 255])


def _recortar(binaria):
    pts = cv2.findNonZero(binaria)
    x, y, w, h = cv2.boundingRect(pts)
    return binaria[y:y + h, x:x + w]


def _crear_plantillas():
    plantillas = {}
    for d in "0123456789":
        lienzo = np.zeros((120, 100), np.uint8)
        cv2.putText(lienzo, d, (10, 95), FUENTE, ESCALA, 255, GROSOR, cv2.LINE_AA)
        _, b = cv2.threshold(lienzo, 127, 255, cv2.THRESH_BINARY)
        plantillas[d] = cv2.resize(_recortar(b), TAM_PLANTILLA, interpolation=cv2.INTER_AREA)
    return plantillas


PLANTILLAS = _crear_plantillas()


# ---------------------------------------------------------------------------
def generar_frame(temperatura, zona, hora, rnd=None):
    """Imagen BGR simulada de la cámara frente al display."""
    rnd = rnd or np.random.default_rng()
    img = np.full((ALTO, ANCHO, 3), (12, 8, 3), np.uint8)

    # Panel del display (verde muy oscuro)
    cv2.rectangle(img, (170, 105), (470, 255), (18, 26, 14), -1)
    cv2.rectangle(img, (170, 105), (470, 255), (36, 51, 28), 2)

    texto = f"{temperatura:.1f}"
    (tw, th), _ = cv2.getTextSize(texto, FUENTE, ESCALA, GROSOR)
    x0 = 300 - tw // 2 - 18
    y0 = 180 + th // 2
    cv2.putText(img, texto, (x0, y0), FUENTE, ESCALA, COLOR_DIGITO, GROSOR, cv2.LINE_AA)
    # "°C" en ámbar apagado: no entra en el rango de color de los dígitos
    cv2.circle(img, (x0 + tw + 10, y0 - th + 6), 5, (30, 75, 125), 2, cv2.LINE_AA)
    cv2.putText(img, "C", (x0 + tw + 18, y0), FUENTE, 1.0, (30, 75, 125), 2, cv2.LINE_AA)

    # HUD de cámara
    gris = (104, 83, 59)
    for (x, y, dx, dy) in [(12, 12, 1, 1), (ANCHO - 12, 12, -1, 1),
                           (12, ALTO - 12, 1, -1), (ANCHO - 12, ALTO - 12, -1, -1)]:
        cv2.line(img, (x, y), (x + 22 * dx, y), gris, 2)
        cv2.line(img, (x, y), (x, y + 22 * dy), gris, 2)
    cv2.circle(img, (46, 30), 5, (113, 113, 248), -1)
    cv2.putText(img, "REC", (56, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (113, 113, 248), 1, cv2.LINE_AA)
    etiqueta = f"CAM-{zona[:3].upper()} | {hora}"
    (ew, _), _ = cv2.getTextSize(etiqueta, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    cv2.putText(img, etiqueta, (ANCHO - 44 - ew, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (181, 163, 142), 1, cv2.LINE_AA)

    # Ruido de sensor y un leve desenfoque
    ruido = rnd.normal(0, 5, img.shape)
    img = np.clip(img.astype(np.int16) + ruido, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(img, (3, 3), 0)


def leer_display(frame):
    """Devuelve (temperatura | None, confianza 0-1, roi (x, y, w, h) | None)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mascara = cv2.inRange(hsv, HSV_MIN, HSV_MAX)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cajas = [cv2.boundingRect(c) for c in contornos if cv2.contourArea(c) > 12]
    if not cajas:
        return None, 0.0, None
    cajas.sort(key=lambda b: b[0])
    alto_max = max(h for _, _, _, h in cajas)

    texto, puntajes = "", []
    for (x, y, w, h) in cajas:
        if h < 0.35 * alto_max:          # blob pequeño = punto decimal
            texto += "."
            continue
        recorte = cv2.resize(mascara[y:y + h, x:x + w], TAM_PLANTILLA, interpolation=cv2.INTER_AREA)
        mejor, mejor_p = None, -1.0
        for d, plantilla in PLANTILLAS.items():
            p = float(cv2.matchTemplate(recorte, plantilla, cv2.TM_CCOEFF_NORMED)[0, 0])
            if p > mejor_p:
                mejor, mejor_p = d, p
        texto += mejor
        puntajes.append(mejor_p)

    xs = [b[0] for b in cajas]; ys = [b[1] for b in cajas]
    xe = [b[0] + b[2] for b in cajas]; ye = [b[1] + b[3] for b in cajas]
    roi = (min(xs) - 10, min(ys) - 10, max(xe) - min(xs) + 20, max(ye) - min(ys) + 20)
    try:
        valor = float(texto)
    except ValueError:
        return None, 0.0, roi
    confianza = max(0.0, min(puntajes)) if puntajes else 0.0
    return valor, confianza, roi


def anotar_frame(frame, roi, valor, confianza, estado_regla, estado_modelo, prob):
    """Dibuja el ROI y los resultados sobre una copia del frame."""
    img = frame.copy()
    teal = (191, 212, 45)
    if roi:
        x, y, w, h = roi
        cv2.rectangle(img, (x, y), (x + w, y + h), teal, 2)
        etiqueta = f"ROI {w}x{h}  conf {confianza:.2f}".replace(".", ",")
        (ew, eh), _ = cv2.getTextSize(etiqueta, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        cv2.rectangle(img, (x - 1, y - eh - 10), (x + ew + 10, y), teal, -1)
        cv2.putText(img, etiqueta, (x + 4, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (29, 32, 4), 1, cv2.LINE_AA)
    lectura = "SIN LECTURA" if valor is None else f"LECTURA {valor:.1f}".replace(".", ",")
    color_r = (60, 146, 251) if estado_regla == "ALERTA" else (172, 239, 134)
    color_m = (60, 146, 251) if estado_modelo == "ALERTA" else (172, 239, 134)
    cv2.putText(img, f"REGLA > {estado_regla}", (44, ALTO - 30), cv2.FONT_HERSHEY_SIMPLEX,
                0.48, color_r, 1, cv2.LINE_AA)
    txt_m = f"MODELO > {estado_modelo} {prob:.2f}".replace(".", ",")
    (mw, _), _ = cv2.getTextSize(txt_m, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
    cv2.putText(img, txt_m, (ANCHO - 44 - mw, ALTO - 30), cv2.FONT_HERSHEY_SIMPLEX,
                0.48, color_m, 1, cv2.LINE_AA)
    (lw, _), _ = cv2.getTextSize(lectura, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
    cv2.putText(img, lectura, (ANCHO // 2 - lw // 2, ALTO - 30), cv2.FONT_HERSHEY_SIMPLEX,
                0.48, (243, 237, 230), 1, cv2.LINE_AA)
    return img
