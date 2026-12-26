import subprocess, shutil, re, json
from pathlib import Path
import xml.etree.ElementTree as ET
from utils.subprocess_windows import NO_WINDOW
class EmulatorController:
    KEYS={'play':'126','pause':'127','next':'87','previous':'88','volume_up':'24','volume_down':'25','mute':'164'}
    def __init__(self,adb='adb',serial=''):
        base=Path(__file__).resolve().parents[1]
        bundled=base/'tools'/'platform-tools'/'adb.exe'
        roots=(Path('D:/Program Files/Netease/MuMu'),Path('C:/Program Files/Netease/MuMu'),Path('C:/Program Files (x86)/Netease/MuMu'))
        preferred=[root/part for root in roots for part in ('nx_main/adb.exe','nx_device/15.0/shell/adb.exe')]
        self.adb=str(Path(adb)) if adb!='adb' and Path(adb).is_file() else next((str(p) for p in preferred if p.is_file()),shutil.which('adb') or str(bundled))
        self.cli=next((str(root/'nx_main'/'mumu-cli.exe') for root in roots if (root/'nx_main'/'mumu-cli.exe').is_file()),None)
        self.serial=serial
        self.rules_path=Path(__file__).resolve().parents[1]/'config'/'android_apps.json'
        self._phoenix=None
    def run(self,*args):
        cmd=[self.adb]+(['-s',self.serial] if self.serial else [])+list(args)
        return subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=8,check=True,creationflags=NO_WINDOW).stdout
    def devices(self):
        try:output=subprocess.run([self.adb,'devices'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=8,check=True,creationflags=NO_WINDOW).stdout
        except (OSError,subprocess.SubprocessError):return []
        return [row.split()[0] for row in output.splitlines()[1:] if len(row.split())>1 and row.split()[1]=='device']
    def connect(self):
        instance=self.instance_info()
        if instance:
            candidate=f"{instance['adb_host_ip']}:{instance['adb_port']}"
            if not self.serial:self.serial=candidate
        found=self.devices()
        if self.serial in found:return self.serial
        if self.serial and ':' in self.serial:
            try:subprocess.run([self.adb,'connect',self.serial],capture_output=True,timeout=8,creationflags=NO_WINDOW)
            except (OSError,subprocess.SubprocessError):pass
            if self.serial in self.devices():return self.serial
        if not found:
            for port in (16384,7555,5555):
                try:subprocess.run([self.adb,'connect',f'127.0.0.1:{port}'],capture_output=True,timeout=3,creationflags=NO_WINDOW)
                except (OSError,subprocess.SubprocessError):continue
            found=self.devices()
        if len(found)==1:self.serial=found[0];return self.serial
        return None
    def instance_info(self):
        if not self.cli:return None
        try:
            output=subprocess.run([self.cli,'info','-v','all'],capture_output=True,timeout=8,check=True,creationflags=NO_WINDOW).stdout
            instances=json.loads(output.decode('utf-8'))
            active=[x for x in instances.values() if x.get('is_android_started') and x.get('adb_host_ip') and x.get('adb_port')]
            return active[0] if len(active)==1 else None
        except (OSError,ValueError,TypeError,UnicodeError,subprocess.SubprocessError):return None
    def android_version(self):
        return self.run('shell','getprop','ro.build.version.release').strip() if self.connect() else None
    def media_state(self):
        if not self.serial:return None
        try:
            output=self.run('shell','dumpsys','media_session')
            match=re.search(r'PlaybackState \{state=(\d+), position=(\d+)',output)
            return {'state':int(match.group(1)),'position':int(match.group(2))} if match else None
        except (OSError,subprocess.SubprocessError):return None
    def foreground_app(self):
        if not self.connect():return None
        output=self.run('shell','dumpsys','activity','activities')
        match=re.search(r'(?:mResumedActivity|topResumedActivity)\s*=?.*?\b([\w.]+)/([\w.$]+)',output)
        return {'package':match.group(1),'activity':match.group(2)} if match else None
    def calibrate(self,package,action,x,y):
        size=re.search(r'(\d+)x(\d+)',self.run('shell','wm','size'))
        if not size:raise RuntimeError('Cannot read screen size')
        w,h=map(int,size.groups())
        if not(0<=x<=w and 0<=y<=h):raise ValueError('Outside screen')
        data=json.loads(self.rules_path.read_text(encoding='utf-8')) if self.rules_path.exists() else {}
        data.setdefault(package,{})[action]={'x':x/w,'y':y/h}
        self.rules_path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    def screenshot(self):
        if not self.connect():raise RuntimeError('ADB device unavailable')
        return subprocess.run([self.adb,'-s',self.serial,'exec-out','screencap','-p'],capture_output=True,timeout=8,check=True,creationflags=NO_WINDOW).stdout
    def display_size(self):
        # Screenshot dimensions reflect display rotation; wm size may be portrait.
        from struct import unpack
        image=self.screenshot()
        if not image.startswith(b'\x89PNG\r\n\x1a\n'):raise RuntimeError('Invalid screenshot')
        return unpack('>II',image[16:24])
    def _ui_tap(self,action):
        labels={'next':('下一集','下一','next'),'previous':('上一集','上一','previous'),'forward':('快进','forward'),'backward':('快退','rewind')}
        self.run('shell','uiautomator','dump','/sdcard/voice_assistant.xml')
        root=ET.fromstring(self.run('shell','cat','/sdcard/voice_assistant.xml'))
        for node in root.iter('node'):
            name=' '.join(node.attrib.get(k,'') for k in ('text','content-desc','resource-id')).lower()
            if any(label.lower() in name for label in labels.get(action,())):
                box=re.search(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',node.attrib.get('bounds',''))
                if box:
                    x1,y1,x2,y2=map(int,box.groups());self.run('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2));return True
        return False
    def _rule_tap(self,package,action):
        if not self.rules_path.exists():return False
        rule=json.loads(self.rules_path.read_text(encoding='utf-8')).get(package,{}).get(action)
        if not rule:return False
        size=re.search(r'(\d+)x(\d+)',self.run('shell','wm','size'))
        if not size:return False
        w,h=map(int,size.groups());self.run('shell','input','tap',str(round(rule['x']*w)),str(round(rule['y']*h)));return True
    def execute(self,cmd):
        if not self.connect():return 'ADB 未连接或存在多个设备'
        app=self.foreground_app();package=app['package'] if app else ''
        if package=='com.phoenix.read':
            from adapters.phoenix_read import PhoenixReadAdapter
            if self._phoenix is None:
                settings_path=Path(__file__).resolve().parents[1]/'config'/'phoenix_read.json'
                settings=json.loads(settings_path.read_text(encoding='utf-8')) if settings_path.exists() else {}
                self._phoenix=PhoenixReadAdapter(self,settings)
            return self._phoenix.execute(cmd)
        before=self.media_state()
        if cmd.action in self.KEYS:
            self.run('shell','input','keyevent',self.KEYS[cmd.action])
            after=self.media_state()
            if before and after and before['state']!=after['state'] and cmd.action in ('play','pause'):
                return 'MediaSession 播放状态已变化'
            return '指令已发送，效果待确认'
        if cmd.action in ('next','previous','forward','backward'):
            if self._ui_tap(cmd.action) or self._rule_tap(package,cmd.action):return '指令已发送，效果待确认'
            return '未定位播放器控件'
        if cmd.action in ('forward','backward','fullscreen','exit_fullscreen'):
            return '此操作需要配置当前 APP 的触屏规则'
        return '模拟器不支持此指令'
