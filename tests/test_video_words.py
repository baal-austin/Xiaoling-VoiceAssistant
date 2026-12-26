import os, unittest, json, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from ui_v2.video_words import VideoWords,save_video_words
from core.parser import parse
from core.grammar import phrases

class VideoWordsTests(unittest.TestCase):
    def test_edit(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"commands.json"
            path.write_bytes((Path(__file__).resolve().parents[1]/"defaults/commands.json").read_bytes())
            initial=path.read_bytes()
            dlg=VideoWords(None,json.loads(initial),lambda data:save_video_words(path,data,[],dict(wake_word="小助手")))
            for invalid in ("","关机","下一集","木木暂停","快进十秒"):
                dlg.fields["pause"].setText(invalid)
                dlg.submit.click()
                self.assertEqual(initial,path.read_bytes())
            data=dict(pause="停一下；先停",play="接着放;继续看",next="换一集",previous="上一级")
            for key,value in data.items():dlg.fields[key].setText(value)
            dlg.submit.click()
            self.assertEqual(dlg.result(),1)
            saved=json.loads(path.read_bytes())
            self.assertEqual(saved["pause"],["停一下","先停"])
            self.assertEqual(saved["play"],["接着放","继续看"])
            self.assertIsNone(parse("小助手暂停",saved))
            grammar={s.replace(" ","") for s in phrases(saved,"小助手")}
            for key in data:
                for word in saved[key]:
                    for prefix,target in [("网页","browser"),("浏览器","browser"),("木木","emulator"),("模拟器","emulator")]:
                        text="小助手"+prefix+word
                        cmd=parse(text,saved)
                        self.assertEqual((cmd.action,cmd.target),(key,target))
                        self.assertIn(text,grammar)
