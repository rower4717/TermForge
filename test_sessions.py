import tempfile
import unittest
from sessions import Sessions
class SessionTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            s=Sessions(d,lambda b,decrypt=False: b[::-1])
            sid=s.save("test","localhost",22,"root","secret")
            self.assertEqual(s.password(s.list()[0]),"secret")
            s.save("new","localhost",22,"root","",sid)
            self.assertEqual(len(s.list()),1)
            s.delete(sid)
            self.assertEqual(s.list(),[])
