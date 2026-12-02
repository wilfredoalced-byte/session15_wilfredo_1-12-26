"""Inferencia con el modelo TensorFlow Lite (NORMAL / ALERTA).

Intenta usar un intérprete oficial (ai-edge-litert o tflite-runtime). Si no hay
ninguno, lee el archivo .tflite con la librería ``tflite`` (100 % Python) y
ejecuta sus operaciones con numpy. Así funciona también en PCs donde una
política de Windows bloquea las DLL de TensorFlow.
"""
import time

import numpy as np

from config import RUTA_MODELO, UMBRAL_ALERTA


# ---------------------------------------------------------------------------
# Lector .tflite en Python puro (operaciones float32 del modelo de la tarea)
# ---------------------------------------------------------------------------
class LectorTFLite:
    def __init__(self, ruta):
        import tflite
        from tflite.ActivationFunctionType import ActivationFunctionType as Act
        from tflite.BuiltinOperator import BuiltinOperator as Op
        from tflite.FullyConnectedOptions import FullyConnectedOptions

        self._Act, self._FCOpt = Act, FullyConnectedOptions
        nombres = {v: k for k, v in Op.__dict__.items() if not k.startswith("_")}
        modelo = tflite.Model.GetRootAsModel(bytearray(open(ruta, "rb").read()), 0)
        g = modelo.Subgraphs(0)
        self.entrada = int(g.InputsAsNumpy()[0])
        self.salida = int(g.OutputsAsNumpy()[0])

        # Tensores constantes (pesos y sesgos)
        self.const = {}
        for t in range(g.TensorsLength()):
            tensor = g.Tensors(t)
            buf = modelo.Buffers(tensor.Buffer())
            if buf is not None and buf.DataLength() > 0:
                datos = buf.DataAsNumpy().tobytes()
                self.const[t] = np.frombuffer(datos, np.float32).reshape(tensor.ShapeAsNumpy())

        # Lista de operaciones en orden
        self.ops = []
        for i in range(g.OperatorsLength()):
            op = g.Operators(i)
            cod = modelo.OperatorCodes(op.OpcodeIndex())
            nombre = nombres[max(cod.BuiltinCode(), cod.DeprecatedBuiltinCode())]
            act = 0
            if nombre == "FULLY_CONNECTED":
                opt = FullyConnectedOptions()
                tabla = op.BuiltinOptions()
                opt.Init(tabla.Bytes, tabla.Pos)
                act = opt.FusedActivationFunction()
            self.ops.append((nombre, list(op.InputsAsNumpy()), list(op.OutputsAsNumpy()), act))

    def _activar(self, x, act):
        if act == self._Act.RELU:
            return np.maximum(x, 0)
        if act == self._Act.TANH:
            return np.tanh(x)
        return x

    def ejecutar(self, x):
        v = dict(self.const)
        v[self.entrada] = np.asarray(x, np.float32)
        for nombre, ent, sal, act in self.ops:
            if nombre == "FULLY_CONNECTED":
                y = v[ent[0]] @ v[ent[1]].T
                if len(ent) > 2 and ent[2] >= 0:
                    y = y + v[ent[2]]
                y = self._activar(y, act)
            elif nombre == "TANH":
                y = np.tanh(v[ent[0]])
            elif nombre == "LOGISTIC":
                y = 1.0 / (1.0 + np.exp(-v[ent[0]]))
            elif nombre == "RELU":
                y = np.maximum(v[ent[0]], 0)
            elif nombre == "ADD":
                y = v[ent[0]] + v[ent[1]]
            elif nombre == "MUL":
                y = v[ent[0]] * v[ent[1]]
            else:
                raise NotImplementedError(f"Operación TFLite no soportada: {nombre}")
            v[sal[0]] = y.astype(np.float32)
        return v[self.salida]


def _cargar(ruta):
    """Devuelve (función que recibe un array [1,1] y da [1,1], nombre del motor)."""
    errores = []
    for modulo in ("ai_edge_litert.interpreter", "tflite_runtime.interpreter"):
        try:
            mod = __import__(modulo, fromlist=["Interpreter"])
            it = mod.Interpreter(model_path=str(ruta))
            it.allocate_tensors()
            i_in = it.get_input_details()[0]["index"]
            i_out = it.get_output_details()[0]["index"]

            def correr(x, it=it, i_in=i_in, i_out=i_out):
                it.set_tensor(i_in, x)
                it.invoke()
                return it.get_tensor(i_out)
            return correr, modulo.split(".")[0]
        except Exception as e:  # noqa: BLE001
            errores.append(f"{modulo}: {e}")
    try:
        lector = LectorTFLite(ruta)
        return lector.ejecutar, "tflite (lector Python)"
    except Exception as e:  # noqa: BLE001
        errores.append(f"tflite: {e}")
    raise RuntimeError("No se pudo cargar el modelo TFLite.\n" + "\n".join(errores))


def estado_por_regla(temperatura):
    return "ALERTA" if round(temperatura, 1) >= UMBRAL_ALERTA else "NORMAL"


class ModeloTFLite:
    def __init__(self, ruta=RUTA_MODELO):
        self.ruta = ruta
        self.error = None
        self.motor = None
        self.ultima_latencia_ms = 0.0
        self.umbral_aprendido = None
        try:
            self._correr, self.motor = _cargar(ruta)
            self.umbral_aprendido = self._buscar_umbral()
        except Exception as e:  # noqa: BLE001
            self.error = str(e)

    @property
    def disponible(self):
        return self.error is None

    def probabilidad(self, temperatura):
        """P(ALERTA) según el modelo, entre 0 y 1."""
        if not self.disponible:
            return float("nan")
        inicio = time.perf_counter()
        p = float(self._correr(np.array([[temperatura]], np.float32))[0, 0])
        self.ultima_latencia_ms = (time.perf_counter() - inicio) * 1000
        return p

    def estado(self, prob):
        if prob != prob:  # NaN: modelo no disponible
            return "SIN MODELO"
        return "ALERTA" if prob >= 0.5 else "NORMAL"

    def curva(self, desde=22.0, hasta=28.0, paso=0.05):
        ts = np.arange(desde, hasta + paso / 2, paso)
        return ts, np.array([self.probabilidad(float(t)) for t in ts])

    def _buscar_umbral(self):
        """Temperatura en la que el modelo cruza P = 0,5 (búsqueda binaria)."""
        bajo, alto = 18.0, 30.0
        if self.probabilidad(alto) < 0.5 or self.probabilidad(bajo) >= 0.5:
            return None
        for _ in range(30):
            medio = (bajo + alto) / 2
            if self.probabilidad(medio) >= 0.5:
                alto = medio
            else:
                bajo = medio
        return round(alto, 2)
