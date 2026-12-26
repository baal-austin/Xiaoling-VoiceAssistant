import json
from pathlib import Path
import tempfile
import unittest
import threading
from unittest.mock import Mock,patch
from core.launchers import LauncherService
from core.parser import parse
from core.grammar import grammar_json
from core.dispatcher import Dispatcher


class LauncherTests(unittest.TestCase):
    def test_target_prefix_and_seconds(self):
        aliases={'pause':['暂停'],'forward':['快进']}
        self.assertEqual(parse('小助手木木暂停',aliases).target,'emulator')
        command=parse('小助手网页快进三十秒',aliases)
        self.assertEqual((command.target,command.seconds),('browser',30))

    def test_config_match_and_grammar(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json'
            path.write_text(json.dumps({'items':[{'name':'测试站','type':'website','url':'https://example.com/','phrases':['打开测试站']}]},ensure_ascii=False),encoding='utf-8')
            service=LauncherService(path,Mock(),Mock(),{})
            self.assertEqual(service.match('打开 测试站')['name'],'测试站')
            grammar=json.loads(grammar_json({},'小助手',service.items()))
            self.assertIn('小 助 手 打 开 测 试 站',grammar)

    def test_close_phrases_and_emulator_action(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path=Path(directory.name)/"launchers.json"
        data=json.loads((Path(__file__).resolve().parents[1]/"defaults/launchers.json").read_text(encoding="utf8"))
        data["items"].append(dict(type="website",name="测试剧集",phrases=["打开哔哩哔哩凡人修仙传"],url="https://www.bilibili.com/bangumi/play/ep3854828?test=1"))
        path.write_text(json.dumps(data),encoding="utf8")
        service=LauncherService(path,Mock(),Mock(),{})
        self.assertEqual(service.match('关闭木木')['action'],'stop')
        self.assertEqual(service.match('关闭模拟器')['action'],'stop')
        self.assertEqual(service.match('关闭腾讯视频')['action'],'close')
        self.assertEqual(service.match('关闭网站')['action'],'close_current')
        self.assertEqual(service.match('打开哔哩哔哩凡人修仙传')['url'].split('?')[0],
                         'https://www.bilibili.com/bangumi/play/ep3854828')
        grammar=json.loads(grammar_json({},'小助手',service.items()))
        self.assertIn('关 闭 木 木',grammar)
        self.assertIn('关 闭 腾 讯 视 频',grammar)
        self.assertIn('小 助 手 打 开 哔 哩 哔 哩 凡 人 修 仙 传',grammar)

    def test_close_site_uses_browser_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            browser=Mock();browser.close_site.return_value=True
            service=LauncherService(path,Mock(),browser,{})
            with patch('core.launchers.webbrowser.open') as open_browser:
                result=service.launch({'name':'测试站','type':'website','url':'https://example.com/','action':'close'})
            self.assertIn('已关闭',result)
            browser.close_site.assert_called_once_with('https://example.com/')
            open_browser.assert_not_called()

    def test_close_current_site_fallback_only_in_browser(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            browser=Mock();browser.close_current_site.return_value=False;browser.last_heartbeat=0
            service=LauncherService(path,Mock(),browser,{})
            item={'name':'当前网站','type':'browser','action':'close_current'}
            with patch('core.window_manager.target',return_value='unknown'),patch('pyautogui.hotkey') as hotkey:
                self.assertIn('关闭失败',service.launch(item))
                hotkey.assert_not_called()
            with patch('core.window_manager.target',return_value='browser'),patch('pyautogui.hotkey') as hotkey:
                self.assertIn('效果待确认',service.launch(item))
                hotkey.assert_called_once_with('ctrl','w')

    def test_windows_launcher_open_and_close(self):
        with tempfile.TemporaryDirectory() as directory:
            exe=Path(directory)/'test.exe';exe.write_bytes(b'')
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            service=LauncherService(path,Mock(),Mock(),{})
            item={'name':'测试软件','type':'windows','path':str(exe)}
            with patch('core.windows_process.matching_pids',return_value=[]),patch('core.launchers.subprocess.Popen') as popen:
                self.assertIn('已启动',service.launch(item))
                popen.assert_called_once()
            with patch('core.windows_process.close_windows',return_value='软件已关闭') as close:
                self.assertEqual(service.launch({**item,'action':'close'}),'软件已关闭')
                close.assert_called_once_with(exe)

    def test_unbound_android_never_launches(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            emulator=Mock();service=LauncherService(path,emulator,Mock(),{})
            self.assertIn('尚未绑定',service.launch({'name':'黄瓜短剧','type':'android','package':''}))
            emulator.run.assert_not_called()

    def test_existing_browser_tab_preferred(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            browser=Mock();browser.activate_or_open.return_value=True
            service=LauncherService(path,Mock(),browser,{})
            with patch('core.launchers.webbrowser.open') as open_browser:
                self.assertIn('标签页',service.launch({'name':'站点','type':'website','url':'https://example.com/'}))
                open_browser.assert_not_called()

    def test_voice_launch_dispatch(self):
        launcher=Mock();launcher.match.return_value={'name':'腾讯视频','type':'website','url':'https://v.qq.com/'};launcher.launch_async.return_value='正在处理'
        d=Dispatcher({'wake_word':'小助手','wake_mode':'wake'}, {},Mock(confirm=Mock(return_value=None)),Mock(),Mock(),launcher)
        self.assertEqual(d.dispatch('小助手打开腾讯视频'),'正在处理')
        launcher.launch_async.assert_called_once()

    def test_open_site_without_wake_word(self):
        launcher=Mock();launcher.match.return_value={'name':'哔哩哔哩','type':'website','url':'https://www.bilibili.com/'};launcher.launch_async.return_value='正在处理'
        d=Dispatcher({'wake_word':'小助手','wake_mode':'wake'}, {},Mock(confirm=Mock(return_value=None)),Mock(),Mock(),launcher)
        self.assertEqual(d.dispatch('打开哔站'),'正在处理')

    def test_android_uses_resolved_launcher_activity(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            emulator=Mock();emulator.connect.return_value='serial'
            emulator.run.side_effect=['package:/data/app/example/base.apk','priority=0\nexample.app/.MainActivity\n','Starting: Intent']
            service=LauncherService(path,emulator,Mock(),{})
            result=service.launch({'name':'测试 APP','type':'android','package':'example.app'})
            self.assertIn('example.app/.MainActivity',result)
            emulator.run.assert_any_call('shell','am','start','-n','example.app/.MainActivity')

    def test_emulator_launch_does_not_block_caller(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            service=LauncherService(path,Mock(),Mock(),{})
            gate=threading.Event()
            with patch.object(service,'launch',side_effect=lambda item:(gate.wait(2) or 'done')):
                item={'name':'MuMu','type':'emulator','action':'start'}
                self.assertIn('正在处理',service.launch_async(item))
                self.assertIn('正在进行',service.launch_async(item))
                gate.set()


if __name__=='__main__':unittest.main()
