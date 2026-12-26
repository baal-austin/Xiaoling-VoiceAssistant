import json, threading, time, secrets, logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class BrowserController:
    def __init__(self, port=8765, token=None):
        self.port=port; self.token=token or secrets.token_urlsafe(32); self.pending=[]; self.results={}; self.test_ids=set(); self.lock=threading.Lock(); self.last_heartbeat=0
        self.last_command=None;self.last_result=None;self.last_auth_failure=0
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path!='/poll' or self.headers.get('X-Voice-Token')!=owner.token:
                    owner.last_auth_failure=time.time();logging.warning('Browser bridge rejected GET %s',self.path)
                    self.send_error(403);return
                with owner.lock: commands=owner.pending[:];owner.pending.clear();owner.last_heartbeat=time.monotonic()
                if commands:logging.info('Browser bridge delivered %s',[(c['id'],c['action']) for c in commands])
                body=json.dumps(commands).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            def do_POST(self):
                if self.path not in ('/result','/test-command') or self.headers.get('X-Voice-Token')!=owner.token:
                    owner.last_auth_failure=time.time();logging.warning('Browser bridge rejected POST %s',self.path)
                    self.send_error(403);return
                try:
                    data=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length','0')),4096)))
                    if self.path=='/test-command':
                        if data.get('action') not in ('play','pause'):raise ValueError('Unsupported test action')
                        command={'id':secrets.token_hex(8),'action':data['action'],'seconds':5}
                        with owner.lock:owner.pending.append(command);owner.test_ids.add(command['id']);owner.last_command=command
                        logging.info('Browser extension test queued id=%s action=%s',command['id'],command['action'])
                        body=json.dumps({'id':command['id']}).encode()
                        self.send_response(202);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
                    else:
                        with owner.lock:
                            if data['id'] in owner.test_ids:owner.test_ids.remove(data['id'])
                            else:owner.results[data['id']]=data
                        owner.last_result=data
                        logging.info('Browser bridge result id=%s ok=%s message=%s details=%s',data['id'],data.get('ok'),data.get('message'),data.get('details'))
                        self.send_response(204);self.end_headers()
                except (ValueError,KeyError):self.send_error(400)
            def log_message(self,*args):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def close(self):
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
    def _request(self,action,timeout=3,**params):
        if time.monotonic()-self.last_heartbeat>5:
            reason='浏览器扩展认证失败，请核对令牌' if time.time()-self.last_auth_failure<60 else '浏览器扩展未连接'
            return {'ok':False,'message':reason}
        request_id=secrets.token_hex(8)
        command={'id':request_id,'action':action,**params}
        with self.lock:self.pending.append(command);self.last_command=command
        logging.info('Browser bridge queued id=%s action=%s',request_id,action)
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            with self.lock:result=self.results.pop(request_id,None)
            if result:return result
            time.sleep(.05)
        with self.lock:self.pending=[c for c in self.pending if c['id']!=request_id]
        logging.warning('Browser bridge timeout id=%s action=%s',request_id,action)
        return {'ok':False,'message':'浏览器扩展响应超时'}
    def execute(self,cmd):
        result=self._request(cmd.action,timeout=10,seconds=cmd.seconds)
        if not result.get('ok'):
            fallback=self._keyboard_fallback(cmd,result.get('details') or {})
            if fallback:return fallback
        return result.get('message','浏览器执行成功' if result.get('ok') else '浏览器未定位控件')
    def _keyboard_fallback(self,cmd,details):
        if not(details.get('active') and details.get('focused') and details.get('videoCount',0)>0):return None
        if cmd.action not in ('play','pause','forward','backward'):return None
        if cmd.action in ('forward','backward') and cmd.seconds!=5:return None
        from core.window_manager import target
        if target()!='browser':return None
        import pyautogui
        key={'play':'space','pause':'space','forward':'right','backward':'left'}[cmd.action]
        pyautogui.press(key)
        logging.info('Browser keyboard fallback key=%s url=%s',key,details.get('url'))
        return '已向前台视频发送快捷键；效果待确认（空格仅切换播放状态）'
    def diagnose(self):
        result=self._request('diagnose',timeout=10)
        return result
    def activate_or_open(self,url):
        return bool(self._request('open_site',url=url).get('ok'))
    def close_site(self,url):
        return bool(self._request('close_site',url=url).get('ok'))
    def close_current_site(self):
        return bool(self._request('close_current_site').get('ok'))
