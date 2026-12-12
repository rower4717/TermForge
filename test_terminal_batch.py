import unittest
import queue
from terminal_batch import drain,poll_delay
from unittest.mock import patch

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
    def test_large_backlog(self):
        q=queue.Queue()
        for _ in range(1311):q.put(("data",b"abc"))
        with patch("terminal_batch.time.perf_counter",return_value=0):
            self.assertEqual(list(drain(q)),[("data",(b"abc"*1311,1311))])
        self.assertEqual(poll_delay(q),40)
    def test_budget_preserves_pending_events(self):
        q=queue.Queue()
        for _ in range(5):q.put(("data",b"x"))
        with patch("terminal_batch.time.perf_counter",side_effect=[0,.001,.02]):
            self.assertEqual(list(drain(q)),[("data",(b"xx",2))])
        self.assertEqual(q.qsize(),3)
        self.assertEqual(poll_delay(q),1)
