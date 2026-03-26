from __future__ import annotations

import collections
import os
import sys
import time
import numpy as np
import sounddevice as sd
import soxr
from faster_whisper import WhisperModel

TARGET_RATE = 16000
CHUNK_SEC = 0.3
PRE_SPEECH_BUFFER = 3  # keep N chunks before speech start so first syllable isn't cut

# 마이크(STT)는 도커 내부의 ALSA 하드웨어를 직접 사용
_USE_PULSE = False


def _pick_device_rate() -> tuple[int, int]:
    import os
    import sounddevice as sd
    
    env_str = os.environ.get("STT_DEVICE_INDEX", "auto")
    if env_str.isdigit():
        dev_idx = int(env_str)
    else:
        from src.audio.device_utils import get_auto_mic_index
        auto_idx = get_auto_mic_index()
        dev_idx = auto_idx if auto_idx is not None else sd.default.device[0]

    try:
        info = sd.query_devices(dev_idx)
        native = int(info["default_samplerate"])
        return dev_idx, native
    except Exception as e:
        print(f"  [경고] 장치 검색 오류: {e}")
        return dev_idx, 16000


class STTEngine:
    def __init__(
        self,
        model_size: str = "small",
        language: str = "ko",
        device: str = "cuda",
        compute_type: str = "float16",
        silence_thresh: float = 0.008,
        silence_duration: float = 2.5,
    ):
        print(f"  STT loading: faster-whisper ({model_size}, device={device}, compute={compute_type}, lang={language}) ...")
        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)
        self._language = language
        self._silence_thresh = silence_thresh
        self._silence_duration = silence_duration

        self._use_pulse = _USE_PULSE
        if self._use_pulse:
            from src.audio.pulse import PulseRecorder  # noqa: F811
            self._hw_rate = TARGET_RATE
            self._need_resample = False
            try:
                probe = PulseRecorder(rate=TARGET_RATE)
                probe.close()
                backend = f"PulseAudio ({os.environ.get('PULSE_SERVER')})"
            except Exception as e:
                print(f"  [경고] PulseAudio 마이크 연결 실패: {e}")
                print(f"  [알림] 마이크는 로컬 장치(ALSA)로 우회합니다.")
                self._use_pulse = False
                self._dev_idx, self._hw_rate = _pick_device_rate()
                self._need_resample = (self._hw_rate != TARGET_RATE)
                backend = f"ALSA hw={self._hw_rate}Hz" + (f"→{TARGET_RATE}Hz" if self._need_resample else "")
        else:
            self._dev_idx, self._hw_rate = _pick_device_rate()
            self._need_resample = (self._hw_rate != TARGET_RATE)
            backend = f"ALSA hw={self._hw_rate}Hz" + (f"→{TARGET_RATE}Hz" if self._need_resample else "")

        print(f"  STT ready  (silence_thresh={silence_thresh}, silence_duration={silence_duration}s, {backend})")

    def _energy(self, audio: np.ndarray) -> float:
        """RMS energy of audio chunk."""
        return float(np.sqrt(np.mean(audio ** 2)))

    def _is_silent(self, audio: np.ndarray) -> bool:
        return self._energy(audio) < self._silence_thresh

    def _record_pulse(self) -> np.ndarray:
        """Record via PulseAudio Simple API (respects PULSE_SERVER)."""
        from src.audio.pulse import PulseRecorder

        chunk_samples = int(CHUNK_SEC * TARGET_RATE)
        max_silent_chunks = int(self._silence_duration / CHUNK_SEC)

        print("\n=== Listening (speak now, silence to stop) ===")
        sys.stdout.flush()

        ring_buffer: collections.deque[np.ndarray] = collections.deque(maxlen=PRE_SPEECH_BUFFER)
        frames: list[np.ndarray] = []
        silent_chunks = 0
        speech_started = False

        try:
            rec = PulseRecorder(rate=TARGET_RATE, channels=1)
        except RuntimeError as e:
            raise RuntimeError(
                f"PulseAudio 마이크 연결 실패: {e}\n\n"
                "SSH 오디오 포워딩 확인:\n"
                "  1. 로컬 PC: ./scripts/connect_audio.sh <로봇PC_IP>\n"
                "  2. 로봇 PC: ./scripts/run_with_audio.sh"
            ) from e

        with rec:
            while True:
                chunk = rec.read(chunk_samples)
                energy = self._energy(chunk)

                if not speech_started:
                    ring_buffer.append(chunk)
                    if not self._is_silent(chunk):
                        speech_started = True
                        frames.extend(ring_buffer)
                        ring_buffer.clear()
                        print(f"  ... speech detected (energy={energy:.4f})", flush=True)
                else:
                    frames.append(chunk)
                    if self._is_silent(chunk):
                        silent_chunks += 1
                        if silent_chunks >= max_silent_chunks:
                            break
                    else:
                        silent_chunks = 0

        audio = np.concatenate(frames)
        duration = len(audio) / TARGET_RATE
        print(f"  ... recorded {duration:.1f}s")
        return audio

    def _record_sounddevice(self) -> np.ndarray:
        """Record via sounddevice / PortAudio (local ALSA)."""
        hw_rate = self._hw_rate
        chunk_samples = int(CHUNK_SEC * hw_rate)
        max_silent_chunks = int(self._silence_duration / CHUNK_SEC)

        print(f"\n=== Listening (장치: {self._dev_idx}번, int16 호환 모드) ===")
        sys.stdout.flush()

        ring_buffer = collections.deque(maxlen=PRE_SPEECH_BUFFER)
        frames = []
        silent_chunks = 0
        speech_started = False

        try:
            stream_ctx = sd.InputStream(device=self._dev_idx, samplerate=hw_rate, channels=1, dtype="int16",
                                        blocksize=chunk_samples)
        except Exception as e:
            raise RuntimeError(f"마이크 연결 실패: {e}") from e

        with stream_ctx as stream:
            while True:
                raw_chunk, _ = stream.read(chunk_samples)

                # int16 → float32 변환 (볼륨 2배 증폭)
                chunk = (raw_chunk.flatten().astype(np.float32) / 32768.0) * 2.0
                energy = self._energy(chunk)

                print(f"  [Debug] 마이크 에너지 레벨: {energy:.5f}", end='\r')

                if not speech_started:
                    ring_buffer.append(chunk)
                    if not self._is_silent(chunk):
                        speech_started = True
                        frames.extend(ring_buffer)
                        ring_buffer.clear()
                        print(f"\n  ... speech detected (energy={energy:.4f})", flush=True)
                else:
                    frames.append(chunk)
                    if self._is_silent(chunk):
                        silent_chunks += 1
                        if silent_chunks >= max_silent_chunks:
                            break
                    else:
                        silent_chunks = 0

        audio = np.concatenate(frames)
        
        if self._need_resample:
            audio = soxr.resample(audio, hw_rate, TARGET_RATE)

        duration = len(audio) / TARGET_RATE
        print(f"  ... recorded {duration:.1f}s")
        return audio

    def record(self) -> np.ndarray:
        """Record from microphone until the user stops speaking."""
        if self._use_pulse:
            return self._record_pulse()
        return self._record_sounddevice()

    @staticmethod
    def playback(audio: np.ndarray) -> None:
        """Play back recorded audio so the user can verify what was captured."""
        duration = len(audio) / TARGET_RATE
        print(f"  ... playing back recording ({duration:.1f}s) ...")
        if _USE_PULSE:
            from src.audio.pulse import pa_play
            pa_play(audio, rate=TARGET_RATE)
        else:
            dev_str = os.environ.get("TTS_DEVICE_INDEX", "auto")
            dev_idx = None
            if dev_str.isdigit():
                dev_idx = int(dev_str)
            else:
                from src.audio.device_utils import get_auto_speaker_index
                dev_idx = get_auto_speaker_index()

            if dev_idx is not None:
                try:
                    sd.play(audio, samplerate=TARGET_RATE, device=dev_idx)
                except ValueError:
                    sd.play(audio, samplerate=TARGET_RATE)
            else:
                sd.play(audio, samplerate=TARGET_RATE)
            sd.wait()

    def _preprocess_audio(self, audio: np.ndarray) -> np.ndarray:
        """오디오 전처리: 노이즈 게이트 + 정규화 → 인식 정확도 향상."""
        # 1. 노이즈 게이트: 아주 작은 소리(배경 소음) 제거
        noise_gate = 0.01
        audio = np.where(np.abs(audio) < noise_gate, 0.0, audio)
        
        # 2. 정규화: 최대 진폭을 0.95로 맞춰서 Whisper에 일정한 볼륨 전달
        max_amp = np.max(np.abs(audio))
        if max_amp > 0.01:
            audio = audio * (0.95 / max_amp)
        
        return audio.astype(np.float32)

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe numpy audio array to text.
        
        핵심 최적화:
        - vad_filter=False (녹음 단계에서 이미 VAD 처리, Silero 중복 제거)
        - 오디오 전처리로 노이즈 제거 + 볼륨 정규화
        """
        audio = self._preprocess_audio(audio)
        t0 = time.time()
        segments, info = self._model.transcribe(
            audio,
            language=self._language,
            beam_size=5,
            vad_filter=False,
            initial_prompt="건물 안내, 화장실, 엘리베이터, 회의실, 로비, 카페에 대한 한국어 질문입니다.",
            temperature=0.0,
            no_speech_threshold=0.5,
            condition_on_previous_text=False,
        )
        text = "".join(seg.text for seg in segments).strip()
        print(f"  ⚡ STT 소요: {time.time() - t0:.2f}s")
        
        # [DASHBOARD]
        if text:
            try:
                from src.web.dashboard import add_log
                add_log("MIC", text)
            except Exception: pass
            
        return text

    def listen(self, playback: bool = False) -> str:
        """Record + optionally play back + transcribe."""
        audio = self.record()
        if len(audio) < TARGET_RATE * 0.3:
            return ""
        if playback:
            self.playback(audio)
        print("  ... transcribing ...", flush=True)
        text = self.transcribe(audio)
        print(f"  STT result: \"{text}\"")
        return text


_instance: STTEngine | None = None


def get_stt_engine() -> STTEngine:
    global _instance
    if _instance is None:
        from src.config import (
            STT_MODEL_SIZE, STT_LANGUAGE, STT_DEVICE, STT_COMPUTE_TYPE,
            STT_SILENCE_THRESH, STT_SILENCE_DURATION,
        )
        _instance = STTEngine(
            model_size=STT_MODEL_SIZE,
            language=STT_LANGUAGE,
            device=STT_DEVICE,
            compute_type=STT_COMPUTE_TYPE,
            silence_thresh=STT_SILENCE_THRESH,
            silence_duration=STT_SILENCE_DURATION,
        )
    return _instance