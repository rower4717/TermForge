import unittest
from unittest.mock import Mock
from shortcuts.ctrl_f import MODULE
class CtrlFTest(unittest.TestCase):
    def test_find(self):
        c=Mock()
        MODULE.run(c)
        c.find_text.assert_called_once_with()
