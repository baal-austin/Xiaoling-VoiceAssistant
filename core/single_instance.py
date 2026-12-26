"""Hold a named Windows mutex for the lifetime of the GUI process."""
import ctypes


class SingleInstance:
    def __init__(self, name='Local\\VoiceAssistantLocalSingleton'):
        kernel = ctypes.windll.kernel32
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel.CreateMutexW.restype = ctypes.c_void_p
        self.handle = kernel.CreateMutexW(None, False, name)
        if not self.handle:
            raise OSError('Could not create single-instance mutex')
        self.already_running = kernel.GetLastError() == 183

    def close(self):
        if self.handle:
            ctypes.windll.kernel32.CloseHandle(self.handle)
            self.handle = None


def activate_existing(title='小助手', timeout=5):
    import time
    user32=ctypes.windll.user32
    user32.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p]
    user32.FindWindowW.restype=ctypes.c_void_p
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        hwnd=user32.FindWindowW(None,title)
        if hwnd:
            user32.ShowWindow(hwnd,9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return bool(user32.IsWindowVisible(hwnd))
        time.sleep(.1)
    return False
