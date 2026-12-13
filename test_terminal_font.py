import unittest
from terminal_font import font_size,global_font_settings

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
    def test_global_overrides(self):
        old={"font_size":12,"host_font_sizes":{"a":9,"b":15},"theme":"Ciemny"}
        new=global_font_settings(old,10)
        self.assertEqual([font_size(new,k) for k in ("a","b","c")],[10,10,10])
        self.assertEqual(new["theme"],"Ciemny")
        self.assertEqual(old["host_font_sizes"]["a"],9)
        with self.assertRaises(ValueError):global_font_settings(old,33)
