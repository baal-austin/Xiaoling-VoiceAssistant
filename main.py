import json,logging,sys,threading,ctypes,secrets
from logging.handlers import RotatingFileHandler
from pathlib import Path
BASE=Path(__file__).resolve().parent
DEFAULTS={'wake_word':'小助手','model_path':'models/vosk-model-small-cn-0.22','adb_path':'adb','adb_serial':'',
          'confirm_timeout':15,'shutdown_delay':30,'target':'auto','autostart':False,'wake_mode':'wake'}

def show_error(message):
    ctypes.windll.user32.MessageBoxW(None,message,'小助手启动失败',0x10)

def main():
    (BASE/'logs').mkdir(exist_ok=True)
    logging.basicConfig(handlers=[RotatingFileHandler(BASE/'logs/assistant.log',maxBytes=5_000_000,backupCount=3,encoding='utf-8')],level=logging.INFO,force=True)
    def exception_hook(kind,value,tb):logging.critical('Uncaught exception',exc_info=(kind,value,tb))
    sys.excepthook=exception_hook
    threading.excepthook=lambda args:exception_hook(args.exc_type,args.exc_value,args.exc_traceback)
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from controllers.browser import BrowserController
    from controllers.emulator import EmulatorController
    from controllers.system import SystemController
    from core.dispatcher import Dispatcher
    from core.launchers import LauncherService
    from ui.main_window import MainWindow
    from core.single_instance import SingleInstance,activate_existing
    instance=SingleInstance()
    if instance.already_running:
        activated=activate_existing()
        logging.info('Second launch: existing window activated=%s',activated)
        instance.close()
        if not activated:show_error('助手已在运行，但无法激活窗口。请检查系统托盘或日志。')
        return 0
    settings={**DEFAULTS,**json.loads((BASE/'config/settings.json').read_text(encoding='utf-8'))}
    if not settings.get('browser_token'):
        settings['browser_token']=secrets.token_urlsafe(32)
        config_path=BASE/'config/settings.json'
        saved=json.loads(config_path.read_text(encoding='utf-8'))
        saved['browser_token']=settings['browser_token']
        config_path.write_text(json.dumps(saved,ensure_ascii=False,indent=2),encoding='utf-8')
    aliases=json.loads((BASE/'config/commands.json').read_text(encoding='utf-8'))
    settings['model_path']=str(BASE/settings['model_path'])
    app=QApplication(sys.argv); app.setQuitOnLastWindowClosed(False)
    emulator=EmulatorController(settings['adb_path'],settings['adb_serial'])
    browser=BrowserController(token=settings['browser_token'])
    launchers=LauncherService(BASE/'config/launchers.json',emulator,browser,settings)
    d=Dispatcher(settings,aliases,SystemController(settings['confirm_timeout'],settings['shutdown_delay'],settings.get('test_mode',False)),browser,emulator,launchers)
    w=MainWindow(settings,d)
    def cleanup():
        try:w.release_resources()
        except Exception:logging.exception('UI cleanup failed')
        try:browser.close()
        except Exception:logging.exception('Browser bridge cleanup failed')
        instance.close()
    app.aboutToQuit.connect(cleanup)
    w.show()
    w.raise_();w.activateWindow()
    logging.info('GUI shown hwnd=%s visible=%s',int(w.winId()),w.isVisible())
    def discover_adb():
        try:
            serial=emulator.connect()
            if serial:
                settings['adb_path']=emulator.adb;settings['adb_serial']=serial
                path=BASE/'config/settings.json'
                existing=json.loads(path.read_text(encoding='utf-8'))
                existing.update({'adb_path':emulator.adb,'adb_serial':serial})
                path.write_text(json.dumps(existing,ensure_ascii=False,indent=2),encoding='utf-8')
        except Exception:logging.exception('ADB discovery failed')
    threading.Thread(target=discover_adb,daemon=True).start()
    return app.exec()
if __name__=='__main__':
    try:code=main()
    except Exception as exc:
        (BASE/'logs').mkdir(exist_ok=True)
        logging.basicConfig(handlers=[RotatingFileHandler(BASE/'logs/assistant.log',maxBytes=5_000_000,backupCount=3,encoding='utf-8')],level=logging.INFO,force=True)
        logging.exception('Fatal startup error')
        show_error(f'启动失败：{exc}\n详情见 logs\\assistant.log')
        sys.exit(1)
    else:sys.exit(code)
