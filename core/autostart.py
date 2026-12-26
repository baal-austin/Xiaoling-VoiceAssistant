"""Current-user Windows startup entry; disabled unless explicitly enabled."""
import sys
from pathlib import Path

KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'VoiceAssistantLocal'


def set_enabled(enabled, project_dir, entry='main.py'):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            root = Path(project_dir)
            command = f'"{root / ".venv" / "pythonw.exe"}" "{root / entry}"'
            if (root/".venv/Scripts/pythonw.exe").exists():command=command.replace(".venv\\pythonw.exe",".venv\\Scripts\\pythonw.exe")
            if getattr(sys,"frozen",False):command=f'"{sys.executable}"'
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command)
        else:
            try:winreg.DeleteValue(key, NAME)
            except FileNotFoundError:pass


def is_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            winreg.QueryValueEx(key, NAME)
            return True
    except FileNotFoundError:return False

