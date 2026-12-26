"""Read-only environment checks; never sends media or system commands."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from utils.subprocess_windows import NO_WINDOW

BASE = Path(__file__).resolve().parent


def report():
    from controllers.emulator import EmulatorController
    emulator = EmulatorController()
    result = {'python': sys.version.split()[0],
              'model': (BASE / 'models/vosk-model-small-cn-0.22/am/final.mdl').is_file(),
              'adb_path': emulator.adb,
              'adb_devices': emulator.devices(),
              'chrome': Path('C:/Program Files/Google/Chrome/Application/chrome.exe').is_file(),
              'edge': Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe').is_file()}
    try:
        import sounddevice as sd
        result['microphones'] = [{'id': i, 'name': d['name']} for i, d in enumerate(sd.query_devices()) if d['max_input_channels'] > 0]
    except Exception as exc:
        result['microphone_error'] = str(exc)
    result['mumu_running'] = bool(subprocess.run(['tasklist', '/fo', 'csv'], capture_output=True, timeout=6,creationflags=NO_WINDOW).stdout.lower().find(b'mumu') >= 0)
    return result


if __name__ == '__main__':
    print(json.dumps(report(), ensure_ascii=False, indent=2))
