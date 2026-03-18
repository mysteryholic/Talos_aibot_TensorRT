import numpy as np
from src.audio.pulse import pa_play

sr = 48000
t = np.linspace(0, 1, sr, False)
audio = np.sin(440 * 2 * np.pi * t)
data = (audio * 32767).astype(np.int16)

try:
    print("Testing PulseAudio TCP...")
    pa_play(data, rate=sr)
    print("Success!")
except Exception as e:
    print("Error:", e)
