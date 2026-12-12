import unittest
from command_buttons import validate,configured,command_text
class CommandTests(unittest.TestCase):
    def test_command(self):
        self.assertEqual(validate(" Wyczyść ","clear"),{"label":"Wyczyść","command":"clear","enter":False})
    def test_no_execution_controls(self):
        for command in ["clear\n","clear\r","clear\x03","clear\x1b","clear\t","clear\u2028",""]:
            with self.assertRaises(ValueError):validate("x",command)
    def test_invalid_config(self):
        self.assertEqual(configured({"command_buttons":[{"label":"x","command":"ls"},{"label":"bad","command":"ls\n"}]}),[{"label":"x","command":"ls","enter":False}])

    def test_enter(self):
        self.assertEqual(command_text({"label":"x","command":"ls","enter":True}),"ls\r")
        self.assertEqual(command_text({"label":"x","command":"ls"}),"ls")
        self.assertEqual(command_text({"label":"x","command":"ls","enter":"false"}),"ls")
