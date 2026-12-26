import unittest
from core.single_instance import SingleInstance
from controllers.browser import BrowserController


class LifecycleTests(unittest.TestCase):
    def test_single_instance_mutex(self):
        first=SingleInstance('Local\\VoiceAssistantLifecycleTest')
        second=SingleInstance('Local\\VoiceAssistantLifecycleTest')
        try:
            self.assertFalse(first.already_running)
            self.assertTrue(second.already_running)
        finally:
            second.close();first.close()

    def test_browser_bridge_closes(self):
        bridge=BrowserController(0)
        self.assertTrue(bridge.thread.is_alive())
        bridge.close()
        self.assertFalse(bridge.thread.is_alive())


if __name__=='__main__':unittest.main()
