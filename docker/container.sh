#!/bin/bash
# ─────────────────────────────────────────────────────────
#  Talos AIBot - Docker container helper
#
#  Usage:
#    ./docker/container.sh build       Build the image
#    ./docker/container.sh start       Start the container
#    ./docker/container.sh enter       Enter the running container
#    ./docker/container.sh stop        Stop the container
#    ./docker/container.sh logs        Show container logs
#    ./docker/container.sh run <cmd>   Run a one-off command
#
#  Examples:
#    ./docker/container.sh run python -m src.app chat --tts
#    ./docker/container.sh run python -m src.app build-index
# ─────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
CONTAINER_NAME="talos_aibot_jetson"

show_help() {
    echo "Usage: $0 <command> [args]"
    echo ""
    echo "Commands:"
    echo "  build              Build the Docker image"
    echo "  start              Start the container (detached)"
    echo "  enter              Open a bash shell in the running container"
    echo "  stop               Stop and remove the container"
    echo "  logs               Tail container logs"
    echo "  run <cmd...>       Run a one-off command in a new container"
    echo "  help               Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 build"
    echo "  $0 start"
    echo "  $0 enter"
    echo "  $0 run python3 -m src.app chat --tts"
    echo "  $0 run python3 -m src.app build-index"
}

build_image() {
    echo "=== Building talos-aibot Docker image ==="
    echo ""
    docker compose -f "${COMPOSE_FILE}" build
    echo ""
    echo "Build complete."
}

start_container() {
    echo "=== Starting talos_aibot container ==="

    if docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo "  Container already running."
        echo "  Use '$0 enter' to open a shell."
        return
    fi

    docker compose -f "${COMPOSE_FILE}" up -d
    echo "  Container started."
    echo "  Use '$0 enter' to open a shell."
    echo "  Use '$0 logs' to see output."
}

enter_container() {
    if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo "Error: Container is not running. Start it first with '$0 start'"
        exit 1
    fi
    docker exec -it "${CONTAINER_NAME}" bash
}

stop_container() {
    if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo "Container is not running."
        return
    fi

    echo "Stopping talos_aibot container..."
    docker compose -f "${COMPOSE_FILE}" down
    echo "  Stopped."
}

show_logs() {
    docker compose -f "${COMPOSE_FILE}" logs -f --tail 100
}

run_command() {
    if [ $# -eq 0 ]; then
        echo "Error: No command specified."
        echo "Usage: $0 run <command...>"
        exit 1
    fi

    docker compose -f "${COMPOSE_FILE}" run --rm talos_aibot "$@"
}

case "${1:-help}" in
    build)   build_image ;;
    start)   start_container ;;
    enter)   enter_container ;;
    stop)    stop_container ;;
    logs)    show_logs ;;
    run)     shift; run_command "$@" ;;
    help)    show_help ;;
    *)
        echo "Error: Unknown command '$1'"
        echo ""
        show_help
        exit 1
        ;;
esac
