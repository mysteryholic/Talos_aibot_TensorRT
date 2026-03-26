#!/bin/bash
# ---------------------------------------------------------
# YOLOv8-Pose TensorRT Engine Build & INT8 Quantization Script
# ---------------------------------------------------------

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/.."

echo "=== YOLOv8-Pose TensorRT Export for Jetson Orin ==="
echo ""
echo "[INFO] Ensure you are running this inside the Docker container!"
echo "If not, run: ./docker/container.sh run bash scripts/build_yolo_engine.sh"
echo ""

# Download the model if doesn't exist
if [ ! -f "models/yolov8n-pose.pt" ]; then
    echo "Downloading yolov8n-pose.pt..."
    wget -q https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n-pose.pt -O models/yolov8n-pose.pt
fi

echo "--- 1. Exporting to FP16 (Recommended for Orin) ---"
python3 -c "from ultralytics import YOLO; YOLO('models/yolov8n-pose.pt').export(format='engine', device=0, half=True)"

echo ""
echo "--- 2. How to Export to INT8 (Advanced VRAM Saving) ---"
echo "To export to INT8, you need a calibration dataset (e.g., COCO or custom images)."
echo "Command:"
echo "  yolo export model=models/yolov8n-pose.pt format=engine device=0 int8=True data=coco8-pose.yaml"
echo ""
echo "[Note] The INT8 export might drop minimal accuracy but saves ~50% VRAM."
echo "If you want to use the INT8 or FP16 engine, just rename it to 'yolov8n-pose.engine'"
echo "and place it in the same directory where vision_engine.py is running (or update the model_path)."
echo ""
echo "Done! The .engine file has been created in the models directory."
