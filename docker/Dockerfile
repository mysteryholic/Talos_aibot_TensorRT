# ─────────────────────────────────────────────────────────
#  Talos AIBot - TensorRT-LLM Native Image for Jetson Orin
#
#  Base: dustynv/tensorrt_llm:0.12-r36.4.0 (JetPack 6.x 호환)
#  Includes: Pre-built TensorRT-LLM, PyTorch, llama-cpp-python, 
#            CTranslate2 (faster-whisper), MeloTTS, FAISS
# ─────────────────────────────────────────────────────────

FROM dustynv/tensorrt_llm:0.12-r36.4.0

# 🔥 [긴급 수정] 죽어버린 NVIDIA 구형 패키지 서버 우회 및 공식 서버(PyPI) 강제 지정
ENV PIP_INDEX_URL="https://pypi.org/simple"
ENV PIP_EXTRA_INDEX_URL="https://pypi.jetson-ai-lab.io/jp6/cu126"

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV ROS_DOMAIN_ID=30

# System packages for audio, build, and MeCab
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake git wget curl ninja-build \
    portaudio19-dev libsndfile1 alsa-utils \
    libmecab-dev mecab \
    libpulse0 libpulse-dev pulseaudio-utils \
    libopenblas-dev \
    openmpi-bin libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# 🔥 [물리적 파괴 코드 완전판] 파이썬이 고집부리는 원본 경로의 0바이트 파일을 박살내고 진짜로 덮어쓰기!
RUN apt-get update && apt-get install -y --no-install-recommends wget gnupg ca-certificates && \
    wget -qO - https://repo.download.nvidia.com/jetson/jetson-ota-public.asc | tee /etc/apt/trusted.gpg.d/jetson.asc && \
    echo "deb https://repo.download.nvidia.com/jetson/common r36.4 main" > /etc/apt/sources.list.d/nvidia-l4t.list && \
    echo "deb https://repo.download.nvidia.com/jetson/t234 r36.4 main" >> /etc/apt/sources.list.d/nvidia-l4t.list && \
    apt-get update && \
    mkdir -p /tmp/dla_fix && cd /tmp/dla_fix && \
    apt-get download nvidia-l4t-dla-compiler && \
    dpkg-deb -x nvidia-l4t-dla-compiler*.deb . && \
    REAL_FILE=$(find . -type f -name "libnvdla_compiler.so*" | head -n 1) && \
    mkdir -p /usr/lib/aarch64-linux-gnu/nvidia /usr/lib/aarch64-linux-gnu/tegra && \
    rm -f /usr/lib/aarch64-linux-gnu/nvidia/libnvdla_compiler.so* && \
    rm -f /usr/lib/aarch64-linux-gnu/tegra/libnvdla_compiler.so* && \
    cp $REAL_FILE /usr/lib/aarch64-linux-gnu/nvidia/libnvdla_compiler.so && \
    cp $REAL_FILE /usr/lib/aarch64-linux-gnu/tegra/libnvdla_compiler.so && \
    cd / && rm -rf /tmp/dla_fix && \
    ldconfig

# dustynv 이미지는 시스템 파이썬에 모든 게 맞춰져 있으므로 가상환경(venv)을 쓰지 않고 직접 설치합니다.
# hf_transfer 모듈도 여기서 안전하게 설치됩니다.
RUN pip3 install --no-cache-dir --upgrade pip setuptools wheel hf_transfer

# llama-cpp-python with CUDA for Jetson Orin (SM 8.7)
RUN CMAKE_ARGS="-DGGML_CUDA=on -DCUDA_ARCHITECTURES=87 -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined" \
    CUDA_PATH=/usr/local/cuda \
    pip3 install --no-cache-dir llama-cpp-python>=0.3.0

# Main Python dependencies
COPY requirements.txt /tmp/requirements.txt
# 🔥 Fix: prevent "Cannot uninstall blinker 1.4" by deleting distutils egg-info
RUN rm -rf /usr/lib/python3/dist-packages/blinker* /usr/lib/python3/dist-packages/Blinker* || true
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

# MeloTTS 설치 (의존성 포함)
RUN pip3 install --no-cache-dir --no-deps \
    git+https://github.com/myshell-ai/MeloTTS.git && \
    pip3 install --no-cache-dir \
    librosa anyascii cached_path cn2an eng_to_ipa fugashi \
    g2p_en g2pkk inflect jamo jieba langid loguru \
    mecab-python3 num2words pydub pykakasi pypinyin \
    tensorboard txtsplit unidecode gruut unidic unidic_lite && \
    python3 -m unidic download && \
    python3 -c "import nltk; nltk.download('averaged_perceptron_tagger_eng', quiet=True); nltk.download('averaged_perceptron_tagger', quiet=True); nltk.download('cmudict', quiet=True)"

# CTranslate2 직접 빌드 (faster-whisper 구동용, SM 87 최적화)
RUN git clone --recursive https://github.com/OpenNMT/CTranslate2.git ctranslate2_src \
    && cd ctranslate2_src \
    && mkdir build && cd build \
    && cmake -DWITH_CUDA=ON -DWITH_CUDNN=ON -DWITH_MKL=OFF -DWITH_OPENBLAS=ON -DOPENMP_RUNTIME=COMP -DCMAKE_CUDA_ARCHITECTURES="87" .. \
    && make -j8 \
    && make install \
    && cd ../python \
    && pip3 install . \
    && cd ../.. \
    && rm -rf ctranslate2_src \
    && ldconfig

# 캐시 및 NLTK 데이터 폴더 준비
RUN mkdir -p /root/.cache/huggingface /root/nltk_data

WORKDIR /app

# 애플리케이션 소스 복사
COPY src/ /app/src/

# 수동 실행을 위해 대기 상태 유지
CMD ["tail", "-f", "/dev/null"]