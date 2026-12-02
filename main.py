"""Punto de entrada.  Uso:  python main.py"""
import os
import warnings

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")      # silencia mensajes de TensorFlow
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
warnings.filterwarnings("ignore")

from app import App  # noqa: E402


if __name__ == "__main__":
    App().mainloop()
