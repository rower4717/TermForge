import unittest
from unittest.mock import Mock
from shortcuts.ctrl_a import MODULE
class CtrlATest(unittest.TestCase):
    def test_select(self):
        c=Mock()
        MODULE.run(c)
        c.select_all.assert_called_once_with()
