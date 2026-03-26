#!/bin/bash
# ─────────────────────────────────────────────────────────
#  Talos AIBot - Docker Entrypoint
#
#  설정된 환경변수에 따라 앱을 자동으로 실행합니다.
#  MODE: listen (음성 대화), chat (텍스트 채팅), idle (대기)
# ─────────────────────────────────────────────────────────
set -e

MODE="${MODE:-listen}"
TTS_ENABLED="${TTS_ENABLED:-true}"

echo "============================================"
echo "  🤖 Talos AIBot for Jetson AGX Orin"
echo "============================================"
echo "  모드: ${MODE}"
echo "  TTS:  ${TTS_ENABLED}"
echo "  LLM:  ${LLM_BACKEND}"
echo "============================================"
echo ""

# RAG 인덱스 자동 빌드 (없으면)
if [ ! -d "/app/index_store" ] || [ -z "$(ls -A /app/index_store 2>/dev/null)" ]; then
    echo "📚 RAG 인덱스가 존재하지 않습니다. 자동 빌드를 시작합니다..."
    python3 -m src.app build-index || true
    echo ""
fi

# 모드별 앱 실행
case "${MODE}" in
    listen)
        echo "🎤 음성 대화 모드를 시작합니다..."
        if [ "${TTS_ENABLED}" = "true" ]; then
            exec python3 -m src.app listen --tts
        else
            exec python3 -m src.app listen
        fi
        ;;
    chat)
        echo "💬 텍스트 채팅 모드를 시작합니다..."
        if [ "${TTS_ENABLED}" = "true" ]; then
            exec python3 -m src.app chat --tts
        else
            exec python3 -m src.app chat
        fi
        ;;
    idle)
        echo "⏳ 대기 모드 (idle) 입니다. 수동으로 명령을 실행하려면:"
        echo "   docker exec -it talos_aibot_jetson bash"
        exec tail -f /dev/null
        ;;
    *)
        echo "❌ 알 수 없는 모드: ${MODE}"
        echo "사용 가능: listen, chat, idle"
        exit 1
        ;;
esac
