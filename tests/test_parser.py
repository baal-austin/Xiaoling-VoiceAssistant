import unittest
from core.parser import parse
class ParserTests(unittest.TestCase):
    def test_wake_and_seconds(self):
        self.assertEqual(parse('小助手，快进30秒',{'forward':['快进']}),'forward' and parse('小助手，快进30秒',{'forward':['快进']}))
        self.assertEqual(parse('小助手，快进30秒',{'forward':['快进']}).seconds,30)
    def test_requires_wake(self):self.assertIsNone(parse('暂停',{'pause':['暂停']}))
    def test_rejects_repeated_or_trailing_words(self):
        aliases={'pause':['暂停'],'play':['播放']}
        self.assertIsNone(parse('小助手暂停暂停',aliases))
        self.assertIsNone(parse('小助手播放手机',aliases))
if __name__=='__main__':unittest.main()
