import unittest
from command_buttons import validate,configured
class CommandTests(unittest.TestCase):
    def test_command(self):
        self.assertEqual(validate(" Wyczyść ","clear"),{"label":"Wyczyść","command":"clear"})
    def test_no_execution_controls(self):
        for command in ["clear\n","clear\r","clear\x03","clear\x1b","clear\t","clear\u2028",""]:
            with self.assertRaises(ValueError):validate("x",command)
    def test_invalid_config(self):
        self.assertEqual(configured({"command_buttons":[{"label":"x","command":"ls"},{"label":"bad","command":"ls\n"}]}),[{"label":"x","command":"ls"}])
