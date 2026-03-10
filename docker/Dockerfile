# ─────────────────────────────────────────────────────────
#  Talos AIBot - Docker image
#
#  Base: NVIDIA CUDA 12.6 + Ubuntu 24.04
#  Includes: PyTorch, llama-cpp-python (CUDA), faster-whisper,
#            MeloTTS, FAISS-GPU, RAG stack
#
#  Build:
#    docker compose -f docker/docker-compose.yml build
#
#  Or manually:
#    docker build -f docker/Dockerfile -t talos-aibot .
# ─────────────────────────────────────────────────────────

FROM nvidia/cuda:12.6.3-devel-ubuntu24.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1

# System packages for audio, build, and MeCab
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv python3-dev \
    build-essential cmake git wget curl \
    portaudio19-dev libsndfile1 \
    libmecab-dev mecab \
    libpulse0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Create venv to keep image clean
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# PyTorch (CUDA 12.6)
RUN pip install --no-cache-dir \
    torch torchaudio --index-url https://download.pytorch.org/whl/cu126

# llama-cpp-python with CUDA
# --allow-shlib-undefined: the linker won't fail on libcuda.so.1 transitive
# dependency which is only available at runtime via nvidia-docker
RUN CMAKE_ARGS="-DGGML_CUDA=on -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined" \
    CUDA_PATH=/usr/local/cuda \
    pip install --no-cache-dir llama-cpp-python>=0.3.0

# Main Python dependencies
COPY requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# MeloTTS (install without deps to avoid tokenizers build, then fill missing deps)
RUN pip install --no-cache-dir --no-deps \
    git+https://github.com/myshell-ai/MeloTTS.git && \
    pip install --no-cache-dir \
    librosa anyascii cached_path cn2an eng_to_ipa fugashi \
    g2p_en g2pkk inflect jamo jieba langid loguru \
    mecab-python3 num2words pydub pykakasi pypinyin \
    tensorboard txtsplit unidecode gruut unidic unidic_lite && \
    python3 -m unidic download && \
    python3 -c "import nltk; nltk.download('averaged_perceptron_tagger_eng', quiet=True); nltk.download('averaged_perceptron_tagger', quiet=True); nltk.download('cmudict', quiet=True)"

# Pre-download models so first run doesn't need network
RUN python3 -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" && \
    python3 -c "from faster_whisper import WhisperModel; WhisperModel('medium', device='cpu', compute_type='int8')" && \
    python3 -c "from transformers import AutoTokenizer, AutoModelForMaskedLM; AutoTokenizer.from_pretrained('kykim/bert-kor-base'); AutoModelForMaskedLM.from_pretrained('kykim/bert-kor-base')" && \
    python3 -c "from melo.api import TTS; TTS(language='KR', device='cpu')"

# ─────────────────────────────────────────────────────────
#  Runtime stage (smaller image without build tools)
# ─────────────────────────────────────────────────────────
FROM nvidia/cuda:12.6.3-runtime-ubuntu24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV ROS_DOMAIN_ID=30

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    portaudio19-dev libsndfile1 \
    libmecab-dev mecab \
    libpulse0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy venv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy unidic dictionary (downloaded during build)
COPY --from=builder /opt/venv/lib/python3.12/site-packages/unidic/dicdir \
                    /opt/venv/lib/python3.12/site-packages/unidic/dicdir

# Copy nltk data (downloaded during MeloTTS import)
COPY --from=builder /root/nltk_data /root/nltk_data

# Copy pre-downloaded model caches (HuggingFace, torch hub, etc.)
COPY --from=builder /root/.cache/huggingface /root/.cache/huggingface

WORKDIR /app

# Copy application source
COPY src/ /app/src/
COPY .env.example /app/.env.example

# Default command
CMD ["python3", "-m", "src.app", "listen", "--tts"]
