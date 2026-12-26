import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from PySide6.QtWidgets import QApplication
from core.launchers import LauncherService
from ui.launchers import LauncherDialog


class LauncherUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_add_and_remove_launcher(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            service=LauncherService(path,Mock(),Mock(),{})
            dialog=LauncherDialog(service)
            dialog.kind.setCurrentIndex(dialog.kind.findData('website'))
            dialog.name.setText('站点');dialog.phrases.setText('打开站点');dialog.value.setText('https://example.com/')
            dialog.add()
            self.assertEqual(len(service.items()),1)
            dialog.list.setCurrentRow(0);dialog.delete()
            self.assertEqual(len(service.items()),0)

    def test_windows_exe_and_close_phrase_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json';path.write_text('{"items":[]}')
            service=LauncherService(path,Mock(),Mock(),{})
            dialog=LauncherDialog(service)
            dialog.kind.setCurrentIndex(dialog.kind.findData('windows'));dialog.name.setText('记事本')
            dialog.phrases.setText('打开记事本');dialog.close_phrases.setText('关闭记事本')
            dialog.value.setText('C:/Windows/notepad.exe');dialog.add()
            self.assertEqual(service.match('关闭记事本')['action'],'close')
            dialog.list.setCurrentRow(0)
            self.assertEqual(dialog.value.text(),'C:/Windows/notepad.exe')
            self.assertEqual(dialog.close_phrases.text(),'关闭记事本')

    def test_click_same_item_deselects_and_clears_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'launchers.json'
            path.write_text(json.dumps({'items':[{'name':'站点','type':'website','url':'https://example.com/','phrases':['打开站点']}]},ensure_ascii=False),encoding='utf-8')
            dialog=LauncherDialog(LauncherService(path,Mock(),Mock(),{}))
            self.assertIsNone(dialog.kind.currentData())
            self.assertEqual(dialog.name.text(),'')
            item=dialog.list.item(0)
            dialog.toggle_selection(item)
            self.assertEqual(dialog.name.text(),'站点')
            dialog.toggle_selection(item)
            self.assertEqual(dialog.list.currentRow(),-1)
            self.assertIsNone(dialog.kind.currentData())
            self.assertEqual(dialog.name.text(),'')

    def test_populated_dialog_opens_with_empty_form_and_dynamic_target(self):
        path=Path(__file__).resolve().parents[1]/'config'/'launchers.json'
        dialog=LauncherDialog(LauncherService(path,Mock(),Mock(),{}))
        dialog.show();self.app.processEvents()
        self.assertEqual(dialog.list.currentRow(),-1)
        self.assertEqual(dialog.name.text(),'')
        dialog.kind.setCurrentIndex(dialog.kind.findData('android'))
        self.assertEqual(dialog.browse.text(),'选择 APP')
        self.assertFalse(dialog.wake_hotkey.isVisible())
        dialog.close()


if __name__=='__main__':unittest.main()
