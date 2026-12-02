# ThermoWatch · Monitor de temperatura del almacén

**Tarea HT-04 · SENATI · Ingeniería de Software con IA**
Estudiante: Wilfredo Alcedo Santiago · Instructor: Darwin Uzuriaga Claudio

Monitor en Python que registra lecturas simuladas de temperatura en tres zonas de un almacén
(**Recepción, Almacenamiento y Despacho**). Cada lectura se obtiene con **OpenCV**, se evalúa con la
regla del ejercicio (**desde 25,0 °C = ALERTA**) y se compara con la predicción de un modelo
**TensorFlow Lite**. Las diferencias entre la regla y el modelo quedan registradas y se exportan a CSV.

![Monitor en vivo](capturas/01_monitor.png)

## Funciones

- Última temperatura de cada zona, con estado **NORMAL / ALERTA**.
- Identifica **qué zona** registró una alerta, **a qué hora** y **con qué temperatura**.
- Cámara simulada: OpenCV lee el número del display del termómetro.
- Comparación **regla vs. modelo TensorFlow Lite**, con las diferencias resaltadas.
- Historial con filtros por zona, solo alertas y solo diferencias.
- Exportación a CSV: historial completo, solo alertas y solo diferencias.
- Botón para abrir el tablero HTML de la clase.

## Requisitos

- Windows 10/11
- Python 3.10, 3.11 o 3.12

## Instalación y ejecución

```powershell
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Cómo funciona

```
simulador.py -> vision.py (OpenCV) -> regla >= 25,0 °C + modelo_tflite.py -> registro.py (CSV) -> app.py (interfaz)
```

| Archivo | Función |
|---|---|
| `main.py` | Punto de entrada del programa |
| `app.py` | Ventana principal y sus 6 secciones |
| `ui_componentes.py` | Tarjetas, tablas, gráficos e íconos de la interfaz |
| `vision.py` | OpenCV: dibuja el display y lee la temperatura (template matching) |
| `modelo_tflite.py` | Carga el modelo `.tflite` y calcula la probabilidad de ALERTA |
| `simulador.py` | Genera las lecturas simuladas de cada zona |
| `registro.py` | Historial, estadísticas, alertas y exportación a CSV |
| `config.py` | Umbral, zonas, rutas y colores |
| `modelo/modelo_temp.tflite` | Modelo entrenado en Google Colab |
| `salidas/` | CSV exportados como evidencia |

## Resultados: regla vs. modelo

| Temperatura | Regla | Modelo TFLite | P(alerta) | Resultado |
|---|---|---|---|---|
| 23,0 °C | NORMAL | NORMAL | 0,00 | Coincide |
| 24,9 °C | NORMAL | NORMAL | 0,15 | Coincide |
| **25,0 °C** | **ALERTA** | **NORMAL** | **0,38** | **Diferencia** |
| 25,1 °C | ALERTA | ALERTA | 0,67 | Coincide |
| 25,3 °C | ALERTA | ALERTA | 0,96 | Coincide |

El modelo aprendió su umbral en **25,04 °C**, muy cerca de la regla. Por eso la única diferencia
aparece justo a 25,0 °C: la regla da ALERTA y el modelo no (falso negativo). Por seguridad,
la regla se mantiene como criterio principal y el modelo sirve como apoyo.

## Nota técnica

La PC del laboratorio bloquea TensorFlow por una política de Control de aplicaciones de Windows.
Por eso el modelo se entrenó en **Google Colab**, y en la PC el archivo `.tflite` se lee con la
librería `tflite` (100 % Python), con los mismos resultados que el intérprete oficial.