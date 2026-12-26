import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QToolButton
from core.launchers import LauncherService
from ui_v2.launch_page import LaunchPage
from ui_v2.launcher_dialog import LauncherEditor
from ui_v2.control_page import ControlPage
from ui_v2.logs_page import LogsPage
from ui_v2.live import LiveWindow
from core.grammar import phrases


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "launchers.json"
        self.service = LauncherService(self.file, None, None, {})
        self.service.save(
            [
                {
                    "type": "browser",
                    "name": "当前网站",
                    "action": "close_current",
                    "phrases": ["关闭网站"],
                }
            ]
        )

    def test_edit_reload_search_delete(self):
        p = LaunchPage()
        p.service = self.service
        p.changed = Mock()
        p.run = Mock(return_value="已发送")
        p.saved = Mock()
        p.reload()
        p.add.click()
        dlg = p.editor
        dlg.name.setText("测试站")
        dlg.target.setText("https://example.org/")
        dlg.phrases["open"].setText("打开测试站；启动示例")
        dlg.phrases["close"].setText("关闭测试站")
        dlg.buttons["添加"].click()
        self.assertEqual(self.service.match("启动示例")["name"], "测试站")
        self.assertIn("启 动 示 例", phrases({}, "小助手", self.service.items()))
        p.search.setText("不存在")
        self.assertTrue(p.rows[0][1][0].isHidden())
        p.search.setText("启动示例")
        self.assertFalse(p.rows[0][1][0].isHidden())
        p.edit(1)
        p.editor.buttons["测试关闭"].click()
        self.assertEqual(p.run.call_args.args[1], "close")
        p.editor.name.setText("另一个名称")
        p.editor.buttons["保存修改"].click()
        self.assertEqual(self.service.match("关闭测试站")["name"], "另一个名称")
        p.edit(1)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            p.editor.buttons["删除"].click()
        self.assertEqual(len(self.service.items()), 1)
        self.assertEqual(self.service.match("关闭网站")["action"], "close_current")
        self.assertEqual(p.saved.call_count, 3)

    def test_fields(self):
        obj = dict(
            type="windows",
            name="程序",
            path=r"C:\Tools\test.exe",
            phrases=["打开程序"],
            wake_hotkey="Ctrl+Alt+A",
            disable_maximize=True,
            show_phrases=["显示程序"],
            maximize_phrases=["放大程序"],
            extra=7,
        )
        dlg = LauncherEditor(None, obj)
        self.assertEqual(dlg.value(), obj)
        for i, label in enumerate(["选择网址", "选择应用", "选择软件"]):
            dlg.kind.setCurrentIndex(i)
            self.assertEqual(dlg.choose.text(), label)
            self.assertEqual(dlg.target.text(), "")

    def test_controls(self):
        page = ControlPage()
        page.run = Mock()
        page.update_targets(
            [
                dict(type="emulator", name="MuMu"),
                dict(type="android", name="红果", package="com.phoenix.read"),
                dict(type="windows", name="QQ", disable_maximize=True),
            ]
        )
        for i, n in enumerate([9, 9, 4, 6, 4]):
            page.choice.setCurrentIndex(i)
            buttons = [
                w for w in page.findChildren(QToolButton) if not w.parent().isHidden()
            ]
            self.assertEqual(len(buttons), n)
            buttons[0].click()
            self.assertEqual(page.run.call_args.args[0], page.choice.currentData())
        self.assertFalse(next(w for w in buttons if w.text() == "窗口最大化").isEnabled())

    def test_test_mode_blocks_actions(self):
        window = Mock()
        window.backend.test_mode.isChecked.return_value = True
        LiveWindow.manual(window, dict(type="browser"), "下一集")
        LiveWindow.run_item(window, dict(type="emulator"), "start")
        window.backend.manual_browser.assert_not_called()
        window.dispatcher.launchers.launch_async.assert_not_called()

    def test_log_tail(self):
        log = LogsPage()
        log.path = self.file
        self.file.write_text(
            "INFO:root:old\n2026-12-14 18:00:00 ERROR failed\ntrace\n", encoding="utf8"
        )
        log.poll()
        self.assertEqual(len(log.records), 2)
        log.errors.setChecked(True)
        self.assertEqual(
            log.visible_records, [("2026-12-14 18:00:00", "ERROR", "failed\ntrace")]
        )
        log.clear_view()
        log.poll()
        self.assertFalse(log.records)
        with log.path.open("a", encoding="utf8") as f:
            f.write("INFO:root:new\n")
        log.poll()
        log.errors.setChecked(False)
        self.assertEqual(log.visible_records, [("—", "INFO", "new")])
        self.assertIn("old", log.path.read_text(encoding="utf8"))
