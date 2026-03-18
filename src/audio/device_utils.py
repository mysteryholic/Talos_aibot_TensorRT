import subprocess
import re
import sys

def get_auto_speaker_index() -> int | None:
    """
    Find the best ALSA speaker (playback) card index.
    Prioritizes:
      1. Internal APE (Tegra) Speaker / Headphone jack
      2. Known good USB Audio outputs
    Ignores non-functional hubs like Microchip.
    """
    try:
        result = subprocess.run(["aplay", "-l"], capture_output=True, text=True, check=True)
    except Exception as e:
        print(f"  [오디오 감지] 스피커 목록을 가져오지 못했습니다: {e}")
        return None

    cards = {}
    for line in result.stdout.split('\n'):
        match = re.search(r'^card (\d+): (.*?) \[.*?\], device (\d+): (.*?) \[.*?\]', line)
        if match:
            card_id, card_name, device_id, device_name = match.groups()
            cards[int(card_id)] = card_name.lower()

    # Priority 1: Tegra APE (Built-in Audio jack)
    for card_id, name in cards.items():
        if "tegra" in name or "ape" in name:
            return card_id

    # Priority 2: Standard USB Audio
    for card_id, name in cards.items():
        if "usb audio" in name:
            return card_id

    print("  [오디오 감지] 적합한 스피커를 자동으로 찾지 못했습니다. ALSA 기본값을 사용합니다.")
    return None

def get_auto_mic_index() -> int | None:
    """
    Find the best PortAudio (sounddevice) microphone (capture) index.
    STT MUST use PortAudio indices, which do not match ALSA card indices.
    """
    try:
        import sounddevice as sd
        devices = sd.query_devices()
    except Exception as e:
        print(f"  [오디오 감지] 마이크(sd) 목록을 가져오지 못했습니다: {e}")
        return None

    # Priority 1: Valid USB Audio Microphone
    for idx, d in enumerate(devices):
        if d['max_input_channels'] > 0 and "usb audio" in d['name'].lower():
            return idx

    # Priority 2: Tegra APE (Built-in mic if exists)
    for idx, d in enumerate(devices):
        if d['max_input_channels'] > 0 and ("tegra" in d['name'].lower() or "ape" in d['name'].lower()):
            return idx

    print("  [오디오 감지] 적합한 마이크를 자동으로 찾지 못했습니다. ALSA 기본값을 사용합니다.")
    return None
