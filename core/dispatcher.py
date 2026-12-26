from core.parser import parse,normalize
import time
import logging
from core.window_manager import target
class Dispatcher:
    def __init__(self,settings,aliases,system,browser,emulator,launchers=None):
        self.settings,self.aliases,self.system,self.browser,self.emulator=settings,aliases,system,browser,emulator
        self.launchers=launchers
        self.awake_until=0; self.last_command=(None,0)
    def dispatch(self,text):
        text=normalize(text,self.settings.get('homophones',{}))
        confirmation=self.system.confirm(text)
        if confirmation:return confirmation
        wake=text.startswith(self.settings['wake_word'])
        mode=self.settings.get('wake_mode','wake')
        allowed=wake or time.monotonic()<self.awake_until or mode=='direct' or (mode=='key' and time.monotonic()<self.awake_until)
        content=text[len(self.settings['wake_word']):] if wake else text
        launch=self.launchers.match(content) if self.launchers else None
        if launch:
            if wake:self.awake_until=time.monotonic()+self.settings.get('wake_seconds',15)
            return self.launchers.launch_async(launch)
        cmd=parse(text,self.aliases,self.settings['wake_word'],require_wake=wake) if allowed else None
        if wake:self.awake_until=time.monotonic()+self.settings.get('wake_seconds',15)
        if cmd and self.last_command[0]==cmd.action and time.monotonic()-self.last_command[1]<self.settings.get('command_debounce_seconds',2.0):return '重复指令已忽略'
        if cmd:self.last_command=(cmd.action,time.monotonic())
        if not cmd:return '未匹配唤醒词或指令'
        if mode=='direct' and not wake and time.monotonic()>=self.awake_until and cmd.action not in ('play','pause','next','previous','forward','backward','fullscreen','exit_fullscreen','mute','volume_up','volume_down'):
            return '直接指令模式禁止系统操作；请说唤醒词'
        logging.info('recognized command action=%s target=%s',cmd.action,self.settings.get('target','auto'))
        if cmd.action in ('lock','shutdown','restart','cancel_shutdown'):return self.system.execute(cmd.action)
        mode=cmd.target or 'auto'
        if mode=='auto':
            selected=self.settings.get('selected_control_target','auto')
            mode=selected if selected in ('browser','emulator') else target()
            heartbeat=getattr(self.browser,'last_heartbeat',0)
            browser_connected=isinstance(heartbeat,(int,float)) and time.monotonic()-heartbeat<5
            if mode=='browser' and not browser_connected:mode='unknown'
            if mode=='unknown':
                mode=self.settings.get('last_target','unknown')
                if mode=='browser' and not browser_connected:mode='unknown'
                if mode=='unknown':
                    try:
                        app=self.emulator.foreground_app()
                        if app and app.get('package')=='com.phoenix.read' and app.get('activity') in ('com.dragon.read.component.shortvideo.impl.ShortSeriesActivity','com.dragon.read.pages.splash.SplashActivity'):
                            mode='emulator'
                    except Exception:logging.exception('Auto target probe failed')
        if mode in ('browser','emulator'):self.settings['last_target']=mode
        if mode=='browser':return self.browser.execute(cmd)
        if mode=='emulator':return self.emulator.execute(cmd)
        if cmd.action in ('volume_up','volume_down','mute'):return self.system.execute(cmd.action)
        return '未识别控制目标，未执行操作'
    def key_wake(self):
        self.awake_until=time.monotonic()+self.settings.get('wake_seconds',15)
    def match_only(self,text):
        text=normalize(text,self.settings.get('homophones',{}))
        wake=text.startswith(self.settings['wake_word'])
        return parse(text,self.aliases,self.settings['wake_word'],require_wake=wake)
