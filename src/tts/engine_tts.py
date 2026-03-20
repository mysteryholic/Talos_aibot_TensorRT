from __future__ import annotations

import io
import os
import sys
import tempfile
import subprocess
import threading
import queue

import numpy as np
import soundfile as sf
import librosa
from melo.api import TTS

class TTSEngine:
    def __init__(self, device: str = "cuda", speed: float = 1.3): # cpu -> cuda로 기본값 변경 또는 매개변수 받기
        self._model = TTS(language="KR", device=device) # device 변수 적용
        self._speaker_id = self._model.hps.data.spk2id["KR"]
        self._speed = speed
        print(f"  TTS loaded: MeloTTS-Korean (device={device}, speed={speed}, audio=Default System Route)")

        # Async Streaming Queue & Thread
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def _worker_loop(self) -> None:
        """Background thread to process TTS synthesis and playback sequentially."""
        while True:
            text = self._queue.get()
            if text is None:
                # Stop signal
                self._queue.task_done()
                break
            
            try:
                self._synthesize_and_play(text)
            except Exception as e:
                print(f"  [TTS 배경 스레드 오류] {e}")
            finally:
                self._queue.task_done()

    def _synthesize_and_play(self, text: str) -> None:
        """Blocks until the single sentence is synthesized and played."""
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
                # 1. Format matching
                data, sr = librosa.load(tmp_path, sr=48000)
                max_amp = np.max(np.abs(data))
                if max_amp > 0:
                    data = data / max_amp
                if len(data.shape) == 1:
                    data = np.column_stack((data, data))
                
                # Wake-up silence for speakers (since ALSA closes the stream between sentences)
                # Reduced to 0.5s for streaming chunk continuity
                silence_sec = 0.5
                silence_samples = int(48000 * silence_sec)
                silence = np.zeros((silence_samples, 2), dtype=data.dtype)
                
                data_with_wakeup = np.vstack((silence, data))
                sf.write(tmp_path, data_with_wakeup, 48000, subtype='PCM_16')

                tts_idx_str = os.environ.get("TTS_DEVICE_INDEX", "auto")
                if tts_idx_str.isdigit():
                    tts_idx = int(tts_idx_str)
                else:
                    from src.audio.device_utils import get_auto_speaker_index
                    tts_idx = get_auto_speaker_index()
                    if tts_idx is None:
                        tts_idx = 1
                        
                cmd = [
                    "aplay", 
                    "-q",
                    "-D", f"plughw:{tts_idx},0", 
                    tmp_path
                ]
                subprocess.run(cmd, check=True)
                
            except Exception as e:
                print(f"\n  [TTS 재생 오류] {e}")

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def speak(self, text: str) -> None:
        """Legacy synchronous / single-shot speak. Enqueues and waits."""
        if not text or not text.strip():
            return
        self._queue.put(text)
        self._queue.join()

    def speak_stream(self, text: str) -> None:
        """Asynchronously enqueue text for playback. Non-blocking."""
        if not text or not text.strip():
            return
        self._queue.put(text)

    def wait_stream_done(self) -> None:
        """Wait for all queued audio to finish playing."""
        self._queue.join()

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
        # [수정됨] config.py에서 설정된 TTS_DEVICE를 가져와서 적용하도록 변경
        from src.config import TTS_SPEED, TTS_DEVICE
        _instance = TTSEngine(device=TTS_DEVICE, speed=TTS_SPEED)
    return _instance
