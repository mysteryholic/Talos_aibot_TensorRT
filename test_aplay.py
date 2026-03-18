import subprocess
import numpy as np

# Create 1 second of 440Hz sine wave, 16-bit, 44100Hz, mono
sr = 44100
t = np.linspace(0, 1, sr, False)
audio = np.sin(440 * 2 * np.pi * t)
data = (audio * 32767).astype(np.int16)

cmd = ["aplay", "-D", "plughw:0,0", "-f", "S16_LE", "-c", "1", "-r", str(sr)]
print("Running command:", " ".join(cmd))
try:
    res = subprocess.run(cmd, input=data.tobytes(), capture_output=True, text=True)
    print("Return code:", res.returncode)
    print("STDOUT:", res.stdout)
    print("STDERR:", res.stderr)
except Exception as e:
    print("Exception:", e)

# Test with 2 channels
print("\n--- Testing Stereo ---")
data2 = np.column_stack((data, data))
cmd2 = ["aplay", "-D", "plughw:0,0", "-f", "S16_LE", "-c", "2", "-r", str(sr)]
print("Running command:", " ".join(cmd2))
try:
    res2 = subprocess.run(cmd2, input=data2.tobytes(), capture_output=True, text=True)
    print("Return code:", res2.returncode)
    print("STDOUT:", res2.stdout)
    print("STDERR:", res2.stderr)
except Exception as e:
    print("Exception:", e)
