import json, logging, sys, threading, ctypes, secrets
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEFAULTS = {
    "wake_word": "小助手",
    "model_path": "models/vosk-model-small-cn-0.22",
    "adb_path": "adb",
    "adb_serial": "",
    "confirm_timeout": 15,
    "shutdown_delay": 30,
    "target": "auto",
    "autostart": False,
    "wake_mode": "wake",
}


def show_error(message):
    ctypes.windll.user32.MessageBoxW(None, message, "小助手启动失败", 0x10)


def main():
    (BASE / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            RotatingFileHandler(
                BASE / "logs/assistant.log",
                maxBytes=5_000_000,
                backupCount=3,
                encoding="utf-8",
            )
        ],
        level=logging.INFO,
        force=True,
    )

    def exception_hook(kind, value, tb):
        logging.critical("Uncaught exception", exc_info=(kind, value, tb))

    sys.excepthook = exception_hook
    threading.excepthook = lambda args: exception_hook(
        args.exc_type, args.exc_value, args.exc_traceback
    )
    from PySide6.QtWidgets import QApplication
    import win32event, win32gui, win32process, pywintypes
    from controllers.browser import BrowserController
    from controllers.emulator import EmulatorController
    from controllers.system import SystemController
    from core.dispatcher import Dispatcher
    from core.launchers import LauncherService
    from ui_v2.live import LiveWindow as MainWindow
    from core.single_instance import SingleInstance, activate_existing

    event_name = r"Local\XiaolingVoiceAssistantV2Restore"
    instance = SingleInstance()
    if instance.already_running:
        try:
            handle = win32event.OpenEvent(
                win32event.EVENT_MODIFY_STATE, False, event_name
            )
        except pywintypes.error:
            activated = activate_existing("小聆")
        else:
            hwnd = win32gui.FindWindow(None, "小聆")
            if hwnd:
                pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                ctypes.windll.user32.AllowSetForegroundWindow(pid)
            win32event.SetEvent(handle)
            handle.Close()
            activated = True
        logging.info("Second launch: existing window activated=%s", activated)
        instance.close()
        if not activated:
            show_error("助手已在运行，但无法激活窗口。请检查系统托盘或日志。")
        return 0
    restore_event = win32event.CreateEvent(None, False, False, event_name)
    settings = {
        **DEFAULTS,
        **json.loads((BASE / "config/settings.json").read_text(encoding="utf-8")),
    }
    if not settings.get("browser_token"):
        settings["browser_token"] = secrets.token_urlsafe(32)
        config_path = BASE / "config/settings.json"
        saved = json.loads(config_path.read_text(encoding="utf-8"))
        saved["browser_token"] = settings["browser_token"]
        config_path.write_text(
            json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    aliases = json.loads((BASE / "config/commands.json").read_text(encoding="utf-8"))
    settings["model_path"] = str(BASE / settings["model_path"])
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    emulator = EmulatorController(settings["adb_path"], settings["adb_serial"])
    browser = BrowserController(token=settings["browser_token"])
    launchers = LauncherService(
        BASE / "config/launchers.json", emulator, browser, settings
    )
    d = Dispatcher(
        settings,
        aliases,
        SystemController(
            settings["confirm_timeout"],
            settings["shutdown_delay"],
            settings.get("test_mode", False),
        ),
        browser,
        emulator,
        launchers,
    )
    w = MainWindow(settings, d)

    def restore_if_requested():
        if win32event.WaitForSingleObject(restore_event, 0)==win32event.WAIT_OBJECT_0:
            w.restore()

    w.sync_timer.timeout.connect(restore_if_requested)

    def cleanup():
        w.sync_timer.stop()
        restore_event.Close()
        try:
            w.release_resources()
        except Exception:
            logging.exception("UI cleanup failed")
        try:
            browser.close()
        except Exception:
            logging.exception("Browser bridge cleanup failed")
        instance.close()

    app.aboutToQuit.connect(cleanup)
    w.show()
    w.raise_()
    w.activateWindow()
    logging.info("GUI shown hwnd=%s visible=%s", int(w.winId()), w.isVisible())
    from PySide6.QtCore import QObject, Signal, Slot

    class Discovery(QObject):
        found = Signal(str, str)

        @Slot(str, str)
        def save(self, adb, serial):
            if settings.get("adb_path") != adb or settings.get("adb_serial") != serial:
                settings.update(adb_path=adb, adb_serial=serial)
                w.backend.save_settings()

    discovery = Discovery(app)
    discovery.found.connect(discovery.save)

    def discover_adb():
        try:
            serial = emulator.connect()
            if serial:
                discovery.found.emit(emulator.adb, serial)
        except Exception:
            logging.exception("ADB discovery failed")

    threading.Thread(target=discover_adb, daemon=True).start()
    return app.exec()


if __name__ == "__main__":
    try:
        code = main()
    except Exception as exc:
        (BASE / "logs").mkdir(exist_ok=True)
        logging.basicConfig(
            format="%(asctime)s %(levelname)s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            handlers=[
                RotatingFileHandler(
                    BASE / "logs/assistant.log",
                    maxBytes=5_000_000,
                    backupCount=3,
                    encoding="utf-8",
                )
            ],
            level=logging.INFO,
            force=True,
        )
        logging.exception("Fatal startup error")
        show_error(f"启动失败：{exc}\n详情见 logs\\assistant.log")
        sys.exit(1)
    else:
        sys.exit(code)
