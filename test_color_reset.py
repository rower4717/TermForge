import unittest
from terminal_colors import reset_colors,DEFAULT_COLORS,fallback

class ColorResetTests(unittest.TestCase):
    def test_only_colors_reset(self):
        old={"theme":"Jasny","font_size":9,"host_font_sizes":{"a":8},"command_buttons":[{"label":"x"}],"background":"#ffffff","output_color":"#000000"}
        new=reset_colors(old)
        for key,value in DEFAULT_COLORS.items():self.assertEqual(new[key],value)
        for key in ("theme","font_size","host_font_sizes","command_buttons"):self.assertEqual(new[key],old[key])
        self.assertEqual(old["background"],"#ffffff")
    def test_fallback(self):
        self.assertEqual(fallback("output",reset_colors({}))[2],"#a9d2fa")
