import unittest
from unittest.mock import Mock
from shortcuts.core import Context
from shortcuts.ctrl_v import MODULE

class CtrlVTests(unittest.TestCase):
    def test_paste_preserves_text(self):
        for value in ("tekst", "ąę\nls\r\n", " "):
            with self.subTest(value=value):
                context = Mock(spec=Context)
                context.clipboard_text.return_value = value
                MODULE.run(context)
                context.paste_text.assert_called_once_with(value)
                context.send_interrupt.assert_not_called()

    def test_empty_clipboard(self):
        for value in (None, ""):
            with self.subTest(value=value):
                context = Mock(spec=Context)
                context.clipboard_text.return_value = value
                MODULE.run(context)
                context.paste_text.assert_not_called()

if __name__ == "__main__":
    unittest.main()
