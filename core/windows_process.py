"""Find and close only processes whose executable path matches a configured EXE."""
from pathlib import Path
import time
import threading


def wake_weixin_tray(timeout=6):
    """Find the real Windows 11 tray icon by UIA name, without screen coordinates."""
    result={'message':'微信托盘操作超时'}
    def work():
        import pythoncom
        pythoncom.CoInitialize()
        try:
            from pywinauto import Desktop
            import win32gui
            tray=win32gui.FindWindow('Shell_TrayWnd',None)
            if not tray:raise RuntimeError('未找到 Windows 任务栏')
            desktop=Desktop(backend='uia')
            taskbar=desktop.window(handle=tray)
            button=next((n for n in taskbar.descendants() if n.element_info.control_type=='Button' and n.element_info.name=='显示隐藏的图标'),None)
            if not button:raise RuntimeError('未找到隐藏图标按钮')
            button.invoke()
            overflow=next((w for w in desktop.windows() if '系统托盘溢出窗口' in w.window_text()),None)
            if not overflow:raise RuntimeError('未找到隐藏图标面板')
            icon=next((n for n in overflow.descendants() if n.element_info.control_type=='Button' and n.element_info.name.strip().casefold() in ('微信','wechat','weixin')),None)
            if not icon:raise RuntimeError('未找到微信托盘图标')
            icon.click_input(double=True)
            result['message']='已双击微信托盘图标'
        except Exception as exc:result['message']=f'微信托盘恢复失败：{exc}'
        finally:pythoncom.CoUninitialize()
    worker=threading.Thread(target=work,daemon=True);worker.start();worker.join(timeout)
    return result['message']


def matching_pids(path):
    import win32api,win32con,win32process
    wanted=str(Path(path).resolve()).casefold()
    found=[]
    for pid in win32process.EnumProcesses():
        try:
            handle=win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION|win32con.PROCESS_VM_READ,False,pid)
            try:actual=win32process.GetModuleFileNameEx(handle,0)
            finally:win32api.CloseHandle(handle)
            if str(Path(actual).resolve()).casefold()==wanted:found.append(pid)
        except Exception:continue
    return found


def close_windows(path):
    import win32con,win32gui,win32process
    pids=set(matching_pids(path))
    if not pids:return '软件未运行'
    windows=[]
    def collect(hwnd,_):
        if win32process.GetWindowThreadProcessId(hwnd)[1] in pids and win32gui.IsWindowVisible(hwnd):windows.append(hwnd)
    win32gui.EnumWindows(collect,None)
    if not windows:return '已找到进程，但没有可关闭窗口'
    for hwnd in windows:win32gui.PostMessage(hwnd,win32con.WM_CLOSE,0,0)
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        if not matching_pids(path):return '软件已关闭'
        time.sleep(.1)
    return '已发送关闭请求；软件可能正在等待保存或确认'


def show_window(path=None, emulator=False, maximize=False, wake_hotkey=None):
    """Bring a known program window forward; maximize is not app-specific F11 mode."""
    import win32con, win32gui, win32process
    if not emulator and not Path(path or '').is_file():return '软件 EXE 路径无效'
    # Weixin owns several private Qt windows. Forcing their show/maximize state
    # can leave its renderer blank even while Windows reports it responsive.
    weixin=not emulator and Path(path).name.casefold()=='weixin.exe'
    pids=set(matching_pids(path)) if not emulator else set()
    matches=[]
    def collect(hwnd,_):
        if win32gui.GetWindow(hwnd,win32con.GW_OWNER):return
        pid=win32process.GetWindowThreadProcessId(hwnd)[1]
        if emulator:
            try:
                import win32api
                handle=win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION|win32con.PROCESS_VM_READ,False,pid)
                try:name=Path(win32process.GetModuleFileNameEx(handle,0)).name.casefold()
                finally:win32api.CloseHandle(handle)
            except Exception:return
            if name != 'mumunxdevice.exe':return
        elif pid not in pids:return
        title=win32gui.GetWindowText(hwnd).strip()
        if not title:return
        if weixin and title!='微信':return
        if emulator and title != 'MuMu安卓设备':return
        identity=(title+' '+win32gui.GetClassName(hwnd)).casefold()
        if any(word in identity for word in ('trayicon','messagewindow','thumbnail','helper','ime ui')):return
        style=win32gui.GetWindowLong(hwnd,win32con.GWL_STYLE)
        if style & win32con.WS_OVERLAPPEDWINDOW:
            left,top,right,bottom=win32gui.GetWindowRect(hwnd)
            area=max(0,right-left)*max(0,bottom-top)
            # Apps such as Weixin keep a small visible placeholder while the
            # real chat window is hidden. Prefer the substantial main window.
            if area>=10000 or win32gui.IsIconic(hwnd):matches.append((area,win32gui.IsWindowVisible(hwnd),hwnd))
    win32gui.EnumWindows(collect,None)
    if not matches:return '未找到可显示的程序窗口'
    hwnd=sorted(matches,reverse=True)[0][2]
    iconic=win32gui.IsIconic(hwnd)
    if weixin and not iconic and not win32gui.IsWindowVisible(hwnd):
        if wake_hotkey:
            keys=[key.strip().lower().replace('control','ctrl') for key in wake_hotkey.split('+')]
            if not 2<=len(keys)<=4 or any(not key for key in keys):return '微信唤醒快捷键格式无效，应为 Ctrl+Alt+字母'
            import pyautogui
            pyautogui.hotkey(*keys);time.sleep(.5)
        if not win32gui.IsWindowVisible(hwnd):
            tray_result=wake_weixin_tray()
            time.sleep(.5)
            if not win32gui.IsWindowVisible(hwnd):return tray_result+'；聊天主窗口仍未显示'
    try:
        import ctypes
        if not weixin and not win32gui.IsWindowVisible(hwnd):
            ctypes.windll.user32.ShowWindowAsync(hwnd,win32con.SW_SHOW)
        if weixin and win32gui.IsIconic(hwnd):ctypes.windll.user32.ShowWindowAsync(hwnd,win32con.SW_RESTORE)
        elif weixin and maximize:win32gui.PostMessage(hwnd,win32con.WM_SYSCOMMAND,win32con.SC_MAXIMIZE,0)
        elif not weixin:ctypes.windll.user32.ShowWindowAsync(hwnd,win32con.SW_MAXIMIZE if maximize else win32con.SW_RESTORE)
        try:win32gui.SetForegroundWindow(hwnd)
        except Exception:pass
    except Exception as exc:return f'显示窗口失败：{exc}'
    time.sleep(.15)
    if win32gui.IsIconic(hwnd):return '窗口恢复失败：仍处于最小化状态'
    if maximize and win32gui.GetWindowPlacement(hwnd)[1]!=win32con.SW_SHOWMAXIMIZED:return '窗口最大化未生效；目标程序可能不支持'
    if win32gui.GetForegroundWindow()!=hwnd:
        return '已请求显示窗口，但 Windows 未允许切换前台；请点击任务栏中的程序图标'
    return '窗口已最大化并置于前台（程序标题栏可能仍可见）' if maximize else '窗口已置于前台'
