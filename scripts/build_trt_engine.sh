#!/bin/bash
# -----------------------------------------------------------------------------
# build_trt_engine.sh
# 
# Jetson Orin 32GB 환경에서 Qwen2.5-7B-Instruct 모델을 
# TensorRT-LLM 엔진(INT8 Weight-Only 양자화)으로 변환하는 스크립트입니다.
# 
# 사전 준비: 
# 1. HuggingFace CLI 로그인 (게이트 모델인 경우) -> huggingface-cli login
# 2. 컨테이너 내부에서 실행 권장
# -----------------------------------------------------------------------------

set -e

MODEL_NAME="Qwen/Qwen2.5-7B-Instruct"
DOWNLOAD_DIR="/app/models/hf_downloads/Qwen2.5-7B-Instruct"
CKPT_DIR="/app/models/checkpoints/Qwen2.5-7B-Instruct-INT8"
TRT_ENGINE_DIR="/app/models/trt_engines/Qwen2.5-7B-Instruct-INT8"

# echo "================================================="
# echo " 1. HuggingFace 모델 다운로드 (Qwen2.5-7B-Instruct)"
# echo "================================================="
# mkdir -p "$DOWNLOAD_DIR"
# export HF_HUB_ENABLE_HF_TRANSFER=1 
# huggingface-cli download $MODEL_NAME --local-dir "$DOWNLOAD_DIR" --exclude "*.bin"

# echo "================================================="
# echo " 1.5. TensorRT-LLM 변환 스크립트 준비"
# echo "================================================="
# # convert_checkpoint.py 스크립트를 사용하기 위해 TensorRT-LLM 레포지토리가 필요합니다.
# if [ ! -d "/app/tensorrt_llm" ]; then
#     echo "TensorRT-LLM 소스코드를 /app/tensorrt_llm 에 클론합니다..."
#     git clone -b v0.10.0 https://github.com/NVIDIA/TensorRT-LLM.git /app/tensorrt_llm
# fi

# echo "================================================="
# echo " 2. INT8 Weight-Only 양자화 전처리 (Checkpoint 변환)"
# echo " HuggingFace 모델을 TensorRT-LLM 포맷으로 변환하며 INT8 압축을 적용합니다."
# echo "================================================="
# mkdir -p "$CKPT_DIR"

# # Qwen 모델용 체크포인트 변환 스크립트 실행
# python3 /app/tensorrt_llm/examples/qwen/convert_checkpoint.py \
#     --model_dir "$DOWNLOAD_DIR" \
#     --output_dir "$CKPT_DIR" \
#     --dtype float16 \
#     --use_weight_only \
#     --weight_only_precision int8

echo "================================================="
echo " 3. TensorRT-LLM 엔진 빌드 (SM 87)"
echo " 변환된 체크포인트를 바탕으로 Orin 전용 엔진을 생성합니다."
echo " 이 과정은 VRAM과 RAM을 많이 사용하며 약 15~30분 소요될 수 있습니다."
echo "================================================="
mkdir -p "$TRT_ENGINE_DIR"

# 변환된 $CKPT_DIR 을 입력으로 받아 엔진을 빌드합니다.
trtllm-build \
    --checkpoint_dir "$CKPT_DIR" \
    --output_dir "$TRT_ENGINE_DIR" \
    --gemm_plugin float16 \
    --max_batch_size 1 \
    --max_input_len 1024 \
    --max_seq_len 2048 \
    --use_paged_context_fmha enable \
    --workers 1

echo "================================================="
echo " 🎉 TRT-LLM 엔진 빌드가 완료되었습니다!"
echo " 생성 위치: $TRT_ENGINE_DIR"
echo " 엔진 디렉토리 내에 .engine 파일과 config.json이 있는지 확인하세요."
echo "================================================="