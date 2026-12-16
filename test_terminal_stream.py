import unittest,time
from terminal_stream import chunks,Sender,Transcript,history_size,resize_history
class StreamTests(unittest.TestCase):
    def test_large_unicode(self):
        text="ąż🙂\n"*100000
        self.assertEqual(b"".join(chunks(text)).decode(),text)
        self.assertTrue(all(len(x)<=32768 for x in chunks(text)))
    def test_order(self):
        sent=[]
        sender=Sender(sent.append,lambda *a:None)
        try:
            sender.submit("a"*100000)
            sender.submit("ż\r")
            end=time.monotonic()+3
            while sender.busy() and time.monotonic()<end:time.sleep(.01)
            self.assertEqual(b"".join(sent).decode(),"a"*100000+"ż\r")
        finally:sender.close()
    def test_transcript(self):
        t=Transcript()
        try:
            t.append(b"\x1b[32m")
            t.append(b"hello\r\n"*20000)
            self.assertEqual(t.copy(),"hello\n"*20000)
        finally:t.close()
    def test_response_range(self):
        t=Transcript()
        try:
            t.append(b"old\r\n")
            start=t.end()
            t.append(b"new\r\n"*20000)
            end=t.end()
            t.append(b"later")
            self.assertEqual(t.copy(start,end),"new\n"*20000)
        finally:t.close()
    def test_history(self):
        import pyte
        s=pyte.HistoryScreen(100,30,history=2000)
        resize_history(s,10000)
        self.assertEqual(s.history.top.maxlen,10000)
        self.assertEqual(history_size(None),10000)
