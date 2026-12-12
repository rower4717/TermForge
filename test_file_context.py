import unittest
from file_context import directory,filename_at,resolve
class FileContextTests(unittest.TestCase):
    def test_prompt(self):
        self.assertEqual(directory(["root@host:~/abc# ls","lola.conf"]), "~/abc")
    def test_name(self):
        self.assertEqual(filename_at("a.txt   lola.conf",10),"lola.conf")
    def test_resolve(self):
        self.assertEqual(resolve("lola.conf","~/abc","/root"),"/root/abc/lola.conf")
    def test_unknown(self):
        self.assertIsNone(resolve("lola.conf",None,"/root"))
