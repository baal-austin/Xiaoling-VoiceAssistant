import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
import threading,time
from unittest.mock import Mock
from PySide6.QtWidgets import QApplication,QLabel,QAbstractSpinBox
from ui.main_window import MainWindow


class VoiceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_voice_test_mode_never_dispatches(self):
        dispatcher=Mock();dispatcher.browser.token='test';dispatcher.match_only.return_value=Mock(action='pause')
        window=MainWindow({'target':'auto','wake_word':'小助手'},dispatcher)
        window.test_mode.setChecked(True)
        window.on_recognition({'raw':'暂停','corrected':'暂停','confidence':.9,'latency_ms':100,'accepted':True})
        dispatcher.dispatch.assert_not_called()
        dispatcher.emulator.execute.assert_not_called()
        self.assertFalse(window.manual_buttons[0].isEnabled())
        window.quit()

    def test_navigation_keeps_controls_and_model_guard(self):
        dispatcher=Mock();dispatcher.browser.token='test';dispatcher.launchers=None;dispatcher.aliases={}
        window=MainWindow({'wake_word':'小助手','model_path':'models/vosk-model-small-cn-0.22'},dispatcher)
        self.assertEqual(window.pages.count(),7)
        window.navigation.setCurrentRow(2)
        self.assertEqual(window.pages.currentIndex(),2)
        window.model_choice.addItem('测试 Whisper',('Whisper','C:/missing/model.bin'))
        window.select_model(window.model_choice.count()-1)
        self.assertIn('尚未实现',window.result.text())
        window.release_resources();window.quit()

    def test_missing_wake_is_explicit(self):
        dispatcher=Mock();dispatcher.browser.token='test';dispatcher.match_only.return_value=Mock(action='pause');dispatcher.awake_until=0
        window=MainWindow({'target':'auto','wake_word':'小助手','wake_mode':'wake'},dispatcher)
        window.on_recognition({'raw':'暂停','corrected':'暂停','confidence':.95,'latency_ms':100,'accepted':True})
        self.assertIn('缺少唤醒词',window.result.text())
        dispatcher.dispatch.assert_not_called()
        window.quit()

    def test_slow_control_does_not_block_gui(self):
        dispatcher=Mock();dispatcher.browser.token='test'
        gate=threading.Event()
        def slow_dispatch(text):
            gate.wait(2)
            return '完成'
        dispatcher.dispatch.side_effect=slow_dispatch
        window=MainWindow({'target':'auto','wake_word':'小助手'},dispatcher)
        start=time.monotonic();window.handle('小助手暂停')
        self.assertLess(time.monotonic()-start,.2)
        self.assertIn('正在执行',window.result.text())
        gate.set();window.control_queue.join();self.app.processEvents()
        self.assertEqual(window.result.text(),'完成')
        window.release_resources();window.quit()

    def test_compact_target_switch_and_browser_toggle(self):
        dispatcher=Mock();dispatcher.browser.token='test';dispatcher.launchers=None
        dispatcher.browser.diagnose.return_value={'handled':True,'details':{'videoCount':1,'playing':True},'message':'已检测到视频'}
        dispatcher.browser.execute.return_value='视频已暂停'
        window=MainWindow({'target':'auto','wake_word':'小助手'},dispatcher)
        self.assertEqual(window.wake_mode.currentText(),'唤醒词')
        self.assertEqual(window.gain.prefix(),'')
        self.assertEqual(window.gain.buttonSymbols(),QAbstractSpinBox.NoButtons)
        self.assertEqual(window.confidence.buttonSymbols(),QAbstractSpinBox.NoButtons)
        self.assertLessEqual(window.control_stack.currentWidget().layout().columnCount(),5)
        window.save_settings=Mock()
        window.control_target.setCurrentIndex(2)
        self.assertEqual(window.control_stack.currentIndex(),1)
        self.assertEqual(window.settings['selected_control_target'],'emulator')
        window.control_target.setCurrentIndex(1)
        window.manual_browser('toggle');window.control_queue.join();self.app.processEvents()
        self.assertEqual(dispatcher.browser.execute.call_args.args[0].action,'pause')
        dispatcher.browser.diagnose.return_value={'handled':True,'details':{'videoCount':1,'playing':False},'message':'已检测到视频'}
        window.manual_browser('toggle');window.control_queue.join();self.app.processEvents()
        self.assertEqual(dispatcher.browser.execute.call_args.args[0].action,'play')
        window.release_resources();window.quit()

    def test_configured_software_has_separate_controls(self):
        dispatcher=Mock();dispatcher.browser.token='test'
        dispatcher.launchers.items.return_value=[{'name':'记事本','type':'windows','path':'C:/Windows/notepad.exe','phrases':['打开记事本']}]
        dispatcher.launchers.launch_async.return_value='正在处理：记事本'
        window=MainWindow({'target':'auto','wake_word':'小助手'},dispatcher)
        window.save_settings=Mock()
        window.control_target.setCurrentIndex(3)
        self.assertEqual(window.control_stack.currentIndex(),3)
        window.control_configured_software('start')
        self.assertEqual(dispatcher.launchers.launch_async.call_args.args[0]['name'],'记事本')
        window.control_configured_software('close')
        self.assertEqual(dispatcher.launchers.launch_async.call_args.args[0]['action'],'close')
        window._enqueue_control=Mock()
        window.show_configured_window(True)
        window._enqueue_control.assert_called_with('window_software',('maximize','C:/Windows/notepad.exe'))
        window._enqueue_control=MainWindow._enqueue_control.__get__(window)
        window.control_queue.put_nowait=Mock()
        window._enqueue_control('window_software',('maximize','C:/Windows/notepad.exe'))
        self.assertIn('正在执行',window.result.text())
        window.show_feature_help()
        self.assertTrue(window.help_dialog.isVisible())
        self.assertTrue(window.isEnabled())
        self.assertFalse(any(label.text().startswith('扩展令牌：已保存') for label in window.findChildren(QLabel)))
        window.help_dialog.close()
        window.release_resources();window.quit()


if __name__=='__main__':unittest.main()
