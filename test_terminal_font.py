import unittest
from terminal_font import font_size

class FontTests(unittest.TestCase):
    def test_default_and_host(self):
        s={"font_size":12,"host_font_sizes":{"192.168.1.1":9}}
        self.assertEqual(font_size(s,"192.168.1.1"),9)
        self.assertEqual(font_size(s,"192.168.1.2"),12)
    def test_bounds(self):
        self.assertEqual(font_size({"font_size":100},"a"),32)
        self.assertEqual(font_size({"font_size":1},"a"),8)
    def test_invalid(self):
        self.assertEqual(font_size({"font_size":"bad","host_font_sizes":None},"a"),12)
