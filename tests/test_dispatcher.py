import unittest
from unittest.mock import Mock,patch
from core.dispatcher import Dispatcher
class DispatcherTests(unittest.TestCase):
 def test_unknown_target_safe(self):
  d=Dispatcher({'wake_word':'wake','target':'auto'},{'pause':['pause']},Mock(confirm=Mock(return_value=None)),Mock(),Mock())
  with patch('core.dispatcher.target',return_value='unknown'):
   self.assertIn('\u672a\u6267\u884c',d.dispatch('wake pause'))
 def test_continuous_and_debounce(self):
  emulator=Mock();emulator.execute.return_value='sent'
  d=Dispatcher({'wake_word':'wake','target':'emulator','wake_seconds':15,'command_debounce_seconds':2},
               {'pause':['pause'],'next':['next']},Mock(confirm=Mock(return_value=None)),Mock(),emulator)
  self.assertEqual(d.dispatch('wake 木木pause'),'sent')
  self.assertIn('重复',d.dispatch('木木pause'))
  self.assertEqual(d.dispatch('木木next'),'sent')
  self.assertEqual(emulator.execute.call_count,2)
 def test_auto_targets_active_short_series_when_gui_foreground(self):
  emulator=Mock();emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.component.shortvideo.impl.ShortSeriesActivity'};emulator.execute.return_value='sent'
  d=Dispatcher({'wake_word':'wake','target':'auto'},{'pause':['pause']},Mock(confirm=Mock(return_value=None)),Mock(),emulator)
  with patch('core.dispatcher.target',return_value='unknown'):
   self.assertEqual(d.dispatch('wake pause'),'sent')
  self.assertEqual(d.settings['last_target'],'emulator')
 def test_disconnected_browser_falls_back_to_short_series(self):
  emulator=Mock();emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.component.shortvideo.impl.ShortSeriesActivity'};emulator.execute.return_value='sent'
  browser=Mock();browser.last_heartbeat=0
  d=Dispatcher({'wake_word':'wake','target':'auto','last_target':'browser'},
               {'pause':['pause']},Mock(confirm=Mock(return_value=None)),browser,emulator)
  with patch('core.dispatcher.target',return_value='browser'):
   self.assertEqual(d.dispatch('wake pause'),'sent')
  browser.execute.assert_not_called()
 def test_selected_mumu_ignores_windows_foreground(self):
  emulator=Mock();emulator.execute.return_value='sent'
  browser=Mock()
  d=Dispatcher({'wake_word':'wake','target':'auto','selected_control_target':'emulator'},
               {'pause':['pause']},Mock(confirm=Mock(return_value=None)),browser,emulator)
  with patch('core.dispatcher.target',return_value='browser') as foreground:
   self.assertEqual(d.dispatch('wake pause'),'sent')
   foreground.assert_not_called()
  browser.execute.assert_not_called()
  emulator.execute.assert_called_once()
 def test_auto_can_find_red_fruit_home_feed(self):
  emulator=Mock();emulator.execute.return_value='sent'
  emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.pages.splash.SplashActivity'}
  d=Dispatcher({'wake_word':'wake','target':'auto','last_target':'unknown'},
               {'pause':['pause']},Mock(confirm=Mock(return_value=None)),Mock(),emulator)
  with patch('core.dispatcher.target',return_value='unknown'):
   self.assertEqual(d.dispatch('wake pause'),'sent')
