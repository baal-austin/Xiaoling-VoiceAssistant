"""Configured, exact-match launch commands. Slow launches run off the GUI thread."""
import json
import logging
from pathlib import Path
import subprocess
import threading
import time
import webbrowser
from core.parser import normalize
from utils.subprocess_windows import NO_WINDOW


class LauncherService:
    def __init__(self, path, emulator, browser, settings, notify=None):
        self.path=Path(path);self.emulator=emulator;self.browser=browser;self.settings=settings;self.notify=notify or (lambda message:None)
        self.busy=set();self.lock=threading.Lock()

    def items(self):return json.loads(self.path.read_text(encoding='utf-8'))['items']
    def save(self,items):
        valid={'website','browser','android','emulator','windows'}
        for item in items:
            if item.get('type') not in valid or not item.get('name') or not item.get('phrases'):
                raise ValueError('启动项缺少类型、名称或语音指令')
            if item['type']=='website' and not item.get('url','').startswith(('https://','http://')):
                raise ValueError('网站必须使用 http(s) 地址')
        self.path.write_text(json.dumps({'items':items},ensure_ascii=False,indent=2),encoding='utf-8')

    def match(self,text):
        for item in self.items():
            if normalize(text) in (normalize(phrase) for phrase in item['phrases']):return item
            if normalize(text) in (normalize(phrase) for phrase in item.get('show_phrases',[])):
                return {**item,'action':'show'}
            if normalize(text) in (normalize(phrase) for phrase in item.get('maximize_phrases',[])):
                return {**item,'action':'maximize'}
            if normalize(text) in (normalize(phrase) for phrase in item.get('close_phrases',[])):
                return {**item,'action':'stop' if item['type']=='emulator' else 'close'}
        return None

    def launch_async(self,item):
        key=(item['type'],item['name'],item.get('action',''))
        with self.lock:
            if key in self.busy:return '任务正在进行'
            self.busy.add(key)
        def work():
            try:result=self.launch(item)
            except Exception as exc:
                logging.exception('Launch failed: %s',item.get('name'))
                result=f"执行失败：{exc}"
            finally:
                with self.lock:self.busy.discard(key)
            logging.info('launcher name=%s result=%s',item.get('name'),result)
            self.notify(result)
        threading.Thread(target=work,daemon=True).start()
        return f"正在处理：{item['name']}"

    def launch(self,item):
        kind=item['type']
        if kind=='browser':
            if self.browser.close_current_site():return '已关闭当前网站标签页'
            if time.monotonic()-self.browser.last_heartbeat<5:
                return '关闭失败：当前活动标签不是网站'
            from core.window_manager import target
            if target()!='browser':return '关闭失败：浏览器扩展未连接，且浏览器不是前台窗口'
            import pyautogui
            pyautogui.hotkey('ctrl','w')
            return '已向前台浏览器发送关闭标签快捷键；效果待确认'
        if kind=='website':
            url=item['url']
            if item.get('action')=='close':
                return '已关闭对应网站标签页' if self.browser.close_site(url) else '关闭失败：浏览器扩展未连接或没有对应标签页'
            if self.browser.activate_or_open(url):return '已切换或打开浏览器标签页'
            if not webbrowser.open(url):return '启动失败：默认浏览器未接受网址'
            return '已交给默认浏览器打开'
        if kind=='windows':
            path=Path(item.get('path',''))
            if not path.is_file():return '启动失败：软件路径无效'
            from core.windows_process import matching_pids,close_windows,show_window
            if item.get('action')=='close':return close_windows(path)
            if item.get('action') in ('show','maximize'):
                if item['action']=='maximize' and item.get('disable_maximize',False) and path.name.casefold()!='weixin.exe':return '此软件已配置为不支持强制最大化'
                return show_window(path=path,maximize=item['action']=='maximize',wake_hotkey=item.get('wake_hotkey'))
            if matching_pids(path):return show_window(path=path,wake_hotkey=item.get('wake_hotkey'))
            subprocess.Popen([str(path)],creationflags=NO_WINDOW)
            return '已启动 Windows 软件'
        if kind=='emulator':
            if item.get('action') in ('show','maximize'):
                from core.windows_process import show_window
                return show_window(emulator=True,maximize=item['action']=='maximize')
            if not self.emulator.cli:return '启动失败：找不到 MuMu CLI'
            info=self.emulator.instance_info()
            def instances():
                raw=subprocess.run([self.emulator.cli,'info','-v','all'],capture_output=True,timeout=8,check=True,creationflags=NO_WINDOW).stdout
                return json.loads(raw.decode('utf-8'))
            if info:index=str(info['index'])
            else:
                all_instances=instances()
                if len(all_instances)!=1:return '请先在 MuMu 管理器中选定单个实例'
                index=next(iter(all_instances))
            action=item.get('action','start')
            if action=='stop':
                if not instances()[index].get('is_process_started'):return 'MuMu 未运行'
                command='shutdown'
            else:
                if info and info.get('is_android_started'):
                    self.settings['last_target']='emulator';return 'MuMu 已运行'
                command='launch'
            subprocess.run([self.emulator.cli,'control','-v',index,command],capture_output=True,timeout=20,check=True,creationflags=NO_WINDOW)
            if action=='stop':
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if not instances()[index].get('is_process_started'):
                        self.settings['last_target']='unknown'
                        return 'MuMu 已关闭'
                    time.sleep(1)
                return '已请求关闭 MuMu，关闭状态待确认'
            deadline=time.monotonic()+120
            last_launch=time.monotonic()
            while time.monotonic()<deadline:
                if self.emulator.connect():
                    self.settings['last_target']='emulator';return 'MuMu 已启动且 ADB 已连接'
                if time.monotonic()-last_launch>12 and not instances()[index].get('is_process_started'):
                    subprocess.run([self.emulator.cli,'control','-v',index,'launch'],capture_output=True,timeout=20,check=True,creationflags=NO_WINDOW)
                    last_launch=time.monotonic()
                time.sleep(2)
            return 'MuMu 启动超时，ADB 未连接'
        if kind=='android':
            package=item.get('package','')
            if not package:return '尚未绑定 APP 包名；请在快捷启动管理中选择'
            if item.get('action')=='close':
                if not self.emulator.connect():return 'ADB 未连接'
                self.emulator.run('shell','am','force-stop',package)
                return f'已关闭 {item["name"]}'
            if not self.emulator.connect():
                result=self.launch({'type':'emulator','name':'MuMu','action':'start'})
                if not self.emulator.connect():return result
            if not self.emulator.run('shell','pm','path',package).strip():return 'APP 未安装'
            resolved=self.emulator.run('shell','cmd','package','resolve-activity','--brief','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER',package)
            entry=next((line.strip() for line in reversed(resolved.splitlines()) if line.strip().startswith(package+'/')),None)
            if not entry:return '未找到 APP 启动 Activity'
            self.emulator.run('shell','am','start','-n',entry)
            self.settings['last_target']='emulator'
            return f'已启动 {item["name"]}：{entry}'
        return '未知启动类型'

    def installed_packages(self):
        if not self.emulator.connect():return []
        packages=[line.removeprefix('package:').strip() for line in self.emulator.run('shell','pm','list','packages','-3').splitlines() if line.startswith('package:')]
        launchable=[]
        for package in packages:
            resolved=self.emulator.run('shell','cmd','package','resolve-activity','--brief','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER',package)
            if any(line.strip().startswith(package+'/') for line in resolved.splitlines()):launchable.append(package)
        return launchable
