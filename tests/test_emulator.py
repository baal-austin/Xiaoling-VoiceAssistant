import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from controllers.emulator import EmulatorController
from utils.subprocess_windows import NO_WINDOW


class EmulatorTests(unittest.TestCase):
    def test_adb_subprocess_has_no_console_window(self):
        emulator=EmulatorController('D:/missing-adb.exe','serial')
        with patch('controllers.emulator.subprocess.run') as run:
            run.return_value.stdout='ok'
            self.assertEqual(emulator.run('devices'),'ok')
            self.assertEqual(run.call_args.kwargs['creationflags'],NO_WINDOW)
    def test_no_device(self):
        emulator=EmulatorController('missing-adb.exe')
        with patch.object(emulator,'instance_info',return_value=None), patch.object(emulator,'devices',return_value=[]), patch('controllers.emulator.subprocess.run'):
            self.assertIsNone(emulator.connect())

    def test_calibration_round_trip(self):
        emulator=EmulatorController()
        with tempfile.TemporaryDirectory() as directory:
            emulator.rules_path=Path(directory)/'apps.json'
            with patch.object(emulator,'run',return_value='Physical size: 1000x500'):
                emulator.calibrate('example.app','next',250,100)
            rule=json.loads(emulator.rules_path.read_text())['example.app']['next']
            self.assertEqual(rule,{'x':.25,'y':.2})


if __name__=='__main__':unittest.main()
