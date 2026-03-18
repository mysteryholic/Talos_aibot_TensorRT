import subprocess
import numpy as np

print("Generating 1 sec of 440Hz sine wave...")
sr = 48000
t = np.linspace(0, 1, sr, False)
audio = np.sin(440 * 2 * np.pi * t)
data = (audio * 32767).astype(np.int16)

def test_aplay(channels, rate, format="S16_LE"):
    cmd = ["aplay", "-D", "plughw:0,0", "-f", format, "-c", str(channels), "-r", str(rate)]
    print(f"\nRunning command: {' '.join(cmd)}")
    try:
        if channels == 2:
            test_data = np.column_stack((data, data))
        else:
            test_data = data
            
        res = subprocess.run(cmd, input=test_data.tobytes(), capture_output=True)
        print("Return code:", res.returncode)
        if res.stdout: print("STDOUT:", res.stdout.decode('utf-8').strip())
        if res.stderr: print("STDERR:", res.stderr.decode('utf-8').strip())
    except Exception as e:
        print("Exception:", e)

print("\n--- Testing Mono (what the bot uses) ---")
test_aplay(1, sr)

print("\n--- Testing Stereo (what speaker-test used) ---")
test_aplay(2, sr)
