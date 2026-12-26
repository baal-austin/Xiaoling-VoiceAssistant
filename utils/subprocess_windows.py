"""Keep console utilities from flashing a window under pythonw.exe."""
import subprocess


NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
