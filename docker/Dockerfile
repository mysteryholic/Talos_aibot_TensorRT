# ─────────────────────────────────────────────────────────
#  Talos AIBot - Docker image for NVIDIA Jetson AGX Orin
#
#  Base: NVIDIA L4T PyTorch (JetPack 6.x, CUDA 12.x, ARM64)
#  Includes: PyTorch, llama-cpp-python (CUDA sm_87), faster-whisper,
#            MeloTTS, FAISS-CPU, RAG stack
# ─────────────────────────────────────────────────────────

FROM nvcr.io/nvidia/pytorch:24.12-py3-igpu AS builder

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ARG PRELOAD_MODELS=0
ARG TARGETARCH

# This image is intended for Jetson Orin (ARM64) only.
RUN test "$TARGETARCH" = "arm64" || (echo "Unsupported target arch: $TARGETARCH (expected arm64)" && exit 1)

# System packages for audio, build, and MeCab
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip python3-venv python3-dev \
    build-essential cmake git wget curl \
    portaudio19-dev libsndfile1 alsa-utils \
    libmecab-dev mecab \
    libpulse0 pulseaudio-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Create venv with system-site-packages to inherit NVIDIA-optimized PyTorch
RUN python3 -m venv --system-site-packages /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# llama-cpp-python with CUDA for Jetson Orin (SM 8.7)
RUN CMAKE_ARGS="-DGGML_CUDA=on -DCUDA_ARCHITECTURES=87 -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined" \
    CUDA_PATH=/usr/local/cuda \
    pip install --no-cache-dir llama-cpp-python>=0.3.0

# Main Python dependencies (faiss-cpu for ARM64)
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

# 🔥 [빌드 최적화 1] torchaudio만 단독으로 빌드 (이미 캐시되어 순식간에 지나갑니다!)
RUN pip uninstall -y torch torchvision ctranslate2 \
    && apt-get update && apt-get install -y cmake ninja-build libopenblas-dev \
    && git clone --depth 1 --branch release/2.6 https://github.com/pytorch/audio.git torchaudio_src \
    && cd torchaudio_src \
    && python3 setup.py bdist_wheel \
    && pip install --no-deps dist/*.whl \
    && cd .. \
    && rm -rf torchaudio_src

RUN git clone --recursive https://github.com/OpenNMT/CTranslate2.git ctranslate2_src \
    && cd ctranslate2_src \
    && mkdir build && cd build \
    && cmake -DWITH_CUDA=ON -DWITH_CUDNN=ON -DWITH_MKL=OFF -DWITH_OPENBLAS=ON -DOPENMP_RUNTIME=COMP -DCMAKE_CUDA_ARCHITECTURES="87" .. \
    && make -j8 \
    && make install \
    && cd ../python \
    && pip install . \
    && cd ../.. \
    && rm -rf ctranslate2_src \
    && ldconfig

RUN mkdir -p /root/.cache/huggingface /root/nltk_data

# Optional pre-download step. Disabled by default to keep Docker builds faster.
RUN if [ "$PRELOAD_MODELS" = "1" ]; then \
            python3 -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" && \
            python3 -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')" && \
            python3 -c "from transformers import AutoTokenizer, AutoModelForMaskedLM; AutoTokenizer.from_pretrained('kykim/bert-kor-base'); AutoModelForMaskedLM.from_pretrained('kykim/bert-kor-base')" && \
            python3 -c "from melo.api import TTS; TTS(language='KR', device='cpu')"; \
        else \
            echo "Skipping model pre-download for faster builds (PRELOAD_MODELS=0)"; \
        fi

# ─────────────────────────────────────────────────────────
#  Runtime stage (smaller image)
# ─────────────────────────────────────────────────────────
FROM nvcr.io/nvidia/pytorch:24.12-py3-igpu

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV ROS_DOMAIN_ID=30

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 git \
    portaudio19-dev libsndfile1 alsa-utils \
    libmecab-dev mecab \
    libpulse0 libpulse-dev pulseaudio-utils \
    libgomp1 \
    libopenblas-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy venv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy nltk data (downloaded during MeloTTS import)
COPY --from=builder /root/nltk_data /root/nltk_data

# Copy pre-downloaded model caches (HuggingFace, torch hub, etc.)
COPY --from=builder /root/.cache/huggingface /root/.cache/huggingface

# 🔥 [중요] Builder 단계에서 만든 CTranslate2 라이브러리를 Runtime 런타임으로 가져옵니다.
COPY --from=builder /usr/local/lib/libctranslate2.so* /usr/local/lib/
RUN ldconfig

WORKDIR /app

# Copy application source
COPY src/ /app/src/

# Default command (수동 테스트/디버깅을 위해 컨테이너를 종료하지 않고 대기시킵니다)
CMD ["tail", "-f", "/dev/null"]