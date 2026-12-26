def target():
    import win32gui,win32process,win32api,win32con
    hwnd=win32gui.GetForegroundWindow()
    if not hwnd:return 'unknown'
    _,pid=win32process.GetWindowThreadProcessId(hwnd)
    h=win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION,False,pid)
    try: name=win32process.GetModuleFileNameEx(h,0).lower()
    finally:win32api.CloseHandle(h)
    if any(x in name for x in ('chrome.exe','msedge.exe')):return 'browser'
    if 'mumu' in name or 'nemu' in name:return 'emulator'
    return 'unknown'
