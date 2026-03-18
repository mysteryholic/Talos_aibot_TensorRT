from __future__ import annotations

import io
import os
import sys
import tempfile
import subprocess

import numpy as np
import soundfile as sf
import librosa
from melo.api import TTS

class TTSEngine:
    def __init__(self, device: str = "cpu", speed: float = 1.3):
        self._model = TTS(language="KR", device="cpu")
        self._speaker_id = self._model.hps.data.spk2id["KR"]
        self._speed = speed
        print(f"  TTS loaded: MeloTTS-Korean (device=cpu, speed={speed}, audio=Default System Route with Wakeup)")

    def speak(self, text: str) -> None:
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

            try:
                # 1. 포맷 맞추기
                data, sr = librosa.load(tmp_path, sr=48000)
                max_amp = np.max(np.abs(data))
                if max_amp > 0:
                    data = data / max_amp
                if len(data.shape) == 1:
                    data = np.column_stack((data, data))
                
                # ---------------------------------------------------------
                # [핵심 해결책] 스피커 절전모드 깨우기용 2.5초 무음 패딩 추가
                # ---------------------------------------------------------
                silence_sec = 2.5
                silence_samples = int(48000 * silence_sec)
                silence = np.zeros((silence_samples, 2), dtype=data.dtype)
                
                # 무음 2.5초를 실제 AI 목소리 앞에 붙임
                data_with_wakeup = np.vstack((silence, data))

                # 저장
                sf.write(tmp_path, data_with_wakeup, 48000, subtype='PCM_16')

                # [최종 복구] aplay 사용
                # PulseAudio(paplay) 연동은 권한 문제로 오디오 스트림이 호스트에서 Drop 되는 현상이 있습니다.
                # 컨테이너와 ALSA 데드락 문제가 해결되었으므로 원래의 aplay가 가장 안정적입니다.
<<<<<<< HEAD
                tts_idx = os.environ.get("TTS_DEVICE_INDEX", "1")
=======
                tts_idx_str = os.environ.get("TTS_DEVICE_INDEX", "auto")
                if tts_idx_str.isdigit():
                    tts_idx = int(tts_idx_str)
                else:
                    from src.audio.device_utils import get_auto_speaker_index
                    tts_idx = get_auto_speaker_index()
                    if tts_idx is None:
                        tts_idx = 1  # Fallback
                        
>>>>>>> 0ef693b (auto_detect_audiodevice)
                cmd = [
                    "aplay", 
                    "-D", f"plughw:{tts_idx},0", 
                    tmp_path
                ]
                subprocess.run(cmd, check=True)
                
            except Exception as e:
                print(f"\n  [오류] 재생 실패: {e}")

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def synthesize_to_file(self, text: str, output_path: str) -> str:
        if not text or not text.strip():
            return ""
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        self._model.tts_to_file(text, self._speaker_id, output_path, speed=self._speed)
        return output_path

_instance: TTSEngine | None = None

def get_tts_engine() -> TTSEngine:
    global _instance
    if _instance is None:
        from src.config import TTS_SPEED
        _instance = TTSEngine(device="cpu", speed=TTS_SPEED)
    return _instance
