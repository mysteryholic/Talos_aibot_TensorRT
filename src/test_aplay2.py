import subprocess
import numpy as np

sr = 48000
t = np.linspace(0, 1, sr, False)
audio = np.sin(440 * 2 * np.pi * t)
data = (audio * 32767).astype(np.int16)
stereo_data = np.column_stack((data, data))

def test_device(device_name):
    cmd = ["aplay", "-D", device_name, "-f", "S16_LE", "-c", "2", "-r", str(sr)]
    print(f"\n--- Testing Device: {device_name} ---")
    print("Command:", " ".join(cmd))
    try:
        res = subprocess.run(cmd, input=stereo_data.tobytes(), capture_output=True)
        print("Return code:", res.returncode)
        if res.stderr: print("STDERR:", res.stderr.decode('utf-8').strip())
    except Exception as e:
        print("Exception:", e)

test_device("plughw:0,0")
test_device("hw:0,0")
test_device("default")
