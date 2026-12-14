import unittest
from unittest.mock import patch,Mock
from connection_monitor import options,keepalive_seconds,ping_host
from sessions import Sessions
from tempfile import TemporaryDirectory
class MonitorTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(options({}),dict(ping_enabled=False,ping_interval=30,keepalive_enabled=True,keepalive_interval=30))
    def test_independent(self):
        self.assertEqual(keepalive_seconds({"ping_enabled":True,"ping_interval":15,"keepalive_enabled":False}),0)
        self.assertEqual(keepalive_seconds({"keepalive_interval":120}),120)
        self.assertEqual(options({"ping_interval":9})["ping_interval"],30)
    def test_profiles(self):
        with TemporaryDirectory() as d:
            s=Sessions(d,protector=lambda b:b)
            s.save("a","127.0.0.1",22,"root","",monitoring={"ping_enabled":True,"ping_interval":15,"keepalive_enabled":False})
            s.save("b","127.0.0.1",22,"root","",monitoring={"keepalive_interval":120})
            a,b=s.list()
            self.assertTrue(a["ping_enabled"])
            self.assertFalse(a["keepalive_enabled"])
            self.assertEqual(b["keepalive_interval"],120)
    @patch("connection_monitor.subprocess.run")
    def test_no_reply(self,run):
        run.return_value=Mock(returncode=1,stdout=b"")
        self.assertEqual(ping_host("127.0.0.1"),"Brak odpowiedzi")
        self.assertEqual(ping_host("-t"),"Nieprawidłowy adres")
