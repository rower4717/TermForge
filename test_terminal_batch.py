import unittest
import queue
from terminal_batch import drain

class BatchTests(unittest.TestCase):
    def test_order_and_bytes(self):
        q=queue.Queue()
        for event in [("data",b"\xc4"),("data",b"\x85"),("resize",[80,24]),("data",b"\x1b["),("data",b"31m"),("closed",None)]:q.put(event)
        self.assertEqual(list(drain(q)),[("data",(b"\xc4\x85",2)),("resize",[80,24]),("data",(b"\x1b[31m",2)),("closed",None)])
    def test_limits(self):
        q=queue.Queue()
        for i in range(5):q.put(("data",b"aa"))
        self.assertEqual(list(drain(q,limit=3,max_bytes=4)),[("data",(b"aaaa",2)),("data",(b"aa",1))])
        self.assertEqual(list(drain(q)),[("data",(b"aaaa",2))])
