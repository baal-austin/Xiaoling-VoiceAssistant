import os,json,tempfile,unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from ui_v2.aliases import update,AliasDialog,FIELDS
from core.launchers import LauncherService
from core.parser import parse

class AliasTests(unittest.TestCase):
    def test_edit(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"commands.json"
            aliases={"fullscreen":["全屏"],"shutdown":["关机"],"pause":["暂停","停"]}
            p.write_text(json.dumps(aliases))
            service=LauncherService(p.with_name("launchers.json"),None,None,{})
            service.save([dict(name="应用",type="windows",phrases=["打开应用"],close_phrases=["关闭应用"],show_phrases=["显示应用"],maximize_phrases=["放大应用"])])
            def save(source,text):
                nonlocal aliases
                aliases=update(p,service,{"wake_word":"小助手"},aliases,service.items(),source,text)
            dlg=AliasDialog(None,"全屏","",lambda t:save((None,"fullscreen"),t))
            dlg.show()
            dlg.field.setText("铺满；大屏;铺满")
            QTest.keyClick(dlg.field,Qt.Key_Return)
            self.assertEqual(dlg.result(),1)
            self.assertEqual(parse("小助手网页铺满",aliases).action,"fullscreen")
            save((None,"pause"),"")
            self.assertEqual(aliases["pause"],["暂停"])
            for i,field in enumerate(FIELDS):
                save((0,field),"别名"+str(i))
                self.assertEqual(service.match("别名"+str(i)).get("action","start"),("start","close","show","maximize")[i])
            for word in ["确认关机","暂停","别名1"]:
                with self.assertRaises(ValueError):save((None,"fullscreen"),word)
            self.assertEqual(json.loads(p.read_text()),aliases)
