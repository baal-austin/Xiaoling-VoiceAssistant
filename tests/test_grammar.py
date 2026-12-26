import json
import unittest
from unittest.mock import Mock
from core.grammar import grammar_json
from core.parser import normalize, parse
from core.dispatcher import Dispatcher


class GrammarTests(unittest.TestCase):
    def test_dynamic_grammar_and_unknown(self):
        values=json.loads(grammar_json({'next':['下一集']},'小助手'))
        self.assertIn('[unk]',values)
        self.assertIn('下 一 集',values)
        self.assertIn('小 助 手 下 一 集',values)

    def test_normalize_homophone(self):
        self.assertEqual(normalize(' 小 助 手， 下 一 级！',{'下一级':'下一集'}),'小助手下一集')

    def test_direct_mode_restricts_system(self):
        system=Mock(confirm=Mock(return_value=None))
        emulator=Mock();emulator.execute.return_value='sent'
        d=Dispatcher({'wake_word':'小助手','wake_mode':'direct','target':'emulator'},
                     {'pause':['暂停'],'shutdown':['关机']},system,Mock(),emulator)
        self.assertEqual(d.dispatch('木木暂停'),'sent')
        self.assertIn('禁止系统操作',d.dispatch('关机'))
        system.execute.assert_not_called()


if __name__=='__main__':unittest.main()
