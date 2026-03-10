#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────
#  run_with_audio.sh
#
#  로봇 PC (SSH 접속 후)에서 실행하는 스크립트.
#  PulseAudio 원격 연결을 설정하고 앱을 실행합니다.
#
#  사전 조건:
#    로컬 PC에서 connect_audio.sh 로 SSH 접속한 상태여야 합니다.
#
#  사용법:
#    ./scripts/run_with_audio.sh              # listen --tts 모드 (기본)
#    ./scripts/run_with_audio.sh chat --tts   # chat --tts 모드
#    ./scripts/run_with_audio.sh ask "질문"   # ask 모드
# ─────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

PULSE_REMOTE_PORT="${PULSE_REMOTE_PORT:-24713}"

echo "=== Talos AIBot - 원격 오디오 모드 ==="
echo ""

# ── 1. PULSE_SERVER 설정 ──
export PULSE_SERVER="tcp:localhost:${PULSE_REMOTE_PORT}"
echo "[1/3] PULSE_SERVER=$PULSE_SERVER"

# ── 2. PulseAudio 연결 확인 ──
echo ""
echo "[2/3] PulseAudio 연결 확인 ..."
if command -v pactl &>/dev/null; then
    if pactl info &>/dev/null; then
        SERVER_NAME=$(pactl info 2>/dev/null | grep "Server Name" || echo "  connected")
        echo "  $SERVER_NAME"
        echo "  연결 성공"
    else
        echo "  [오류] PulseAudio 연결 실패!"
        echo ""
        echo "  확인사항:"
        echo "    1. 로컬 PC에서 connect_audio.sh 로 SSH 접속했는지 확인"
        echo "    2. 로컬 PC의 PulseAudio TCP 모듈이 활성화되었는지 확인:"
        echo "       pactl load-module module-native-protocol-tcp auth-ip-acl=127.0.0.1"
        echo "    3. SSH 접속 시 -R ${PULSE_REMOTE_PORT}:localhost:4713 옵션이 포함되었는지 확인"
        exit 1
    fi
else
    echo "  pactl 미설치 - 연결 확인 생략 (실행 후 에러 발생 시 연결을 확인하세요)"
fi

# ── 3. CUDA PATH + venv 활성화 + 앱 실행 ──
echo ""
echo "[3/3] 앱 실행 ..."

export PATH="/usr/local/cuda-12.6/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda-12.6/lib64:${LD_LIBRARY_PATH:-}"

if [ -f "$PROJECT_DIR/.venv/bin/activate" ]; then
    source "$PROJECT_DIR/.venv/bin/activate"
elif [ -f /opt/venv/bin/activate ]; then
    source /opt/venv/bin/activate
fi

APP_ARGS="${*:-listen --tts}"
echo "  명령: python -m src.app $APP_ARGS"
echo ""
echo "──────────────────────────────────────"

cd "$PROJECT_DIR"
exec python -m src.app $APP_ARGS
