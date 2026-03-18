import sys
import numpy as np
import time
from src.audio.pulse import PulseRecorder

def energy(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(audio ** 2)))

print("Testing PulseAudio Remote Microphone Stream...")
try:
    with PulseRecorder(rate=16000, channels=1) as rec:
        for i in range(20):
            chunk = rec.read(int(0.3 * 16000))
            e = energy(chunk)
            print(f"[{i}] Read 0.3s chunk. Energy: {e:.5f}", flush=True)
except Exception as e:
    print(f"Error: {e}")
