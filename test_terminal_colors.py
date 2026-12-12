import unittest
from terminal_colors import roles,fallback
class ColorTests(unittest.TestCase):
    def test_root(self):
        p="root@dietpi-radio-v2:~/icecast_dashboard_v2# "
        self.assertEqual(roles(p+"hostname"),(len(p),"command"))
    def test_user(self):
        self.assertEqual(roles("user@host:~$ ls"),(len("user@host:~$ "),"command"))
    def test_output(self):
        self.assertEqual(roles("capacity:12"),(0,"output"))
    def test_continuation(self):
        self.assertEqual(roles("> done"),(2,"command"))
    def test_custom(self):
        self.assertEqual(fallback("result",{"output_color":"#abcdef"})[2],"#abcdef")
