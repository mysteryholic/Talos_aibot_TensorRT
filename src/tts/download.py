"""Download Kokoro TTS model files.

Usage:
    python -m src.tts.download
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

_BASE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
_FILES = [
    "kokoro-v1.0.onnx",
    "voices-v1.0.bin",
]


def download_voice(model_dir: str | None = None) -> None:
    if model_dir is None:
        from src.config import TTS_MODEL_DIR
        model_dir = TTS_MODEL_DIR

    dest = Path(model_dir)
    dest.mkdir(parents=True, exist_ok=True)

    for fname in _FILES:
        target = dest / fname
        if target.exists():
            print(f"  Already exists: {target}")
            continue

        url = f"{_BASE_URL}/{fname}"
        print(f"  Downloading {fname} ...")
        urllib.request.urlretrieve(url, str(target))
        size_mb = target.stat().st_size / (1024 * 1024)
        print(f"  Saved: {target} ({size_mb:.1f} MB)")

    print("Done. Kokoro TTS model is ready.")


if __name__ == "__main__":
    download_voice()
