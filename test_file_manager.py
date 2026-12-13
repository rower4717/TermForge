import unittest
from file_manager import copy_chunks,valid_name,CHUNK
class FileManagerTests(unittest.TestCase):
    def test_chunks(self):
        data=b"x"*(CHUNK+7);out=bytearray()
        copy_chunks(lambda off,n:data[off:off+n],lambda off,b:out.extend(b),len(data),lambda n,total:None)
        self.assertEqual(bytes(out),data)
    def test_short(self):
        with self.assertRaises(IOError):copy_chunks(lambda o,n:b"",lambda o,b:None,1,lambda n,t:None)
    def test_names(self):
        for name in ("..","a/b","a\\b",""):
            with self.assertRaises(ValueError):valid_name(name)
        self.assertEqual(valid_name("plik ą.txt"),"plik ą.txt")
