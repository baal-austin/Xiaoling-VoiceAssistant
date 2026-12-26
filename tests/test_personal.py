import unittest, os, tempfile, json
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget
from core import personal
from ui_v2.enrollment import Enrollment


class PersonalTests(unittest.TestCase):
    def setUp(self):
        self.aliases = json.loads(
            (Path(__file__).resolve().parents[1] / "config/commands.json").read_text(
                encoding="utf8"
            )
        )
        self.f = [[1.0, 0.0]] * 14
        self.launch = Mock()
        self.launch.match.return_value = None

    def test_distance(self):
        data = dict(samples=dict(next=[dict(features=self.f)] * 3))
        self.assertEqual(personal.match(self.f, data), "next")
        self.assertIsNone(personal.match([[0, 1]] * 15, data))
        data["samples"]["previous"] = data["samples"]["next"]
        self.assertIsNone(personal.match(self.f, data))
        with self.assertRaises(ValueError):
            personal.sample(bytes(12000), self.f, "")

    def test_rules(self):
        def use(text):
            return personal.resolve(
                text,
                dict(rules={"下一季": "next", "危险": "shutdown"}),
                self.aliases,
                "小助手",
                self.launch,
                "pause",
            )

        self.assertEqual(use("小助手木木下一季"), "小助手木木下一集")
        self.assertEqual(use("网页下一集"), "网页下一集")
        self.assertEqual(use("危险"), "危险")
        self.assertEqual(use("确认关机"), "确认关机")

    def test_dialog(self):
        app = QApplication.instance() or QApplication([])
        parent = QWidget()
        parent.backend = b = Mock()
        parent.launch = Mock()
        parent.launch.service.items.return_value = []
        b.personal = {}
        b.settings = dict(wake_word="小助手", para_path="test")
        b.dispatcher.aliases = self.aliases
        b.dispatcher.match_only.return_value = None
        b.dispatcher.launchers = self.launch
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            personal, "ROOT", Path(tmp) / "profile.json"
        ), patch("ui_v2.enrollment.ParaWorker"):
            dlg = Enrollment(parent)
            dlg.show()
            app.processEvents()
            dlg.target.setCurrentIndex(dlg.target.findData("next"))
            dlg.worker.ready = True
            dlg.check()
            for i in range(3):
                dlg.record.click()
                dlg.receive(
                    dict(
                        ticket=dlg.serial,
                        pcm=b"\x10\x03" * 8000,
                        features=self.f,
                        corrected="下一季",
                    )
                )
            self.assertEqual(len(dlg.samples), 3)
            dlg.add()
            dlg.enabled.setChecked(True)
            dlg.commit()
            self.assertEqual(personal.load()["rules"]["下一季"], "next")
            self.assertEqual(personal.match(self.f, personal.load()), "next")
            b.handle.assert_not_called()
            b.dispatcher.dispatch.assert_not_called()
