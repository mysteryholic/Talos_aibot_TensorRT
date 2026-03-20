from __future__ import annotations

import io
import os
import sys
import tempfile
import subprocess

import numpy as np
import soundfile as sf
import librosa
import sys
import torch
import soundfile as sf

# ---------------------------------------------------------------------------------------------------------------------
# [HOTFIX] C++ ABI 붕괴 문제 해결을 위한 torchaudio 모듈 완전 가짜(Mock) 구현
# MeloTTS는 실제 C++ 연산을 쓰지 않고 오직 `torchaudio.load()` 하나만 사용합니다.
# 따라서 엉망진창인 torchaudio 라이브러리 설치를 아예 생략하고 여기서 soundfile로 완벽히 똑같이 작동하게 흉내냅니다!
class MockTorchaudio:
    @staticmethod
    def load(full_path, frame_offset=0, num_frames=-1, normalize=True, channels_first=True):
        wav, sr = sf.read(full_path)
        tensor = torch.from_numpy(wav).float()
        if len(tensor.shape) == 1:
            tensor = tensor.unsqueeze(0)
        elif not channels_first:
            tensor = tensor.t()
        return tensor, sr

sys.modules['torchaudio'] = MockTorchaudio()
# ---------------------------------------------------------------------------------------------------------------------

import threading
import queue
import time
from melo.api import TTS

class TTSEngine:
    def __init__(self, device: str = "cpu", speed: float = 1.3):
        self._model = TTS(language="KR", device=device)
        self._speaker_id = self._model.hps.data.spk2id["KR"]
        self._speed = speed
        
        self._queue = queue.Queue()
        self._last_speak_time = 0.0
        self._worker = threading.Thread(target=self._play_worker, daemon=True)
        self._worker.start()
        
        print(f"  TTS loaded: MeloTTS-Korean (device={device}, speed={speed}, audio=Background Worker Route)")

    def speak(self, text: str) -> None:
        """Enqueue text for TTS. Non-blocking."""
        if not text or not text.strip():
            return
        self._queue.put(text)

    def speak_stream(self, text: str) -> None:
        """Alias for speak() — non-blocking enqueue for streaming pipeline."""
        self.speak(text)

    def wait_done(self) -> None:
        self._queue.join()

    def wait_stream_done(self) -> None:
        """Alias for wait_done() — waits for all queued audio to finish."""
        self._queue.join()

    def _play_worker(self) -> None:
        while True:
            text = self._queue.get()
            if text is None:
                break
                
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name

            try:
<<<<<<< HEAD
=======
                t_synth = time.time()
>>>>>>> f5ea495 (speed improvement)
                _orig_stdout = sys.stdout
                sys.stdout = io.StringIO()
                try:
                    self._model.tts_to_file(text, self._speaker_id, tmp_path, speed=self._speed)
                finally:
                    sys.stdout = _orig_stdout
<<<<<<< HEAD

                try:
                    # 1. 포맷 맞추기
                    data, sr = librosa.load(tmp_path, sr=48000)
=======
                synth_dur = time.time() - t_synth

                try:
                    t_proc = time.time()
                    # soxr 리샘플링 (librosa보다 5-10배 빠름)
                    import soxr
                    data, orig_sr = sf.read(tmp_path, dtype='float32')
                    if orig_sr != 48000:
                        data = soxr.resample(data, orig_sr, 48000)
                    
>>>>>>> f5ea495 (speed improvement)
                    max_amp = np.max(np.abs(data))
                    if max_amp > 0:
                        data = data / max_amp
                    if len(data.shape) == 1:
                        data = np.column_stack((data, data))
                    
<<<<<<< HEAD
                    # ---------------------------------------------------------
                    # [핵심 해결책] 스피커 절전모드 깨우기용 동적 무음 패딩 추가
                    # ---------------------------------------------------------
                    current_time = time.time()
                    # 이전 재생이 끝난 지 3초 이상 지났다면 절전모드 진입으로 간주하여 패딩 추가
=======
                    # 스피커 절전모드 깨우기용 무음 패딩
                    current_time = time.time()
>>>>>>> f5ea495 (speed improvement)
                    if self._last_speak_time == 0.0 or (current_time - self._last_speak_time > 1.5):
                        silence_sec = 0.3
                        silence_samples = int(48000 * silence_sec)
                        silence = np.zeros((silence_samples, 2), dtype=data.dtype)
                        data_with_wakeup = np.vstack((silence, data))
                    else:
                        data_with_wakeup = data

<<<<<<< HEAD
                    # 저장
                    sf.write(tmp_path, data_with_wakeup, 48000, subtype='PCM_16')

                    # [최종 복구] aplay 사용
=======
                    sf.write(tmp_path, data_with_wakeup, 48000, subtype='PCM_16')
                    proc_dur = time.time() - t_proc

                    # aplay 재생
>>>>>>> f5ea495 (speed improvement)
                    tts_idx_str = os.environ.get("TTS_DEVICE_INDEX", "auto")
                    if tts_idx_str.isdigit():
                        tts_idx = int(tts_idx_str)
                    else:
                        from src.audio.device_utils import get_auto_speaker_index
                        tts_idx = get_auto_speaker_index()
                        if tts_idx is None:
                            tts_idx = 1  # Fallback
                            
                    cmd = [
                        "aplay", 
                        "-D", f"plughw:{tts_idx},0", 
                        tmp_path
                    ]
<<<<<<< HEAD
                    subprocess.run(cmd, check=True)
                    
                    self._last_speak_time = time.time()
=======
                    t_play = time.time()
                    subprocess.run(cmd, check=True)
                    play_dur = time.time() - t_play
                    
                    self._last_speak_time = time.time()
                    print(f"  ⚡ TTS 합성: {synth_dur:.2f}s | 처리: {proc_dur:.2f}s | 재생: {play_dur:.2f}s")
>>>>>>> f5ea495 (speed improvement)
                    
                except Exception as e:
                    print(f"\n  [오류] 재생 실패: {e}")

            finally:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                self._queue.task_done()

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
        from src.config import TTS_SPEED, TTS_DEVICE
        _instance = TTSEngine(device=TTS_DEVICE, speed=TTS_SPEED)
    return _instance
