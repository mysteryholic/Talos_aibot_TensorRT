from __future__ import annotations

import io
import os
import sys
import tempfile

import numpy as np
import sounddevice as sd
import soundfile as sf
from melo.api import TTS

_USE_PULSE = bool(os.environ.get("PULSE_SERVER"))


class TTSEngine:
    def __init__(self, device: str = "cuda", speed: float = 1.3):
        self._model = TTS(language="KR", device=device)
        self._speaker_id = self._model.hps.data.spk2id["KR"]
        self._speed = speed
        backend = f"PulseAudio ({os.environ.get('PULSE_SERVER')})" if _USE_PULSE else "ALSA"
        print(f"  TTS loaded: MeloTTS-Korean (device={device}, speed={speed}, audio={backend})")

    def speak(self, text: str) -> None:
        """Synthesize Korean text and play audio in real-time."""
        if not text or not text.strip():
            return

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name


        try:
            _orig_stdout = sys.stdout
            sys.stdout = io.StringIO()
            try:
                self._model.tts_to_file(text, self._speaker_id, tmp_path, speed=self._speed)
            finally:
                sys.stdout = _orig_stdout
            data, sr = sf.read(tmp_path, dtype="float32")

            if _USE_PULSE:
                from src.audio.pulse import pa_play
                pa_play(data, rate=sr)
            else:
                try:
                    sd.play(data, samplerate=sr)
                    sd.wait()
                except (sd.PortAudioError, OSError) as e:
                    print(
                        f"\n  [오류] 스피커 재생 실패: {e}\n"
                        "  원격 접속 시 PulseAudio 포워딩이 필요합니다:\n"
                        "    1. 로컬 PC: ./scripts/connect_audio.sh <로봇PC_IP>\n"
                        "    2. 로봇 PC: ./scripts/run_with_audio.sh\n"
                        "  또는: export PULSE_SERVER=tcp:localhost:24713"
                    )
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def synthesize_to_file(self, text: str, output_path: str) -> str:
        """Synthesize Korean text and save to WAV file."""
        if not text or not text.strip():
            return ""

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        self._model.tts_to_file(text, self._speaker_id, output_path, speed=self._speed)
        return output_path


_instance: TTSEngine | None = None


def get_tts_engine() -> TTSEngine:
    global _instance
    if _instance is None:
        from src.config import TTS_SPEED, TTS_DEVICE
        _instance = TTSEngine(device=TTS_DEVICE, speed=TTS_SPEED)
    return _instance
