import unittest
from unittest.mock import Mock
from adapters.phoenix_read import PhoenixReadAdapter
from core.parser import Command


class PhoenixReadTests(unittest.TestCase):
    def test_seek_refuses_without_duration(self):
        emulator=Mock()
        message=PhoenixReadAdapter(emulator).execute(Command('forward',30))
        self.assertIn('不支持',message)
        emulator.run.assert_not_called()

    def test_episode_gesture_uses_display_size(self):
        emulator=Mock()
        emulator.display_size.return_value=(2560,1440)
        emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.component.shortvideo.impl.ShortSeriesActivity'}
        message=PhoenixReadAdapter(emulator).execute(Command('next'))
        self.assertIn('待确认',message)
        emulator.run.assert_called_once_with('shell','input','swipe','1280','1000','1280','500','400')

    def test_pause_and_play_are_same_toggle(self):
        emulator=Mock()
        emulator.display_size.return_value=(2560,1440)
        emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.component.shortvideo.impl.ShortSeriesActivity'}
        adapter=PhoenixReadAdapter(emulator)
        self.assertIn('切换',adapter.execute(Command('pause')))
        self.assertIn('重复',adapter.execute(Command('play')))
        emulator.run.assert_called_once_with('shell','input','tap','1280','720')

    def test_wrong_activity_does_not_touch(self):
        emulator=Mock()
        emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'OtherActivity'}
        self.assertIn('控制失败',PhoenixReadAdapter(emulator).execute(Command('next')))
        emulator.run.assert_not_called()

    def test_home_feed_uses_touch_and_labels_recommendations(self):
        emulator=Mock();emulator.display_size.return_value=(2560,1440)
        emulator.foreground_app.return_value={'package':'com.phoenix.read','activity':'com.dragon.read.pages.splash.SplashActivity'}
        adapter=PhoenixReadAdapter(emulator)
        self.assertIn('首页推荐视频',adapter.execute(Command('pause')))
        emulator.run.assert_called_with('shell','input','tap','1280','720')
        adapter.last_at=0
        self.assertIn('不代表同一短剧的上下集',adapter.execute(Command('next')))
        emulator.run.assert_called_with('shell','input','swipe','1280','1000','1280','500','400')

    def test_other_package_still_refused(self):
        emulator=Mock();emulator.foreground_app.return_value={'package':'other.app','activity':'com.dragon.read.pages.splash.SplashActivity'}
        self.assertIn('控制失败',PhoenixReadAdapter(emulator).execute(Command('play')))
        emulator.run.assert_not_called()


if __name__=='__main__':unittest.main()
