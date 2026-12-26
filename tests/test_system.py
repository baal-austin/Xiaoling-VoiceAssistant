import unittest
from controllers.system import SystemController


class SystemTests(unittest.TestCase):
    def test_confirmation_safe_mode(self):
        system=SystemController(dry_run=True)
        system.execute('shutdown')
        self.assertIn('测试模式',system.confirm('确认关机'))
        self.assertIsNone(system.pending)


if __name__=='__main__':unittest.main()
