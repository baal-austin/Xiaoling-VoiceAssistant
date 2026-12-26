"""Touch-only controls confirmed by the user for the Phoenix short-series player."""
import time
import logging


class PhoenixReadAdapter:
    package = 'com.phoenix.read'
    activity = 'com.dragon.read.component.shortvideo.impl.ShortSeriesActivity'
    home_activity = 'com.dragon.read.pages.splash.SplashActivity'

    def __init__(self, emulator, settings=None):
        self.emulator = emulator
        self.settings = settings or {}
        self.last_action = None
        self.last_at = 0.0

    def execute(self, command):
        action = command.action
        if action not in ('play', 'pause', 'next', 'previous'):
            return '当前 APP 不支持此操作'
        app = self.emulator.foreground_app()
        if not app or app.get('package') != self.package:
            return '控制失败：红果短剧未处于安卓前台'
        activity = app.get('activity')
        if activity not in (self.activity, self.home_activity):
            return f'控制失败：红果当前页面不支持触屏视频控制（{activity or "未知页面"}）'
        home = activity == self.home_activity
        key = 'toggle' if action in ('play', 'pause') else action
        now = time.monotonic()
        if key == self.last_action and now - self.last_at < self.settings.get('debounce_seconds', 2.0):
            return '重复指令已忽略'
        width, height = self.emulator.display_size()
        if key == 'toggle':
            self.emulator.run('shell', 'input', 'tap', str(round(width * .5)), str(round(height * .5)))
            result = '指令已发送，效果待确认：首页推荐视频中心点击切换播放/暂停' if home else '指令已发送，效果待确认：画面中心点击切换播放/暂停'
        else:
            swipe = self.settings.get('swipe', {})
            x = round(width * swipe.get('x', .5))
            top = round(height * swipe.get('top', 500 / 1440))
            bottom = round(height * swipe.get('bottom', 1000 / 1440))
            duration = int(swipe.get('duration_ms', 400))
            start, end = (bottom, top) if key == 'next' else (top, bottom)
            self.emulator.run('shell', 'input', 'swipe', str(x), str(start), str(x), str(end), str(duration))
            result = ('指令已发送，效果待确认：已滑动切换首页推荐视频，不代表同一短剧的上下集' if home
                      else '指令已发送，效果待确认：请核对集数是否只变化一集')
        self.last_action, self.last_at = key, now
        logging.info('Phoenix short-series action=%s size=%sx%s result=%s', key, width, height, result)
        return result
