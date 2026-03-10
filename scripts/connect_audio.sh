#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────
#  connect_audio.sh
#
#  로컬 PC에서 실행하는 스크립트.
#  PulseAudio TCP 모듈을 활성화하고, SSH reverse-port-forwarding으로
#  로봇 PC에 접속합니다. 접속 후 로봇 PC에서 sounddevice가
#  로컬 마이크/스피커를 사용할 수 있습니다.
#
#  사용법:
#    ./scripts/connect_audio.sh <로봇PC_IP_또는_호스트명>
#    ./scripts/connect_audio.sh 100.64.0.5          # Tailscale IP
#    ./scripts/connect_audio.sh robotis-pc           # hostname
#    ./scripts/connect_audio.sh robotis@100.64.0.5   # user@host
# ─────────────────────────────────────────────────────────
set -euo pipefail

REMOTE="${1:-}"
if [ -z "$REMOTE" ]; then
    echo "사용법: $0 <로봇PC_IP_또는_호스트명>"
    echo ""
    echo "예시:"
    echo "  $0 100.64.0.5"
    echo "  $0 robotis@100.64.0.5"
    echo "  $0 robotis-pc"
    exit 1
fi

PULSE_PORT=4713
REMOTE_PORT=24713

echo "=== PulseAudio 원격 오디오 포워딩 ==="
echo ""

# ── 1. PulseAudio / PipeWire TCP 모듈 활성화 ──
echo "[1/3] PulseAudio TCP 모듈 활성화 ..."
if pactl load-module module-native-protocol-tcp auth-ip-acl="127.0.0.1" 2>/dev/null; then
    echo "  module-native-protocol-tcp 로드 완료 (port $PULSE_PORT)"
elif pactl list modules short 2>/dev/null | grep -q "module-native-protocol-tcp"; then
    echo "  module-native-protocol-tcp 이미 활성화됨"
else
    echo "  [경고] PulseAudio TCP 모듈 활성화 실패"
    echo "  수동으로 실행해 주세요:"
    echo "    pactl load-module module-native-protocol-tcp auth-ip-acl=127.0.0.1"
    exit 1
fi

# ── 2. 오디오 디바이스 확인 ──
echo ""
echo "[2/3] 로컬 오디오 디바이스 확인 ..."
if command -v pactl &>/dev/null; then
    DEFAULT_SOURCE=$(pactl get-default-source 2>/dev/null || echo "unknown")
    DEFAULT_SINK=$(pactl get-default-sink 2>/dev/null || echo "unknown")
    echo "  마이크(source): $DEFAULT_SOURCE"
    echo "  스피커(sink):   $DEFAULT_SINK"
else
    echo "  pactl 없음 - 디바이스 확인 생략"
fi

# ── 3. SSH 접속 (reverse port forwarding) ──
echo ""
echo "[3/3] SSH 접속 (오디오 포워딩 포함) ..."
echo "  로컬 :$PULSE_PORT  ←──  원격 :$REMOTE_PORT"
echo ""
echo "  접속 후 로봇 PC에서 다음을 실행하세요:"
echo "    cd ~/Desktop/talos_aibot"
echo "    ./scripts/run_with_audio.sh"
echo ""
echo "──────────────────────────────────────"

exec ssh -R "${REMOTE_PORT}:localhost:${PULSE_PORT}" "$REMOTE"
