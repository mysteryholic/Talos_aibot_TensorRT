#!/bin/bash
# ─────────────────────────────────────────────────────────
#  Docker + NVIDIA Container Toolkit 설치 스크립트
#
#  Usage:
#    sudo ./docker/setup_docker.sh
# ─────────────────────────────────────────────────────────
set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "Error: sudo 권한이 필요합니다."
    echo "  sudo $0"
    exit 1
fi

REAL_USER="${SUDO_USER:-$USER}"

echo "============================================"
echo "  Docker + NVIDIA Container Toolkit 설치"
echo "============================================"
echo ""

# ── 1. Docker Engine ──
echo "[1/4] Docker Engine 설치 ..."
if command -v docker &>/dev/null; then
    echo "  이미 설치됨: $(docker --version)"
else
    apt-get update -qq
    apt-get install -y -qq ca-certificates curl gnupg

    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
        | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg

    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
        > /etc/apt/sources.list.d/docker.list

    apt-get update -qq
    apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin

    echo "  Docker 설치 완료: $(docker --version)"
fi

# ── 2. Add user to docker group ──
echo ""
echo "[2/4] docker 그룹에 사용자 추가 ..."
if groups "$REAL_USER" | grep -q docker; then
    echo "  $REAL_USER 이미 docker 그룹에 포함됨"
else
    usermod -aG docker "$REAL_USER"
    echo "  $REAL_USER → docker 그룹 추가 완료"
    echo "  (적용하려면 로그아웃 후 재로그인 또는: newgrp docker)"
fi

# ── 3. NVIDIA Container Toolkit ──
echo ""
echo "[3/4] NVIDIA Container Toolkit 설치 ..."
if command -v nvidia-container-cli &>/dev/null; then
    echo "  이미 설치됨"
else
    curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
        | gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg

    curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
        | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
        > /etc/apt/sources.list.d/nvidia-container-toolkit.list

    apt-get update -qq
    apt-get install -y -qq nvidia-container-toolkit

    nvidia-ctk runtime configure --runtime=docker
    systemctl restart docker

    echo "  NVIDIA Container Toolkit 설치 완료"
fi

# ── 4. Verify ──
echo ""
echo "[4/4] 설치 확인 ..."
docker --version
nvidia-container-cli --version 2>/dev/null || echo "  (nvidia-container-cli 확인 후 재부팅 필요할 수 있음)"

echo ""
echo "============================================"
echo "  설치 완료!"
echo "============================================"
echo ""
echo "  다음 단계:"
echo "    newgrp docker              # (또는 재로그인)"
echo "    ./docker/container.sh build"
echo "    ./docker/container.sh start"
echo "    ./docker/container.sh enter"
echo ""
