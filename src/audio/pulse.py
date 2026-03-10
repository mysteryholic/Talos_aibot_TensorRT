"""Minimal PulseAudio Simple API wrapper via ctypes.

Bypasses PortAudio entirely so that PULSE_SERVER is respected for remote
audio forwarding over SSH.  Only depends on libpulse-simple.so which is
typically pre-installed on Ubuntu desktops.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import numpy as np
from typing import Optional

# ── locate libraries ────────────────────────────────────────────────
_pulse_simple_path = ctypes.util.find_library("pulse-simple")
_pulse_path = ctypes.util.find_library("pulse")

if not _pulse_simple_path or not _pulse_path:
    raise ImportError(
        "libpulse-simple / libpulse not found. "
        "Install with: sudo apt install libpulse0"
    )

_pa = ctypes.CDLL(_pulse_path)
_ps = ctypes.CDLL(_pulse_simple_path)

# ── constants ───────────────────────────────────────────────────────
PA_STREAM_RECORD = 2
PA_STREAM_PLAYBACK = 1
PA_SAMPLE_FLOAT32LE = 5
PA_SAMPLE_S16LE = 3


class _pa_sample_spec(ctypes.Structure):
    _fields_ = [
        ("format", ctypes.c_int),
        ("rate", ctypes.c_uint32),
        ("channels", ctypes.c_uint8),
    ]


# ── function signatures ────────────────────────────────────────────
_ps.pa_simple_new.restype = ctypes.c_void_p
_ps.pa_simple_new.argtypes = [
    ctypes.c_char_p,   # server (NULL = env default)
    ctypes.c_char_p,   # name
    ctypes.c_int,       # direction
    ctypes.c_char_p,   # dev (NULL = default)
    ctypes.c_char_p,   # stream_name
    ctypes.POINTER(_pa_sample_spec),
    ctypes.c_void_p,   # channel_map (NULL)
    ctypes.c_void_p,   # buffer_attr (NULL)
    ctypes.POINTER(ctypes.c_int),  # error
]

_ps.pa_simple_read.restype = ctypes.c_int
_ps.pa_simple_read.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_int),
]

_ps.pa_simple_write.restype = ctypes.c_int
_ps.pa_simple_write.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_int),
]

_ps.pa_simple_drain.restype = ctypes.c_int
_ps.pa_simple_drain.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
]

_ps.pa_simple_free.restype = None
_ps.pa_simple_free.argtypes = [ctypes.c_void_p]

_pa.pa_strerror.restype = ctypes.c_char_p
_pa.pa_strerror.argtypes = [ctypes.c_int]


def _check(ret: int, err: ctypes.c_int) -> None:
    if ret < 0:
        msg = _pa.pa_strerror(err.value).decode()
        raise RuntimeError(f"PulseAudio error: {msg}")


# ── public helpers ──────────────────────────────────────────────────

def pa_record_chunk(
    n_samples: int,
    rate: int = 16000,
    channels: int = 1,
    server: Optional[str] = None,
) -> np.ndarray:
    """Record *n_samples* of float32 audio and return as numpy array.

    Opens and closes a PulseAudio connection for each call.  This is fine
    for chunked recording (latency << chunk duration).
    """
    spec = _pa_sample_spec(PA_SAMPLE_FLOAT32LE, rate, channels)
    err = ctypes.c_int(0)

    srv = server.encode() if server else None
    s = _ps.pa_simple_new(
        srv, b"talos-stt", PA_STREAM_RECORD, None, b"record",
        ctypes.byref(spec), None, None, ctypes.byref(err),
    )
    if not s:
        msg = _pa.pa_strerror(err.value).decode()
        raise RuntimeError(f"PulseAudio 마이크 연결 실패: {msg}")

    try:
        buf = np.empty(n_samples * channels, dtype=np.float32)
        _check(
            _ps.pa_simple_read(
                s, buf.ctypes.data, buf.nbytes, ctypes.byref(err)
            ),
            err,
        )
        return buf
    finally:
        _ps.pa_simple_free(s)


class PulseRecorder:
    """Persistent recording connection (avoids per-chunk open/close)."""

    def __init__(self, rate: int = 16000, channels: int = 1,
                 server: Optional[str] = None):
        self.rate = rate
        self.channels = channels

        spec = _pa_sample_spec(PA_SAMPLE_FLOAT32LE, rate, channels)
        err = ctypes.c_int(0)
        srv = server.encode() if server else None

        self._s = _ps.pa_simple_new(
            srv, b"talos-stt", PA_STREAM_RECORD, None, b"record",
            ctypes.byref(spec), None, None, ctypes.byref(err),
        )
        if not self._s:
            msg = _pa.pa_strerror(err.value).decode()
            raise RuntimeError(f"PulseAudio 마이크 연결 실패: {msg}")

    def read(self, n_samples: int) -> np.ndarray:
        buf = np.empty(n_samples * self.channels, dtype=np.float32)
        err = ctypes.c_int(0)
        _check(
            _ps.pa_simple_read(
                self._s, buf.ctypes.data, buf.nbytes, ctypes.byref(err)
            ),
            err,
        )
        return buf

    def close(self) -> None:
        if self._s:
            _ps.pa_simple_free(self._s)
            self._s = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __del__(self):
        self.close()


def pa_play(data: np.ndarray, rate: int, server: Optional[str] = None) -> None:
    """Play a numpy float32 array through PulseAudio."""
    if data.dtype != np.float32:
        data = data.astype(np.float32)

    channels = 1 if data.ndim == 1 else data.shape[1]
    spec = _pa_sample_spec(PA_SAMPLE_FLOAT32LE, rate, channels)
    err = ctypes.c_int(0)
    srv = server.encode() if server else None

    s = _ps.pa_simple_new(
        srv, b"talos-tts", PA_STREAM_PLAYBACK, None, b"playback",
        ctypes.byref(spec), None, None, ctypes.byref(err),
    )
    if not s:
        msg = _pa.pa_strerror(err.value).decode()
        raise RuntimeError(f"PulseAudio 스피커 연결 실패: {msg}")

    try:
        flat = data.flatten()
        _check(
            _ps.pa_simple_write(
                s, flat.ctypes.data, flat.nbytes, ctypes.byref(err)
            ),
            err,
        )
        _check(_ps.pa_simple_drain(s, ctypes.byref(err)), err)
    finally:
        _ps.pa_simple_free(s)


def is_pulse_available() -> bool:
    """Quick check: can we connect to a PulseAudio server at all?"""
    spec = _pa_sample_spec(PA_SAMPLE_FLOAT32LE, 16000, 1)
    err = ctypes.c_int(0)
    s = _ps.pa_simple_new(
        None, b"talos-probe", PA_STREAM_RECORD, None, b"probe",
        ctypes.byref(spec), None, None, ctypes.byref(err),
    )
    if s:
        _ps.pa_simple_free(s)
        return True
    return False
