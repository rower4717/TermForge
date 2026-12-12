import unittest
import queue
import tempfile
from pathlib import Path
from ssh_worker import Engine,enc
class Fake:
    def __init__(self,data,ask):self.events=queue.Queue();self.events.put(("connected",None));self.sent=[]
    def connect(self,*args):pass
    def send(self,data):self.sent.append(data)
    def resize(self,*args):pass
    def close(self):pass
class WorkerTests(unittest.TestCase):
    def test_two_views_same_connection(self):
        import time
        with tempfile.TemporaryDirectory() as d:
            engine=Engine(Path(d),{"host":"fake","port":22,"user":"u"},"",Fake)
            try:
                end=time.monotonic()+2
                while engine.state!="connected" and time.monotonic()<end:time.sleep(.01)
                engine.execute("send",[enc(b"abc")])
                engine.conn.events.put(("data",b"reply"))
                end=time.monotonic()+2
                while len(engine.events)<2 and time.monotonic()<end:time.sleep(.01)
                first=engine.execute("poll",[0])
                second=engine.execute("poll",[0])
                self.assertEqual(first["events"],second["events"])
                self.assertEqual(engine.conn.sent,[b"abc"])
                self.assertEqual(second["events"][-1][1],enc(b"reply"))
            finally:engine.execute("close",[])
