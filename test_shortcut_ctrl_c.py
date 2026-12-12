import unittest
from unittest.mock import Mock
from shortcuts.core import Context
from shortcuts.ctrl_c import MODULE

class CtrlCTests(unittest.TestCase):
    def test_copy_selection_including_whitespace(self):
        for value in ("tekst", " ", "ąę\n"):
            with self.subTest(value=value):
                context = Mock(spec=Context)
                context.selected_text.return_value = value
                MODULE.run(context)
                context.copy_to_clipboard.assert_called_once_with(value)
                context.send_interrupt.assert_not_called()

    def test_interrupt_without_selection(self):
        for value in (None, ""):
            with self.subTest(value=value):
                context = Mock(spec=Context)
                context.selected_text.return_value = value
                MODULE.run(context)
                context.send_interrupt.assert_called_once_with()
                context.copy_to_clipboard.assert_not_called()

if __name__ == "__main__":
    unittest.main()
