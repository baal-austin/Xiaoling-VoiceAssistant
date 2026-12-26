import ctypes, subprocess, threading, time
from utils.subprocess_windows import NO_WINDOW
class SystemController:
    def __init__(self, timeout=15, delay=30, dry_run=False): self.timeout,self.delay,self.pending,self.dry_run=timeout,delay,None,dry_run
    def execute(self, action):
        if action in ('shutdown','restart'):
            self.pending=(action,time.monotonic()+self.timeout)
            return f'请在{self.timeout}秒内说确认{ "关机" if action=="shutdown" else "重启" }'
        if action=='cancel_shutdown':
            self.pending=None; subprocess.run(['shutdown','/a'],capture_output=True,creationflags=NO_WINDOW); return '已取消关机任务'
        if action=='lock':
            if not self.dry_run: ctypes.windll.user32.LockWorkStation()
            return '测试模式：锁屏' if self.dry_run else '已锁屏'
        if action in ('volume_up','volume_down','mute'):
            import ctypes
            key={'volume_up':0xAF,'volume_down':0xAE,'mute':0xAD}[action]
            ctypes.windll.user32.keybd_event(key,0,0,0); ctypes.windll.user32.keybd_event(key,0,2,0)
            return '已调整系统音量'
        return '不支持的系统指令'
    def confirm(self,text):
        if not self.pending:return None
        action,expires=self.pending
        if time.monotonic()>expires:self.pending=None; return '确认超时'
        if text!=('确认关机' if action=='shutdown' else '确认重启'):return None
        self.pending=None
        if self.dry_run:return '测试模式：已确认'+action
        subprocess.Popen(['shutdown','/s' if action=='shutdown' else '/r','/t',str(self.delay)],creationflags=NO_WINDOW)
        return f'{self.delay}秒后执行，可说取消关机'
