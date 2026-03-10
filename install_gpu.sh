#!/usr/bin/env bash
set -euo pipefail

echo "============================================"
echo "  Talos AIBot - GPU 환경 설치 스크립트"
echo "============================================"
echo ""
echo "  GPU: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"
echo "  Driver: $(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)"
echo "  VRAM: $(nvidia-smi --query-gpu=memory.total --format=csv,noheader | head -1)"
echo ""

# ──────────────────────────────────────────────
# 1. 시스템 패키지 설치
# ──────────────────────────────────────────────
echo "[1/7] 시스템 패키지 설치 (pip, venv, build tools) ..."
sudo apt-get update -qq
sudo apt-get install -y -qq python3-pip python3-venv python3-dev build-essential \
    cmake git wget curl portaudio19-dev

# ──────────────────────────────────────────────
# 2. CUDA Toolkit 설치 (12.6 - 드라이버 호환)
# ──────────────────────────────────────────────
if ! nvcc --version &>/dev/null; then
    echo "[2/7] CUDA Toolkit 12.6 설치 ..."
    wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb
    sudo dpkg -i cuda-keyring_1.1-1_all.deb
    rm -f cuda-keyring_1.1-1_all.deb
    sudo apt-get update -qq
    sudo apt-get install -y -qq cuda-toolkit-12-6

    echo 'export PATH=/usr/local/cuda-12.6/bin:$PATH' >> ~/.bashrc
    echo 'export LD_LIBRARY_PATH=/usr/local/cuda-12.6/lib64:${LD_LIBRARY_PATH:-}' >> ~/.bashrc
    export PATH=/usr/local/cuda-12.6/bin:$PATH
    export LD_LIBRARY_PATH=/usr/local/cuda-12.6/lib64:${LD_LIBRARY_PATH:-}

    echo "  CUDA 설치 완료: $(nvcc --version | grep release)"
else
    echo "[2/7] CUDA Toolkit 이미 설치됨: $(nvcc --version | grep release)"
fi

# ──────────────────────────────────────────────
# 3. 가상 환경 생성
# ──────────────────────────────────────────────
VENV_DIR="$(cd "$(dirname "$0")" && pwd)/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "[3/7] Python 가상 환경 생성 ($VENV_DIR) ..."
    python3 -m venv "$VENV_DIR"
else
    echo "[3/7] 가상 환경 이미 존재 ($VENV_DIR)"
fi

source "$VENV_DIR/bin/activate"
pip install --upgrade pip setuptools wheel

# ──────────────────────────────────────────────
# 4. PyTorch (CUDA 12.6)
# ──────────────────────────────────────────────
echo "[4/7] PyTorch 설치 (CUDA 12.6) ..."
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126

python3 -c "
import torch
print(f'  PyTorch {torch.__version__}')
print(f'  CUDA available: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'  GPU: {torch.cuda.get_device_name(0)}')
    print(f'  VRAM: {torch.cuda.get_device_properties(0).total_mem / 1024**3:.1f} GB')
"

# ──────────────────────────────────────────────
# 5. llama-cpp-python (CUDA 빌드)
# ──────────────────────────────────────────────
echo "[5/7] llama-cpp-python 설치 (CUDA 빌드) ..."
CMAKE_ARGS="-DGGML_CUDA=on" \
CUDA_PATH=/usr/local/cuda-12.6 \
    pip install llama-cpp-python>=0.3.0 --no-cache-dir

# ──────────────────────────────────────────────
# 6. 나머지 Python 패키지 설치
# ──────────────────────────────────────────────
echo "[6/7] Python 패키지 설치 ..."
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

pip install faiss-gpu>=1.7.0
pip install llama-index-core>=0.11.0
pip install llama-index-vector-stores-faiss>=0.3.0
pip install llama-index-embeddings-huggingface>=0.4.0
pip install sentence-transformers>=3.0.0
pip install python-dotenv>=1.0.0
pip install "transformers>=4.41.0,<5.0.0"
pip install accelerate>=0.20.0
pip install soxr>=0.3.0
pip install sounddevice>=0.4.6
pip install soundfile>=0.12.0
pip install faster-whisper>=1.0.0

# MeloTTS (TTS 엔진)
pip install git+https://github.com/myshell-ai/MeloTTS.git 2>/dev/null || \
    echo "  [경고] MeloTTS 설치 실패 - 수동 설치가 필요할 수 있습니다"

# ──────────────────────────────────────────────
# 7. 검증
# ──────────────────────────────────────────────
echo ""
echo "[7/7] 설치 검증 ..."
python3 -c "
print('  ✓ 패키지 검증 중...')

import torch
assert torch.cuda.is_available(), 'CUDA not available in PyTorch!'
print(f'  ✓ PyTorch CUDA: {torch.cuda.get_device_name(0)}')

from llama_cpp import Llama
print('  ✓ llama-cpp-python')

import faiss
print(f'  ✓ FAISS (GPU count: {faiss.get_num_gpus()})')

from faster_whisper import WhisperModel
print('  ✓ faster-whisper')

from sentence_transformers import SentenceTransformer
print('  ✓ sentence-transformers')

print()
print('  모든 패키지가 정상 설치되었습니다!')
"

echo ""
echo "============================================"
echo "  설치 완료!"
echo "============================================"
echo ""
echo "  사용법:"
echo "    source .venv/bin/activate"
echo "    cp .env.example .env"
echo "    # .env 파일에서 MODEL_GGUF_PATH 설정"
echo "    python -m src.app build-index"
echo "    python -m src.app chat --tts"
echo ""
