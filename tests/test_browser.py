import unittest, urllib.request, json, threading, time
from unittest.mock import patch
from controllers.browser import BrowserController
from core.parser import Command
class BrowserTests(unittest.TestCase):
 def test_extension_python_path_queues_authenticated_control(self):
  b=BrowserController(0)
  try:
   port=b.server.server_address[1]
   url=f'http://127.0.0.1:{port}'
   payload=json.dumps({'action':'pause'}).encode()
   unauthorized=urllib.request.Request(url+'/test-command',data=payload,headers={'Content-Type':'application/json'})
   with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(unauthorized)
   self.assertEqual(error.exception.code,403)
   authorized=urllib.request.Request(url+'/test-command',data=payload,headers={'X-Voice-Token':b.token,'Content-Type':'application/json'})
   with urllib.request.urlopen(authorized) as response:self.assertEqual(response.status,202)
   poll=urllib.request.Request(url+'/poll',headers={'X-Voice-Token':b.token})
   command=json.load(urllib.request.urlopen(poll))[0]
   self.assertEqual(command['action'],'pause')
   result=json.dumps({'id':command['id'],'ok':True,'message':'视频已暂停'}).encode()
   urllib.request.urlopen(urllib.request.Request(url+'/result',data=result,headers={'X-Voice-Token':b.token,'Content-Type':'application/json'}))
   self.assertEqual(b.last_result['message'],'视频已暂停')
   self.assertFalse(b.test_ids)
  finally:b.close()
 def test_diagnose_returns_tab_metadata(self):
  b=BrowserController(0)
  try:
   port=b.server.server_address[1]
   req=urllib.request.Request(f'http://127.0.0.1:{port}/poll',headers={'X-Voice-Token':b.token})
   json.load(urllib.request.urlopen(req))
   output=[];worker=threading.Thread(target=lambda:output.append(b.diagnose()));worker.start();time.sleep(.1)
   command=json.load(urllib.request.urlopen(req))[0]
   self.assertEqual(command['action'],'diagnose')
   details={'url':'http://127.0.0.1/video','title':'test','videoCount':1,'playing':True}
   payload=json.dumps({'id':command['id'],'ok':True,'message':'已检测到网页视频','details':details}).encode()
   urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/result',data=payload,headers={'X-Voice-Token':b.token,'Content-Type':'application/json'}))
   worker.join();self.assertEqual(output[0]['details'],details)
  finally:b.close()
 def test_keyboard_fallback_requires_confirmed_front_video(self):
  b=BrowserController(0)
  try:
   cmd=Command('pause')
   with patch('core.window_manager.target',return_value='browser'),patch('pyautogui.press') as press:
    self.assertIsNone(b._keyboard_fallback(cmd,{'active':True,'videoCount':1}))
    press.assert_not_called()
    self.assertIn('效果待确认',b._keyboard_fallback(cmd,{'active':True,'focused':True,'videoCount':1}))
    press.assert_called_once_with('space')
  finally:b.close()
 def test_close_site_authenticated_response(self):
  b=BrowserController(0)
  try:
   port=b.server.server_address[1]
   bad=urllib.request.Request(f'http://127.0.0.1:{port}/poll')
   with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(bad)
   self.assertIn('认证失败',b.diagnose()['message'])
   req=urllib.request.Request(f'http://127.0.0.1:{port}/poll',headers={'X-Voice-Token':b.token})
   json.load(urllib.request.urlopen(req))
   result=[]
   worker=threading.Thread(target=lambda:result.append(b.close_site('https://example.com/')))
   worker.start();time.sleep(.1)
   command=json.load(urllib.request.urlopen(req))[0]
   self.assertEqual((command['action'],command['url']),('close_site','https://example.com/'))
   payload=json.dumps({'id':command['id'],'ok':True,'message':'closed'}).encode()
   urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/result',data=payload,headers={'X-Voice-Token':b.token,'Content-Type':'application/json'}))
   worker.join();self.assertEqual(result,[True])
  finally:b.close()
 def test_local_bridge(self):
  b=BrowserController(0)
  try:
   port=b.server.server_address[1]
   req=urllib.request.Request(f'http://127.0.0.1:{port}/poll',headers={'X-Voice-Token':b.token})
   self.assertEqual(json.load(urllib.request.urlopen(req)),[])
   result=[]
   worker=threading.Thread(target=lambda:result.append(b.execute(Command('forward',30))))
   worker.start();time.sleep(.1)
   command=json.load(urllib.request.urlopen(req))[0]
   self.assertEqual(command['seconds'],30)
   payload=json.dumps({'id':command['id'],'ok':True,'message':'OK'}).encode()
   urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/result',data=payload,headers={'X-Voice-Token':b.token,'Content-Type':'application/json'}))
   worker.join();self.assertEqual(result,['OK'])
  finally:b.server.shutdown();b.server.server_close()
