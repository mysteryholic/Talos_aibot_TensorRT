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

# --- [수정 포인트 1] LLM 엔진 타입 설정 ---
# 기본값은 우리가 만든 'trt_llm'으로 설정합니다.
LLM_TYPE: str = os.environ.get("LLM_TYPE", "trt_llm")

# --- [수정 포인트 2] 모델 경로 설정 ---
# GGUF 파일 경로 대신, 통합된 모델 경로(LLM_MODEL_PATH)를 사용합니다.
# 기본값을 우리가 방금 성공적으로 빌드한 엔진 폴더 경로로 잡았습니다.
LLM_MODEL_PATH: str = os.environ.get("LLM_MODEL_PATH", "/app/models/trt_engines/Qwen2.5-7B-Instruct-INT8")

# 경로가 절대 경로가 되도록 정규화합니다.
if LLM_MODEL_PATH:
    LLM_MODEL_PATH = str(Path(LLM_MODEL_PATH).expanduser().resolve())

# --- [기존 Llama-cpp 관련 설정들 (하위 호환 유지)] ---
N_CTX: int = _int(os.environ.get("N_CTX"), 2048)
N_THREADS: int = _int(os.environ.get("N_THREADS"), multiprocessing.cpu_count())
N_GPU_LAYERS: int = _int(os.environ.get("N_GPU_LAYERS"), -1)
CHAT_FORMAT: str = os.environ.get("CHAT_FORMAT", "chatml")
TEMPERATURE: float = _float(os.environ.get("TEMPERATURE"), 0.2)

# --- [RAG 및 기타 설정] ---
EMBED_MODEL_NAME: str = os.environ.get(
    "EMBED_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
)
EMBED_DEVICE: str = os.environ.get("EMBED_DEVICE", "cuda")

DATA_DIR: str = os.environ.get("DATA_DIR", "src/data")
INDEX_DIR: str = os.environ.get("INDEX_DIR", "index_store")

# --- [TTS / STT 설정] ---
TTS_SPEED: float = _float(os.environ.get("TTS_SPEED"), 1.1)
TTS_PITCH_SHIFT: float = _float(os.environ.get("TTS_PITCH_SHIFT"), -5.0)
TTS_DEVICE: str = os.environ.get("TTS_DEVICE", "cuda")

<<<<<<< HEAD
STT_MODEL_SIZE: str = os.environ.get("STT_MODEL_SIZE", "small")
=======
STT_MODEL_SIZE: str = os.environ.get("STT_MODEL_SIZE", "tiny")
>>>>>>> f5ea495 (speed improvement)
STT_LANGUAGE: str = os.environ.get("STT_LANGUAGE", "ko")
STT_DEVICE: str = os.environ.get("STT_DEVICE", "cuda")
STT_COMPUTE_TYPE: str = os.environ.get("STT_COMPUTE_TYPE", "float16")
STT_SILENCE_THRESH: float = _float(os.environ.get("STT_SILENCE_THRESH"), 0.008)
STT_SILENCE_DURATION: float = _float(os.environ.get("STT_SILENCE_DURATION"), 2.5)