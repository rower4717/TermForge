import unittest,os,time,queue
from tempfile import TemporaryDirectory
from local_shell import LocalConnection,shell_path
@unittest.skipUnless(os.name=="nt","Windows ConPTY")
class LocalShellTests(unittest.TestCase):
    def test_powershell(self):
        self.assertTrue(shell_path("powershell"))
        with TemporaryDirectory() as d:
            c=LocalConnection(d,"powershell")
            try:
                c.start_poll(None)
                c.send(b"Write-Output (123456+654321)\r")
                data=b""
                end=time.monotonic()+15
                while time.monotonic()<end:
                    try:k,v=c.events.get(timeout=.5)
                    except queue.Empty:continue
                    if k=="data":data+=v
                    if b"777777" in data:break
                    if k=="closed":break
                self.assertIn(b"777777",data)
            finally:c.close()
