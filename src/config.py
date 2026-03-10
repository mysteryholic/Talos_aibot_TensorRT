from __future__ import annotations

import os
import multiprocessing
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _int(val: str | None, default: int) -> int:
    if val is None or val.strip() == "":
        return default
    return int(val)


def _float(val: str | None, default: float) -> float:
    if val is None or val.strip() == "":
        return default
    return float(val)


MODEL_GGUF_PATH: str = os.environ.get("MODEL_GGUF_PATH", "")
if not MODEL_GGUF_PATH:
    raise EnvironmentError(
        "MODEL_GGUF_PATH is required. Set it to the path of your GGUF model file."
    )
MODEL_GGUF_PATH = str(Path(MODEL_GGUF_PATH).expanduser().resolve())

N_CTX: int = _int(os.environ.get("N_CTX"), 2048)
N_THREADS: int = _int(os.environ.get("N_THREADS"), multiprocessing.cpu_count())
N_GPU_LAYERS: int = _int(os.environ.get("N_GPU_LAYERS"), -1)  # -1 = offload all layers to GPU
CHAT_FORMAT: str = os.environ.get("CHAT_FORMAT", "chatml")
TEMPERATURE: float = _float(os.environ.get("TEMPERATURE"), 0.2)

EMBED_MODEL_NAME: str = os.environ.get(
    "EMBED_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
)
EMBED_DEVICE: str = os.environ.get("EMBED_DEVICE", "cuda")

DATA_DIR: str = os.environ.get("DATA_DIR", "src/data")
INDEX_DIR: str = os.environ.get("INDEX_DIR", "index_store")

TTS_SPEED: float = _float(os.environ.get("TTS_SPEED"), 1.1)
TTS_PITCH_SHIFT: float = _float(os.environ.get("TTS_PITCH_SHIFT"), -5.0)
TTS_DEVICE: str = os.environ.get("TTS_DEVICE", "cuda")

STT_MODEL_SIZE: str = os.environ.get("STT_MODEL_SIZE", "medium")
STT_LANGUAGE: str = os.environ.get("STT_LANGUAGE", "ko")
STT_DEVICE: str = os.environ.get("STT_DEVICE", "cuda")
STT_COMPUTE_TYPE: str = os.environ.get("STT_COMPUTE_TYPE", "float16")
STT_SILENCE_THRESH: float = _float(os.environ.get("STT_SILENCE_THRESH"), 0.008)
STT_SILENCE_DURATION: float = _float(os.environ.get("STT_SILENCE_DURATION"), 2.5)
