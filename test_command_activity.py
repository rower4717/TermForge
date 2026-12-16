import unittest
from command_activity import Activity
class ActivityTests(unittest.TestCase):
    def test_background(self):
        a=Activity()
        a.submit("sleep 10\r",True)
        self.assertEqual(a.update(False,False),"busy")
        a.observe("",b"\r\n")
        self.assertEqual(a.update(False,False),"busy")
        a.observe("root@host:~# ",b"\r\nroot@host:~# ")
        self.assertEqual(a.update(False,True),"busy")
        self.assertEqual(a.update(False,False),"done")
        self.assertEqual(a.update(True,False),"")
    def test_powershell(self):
        a=Activity(True)
        a.submit("Get-Date\r",True)
        a.observe("PS C:\\Users\\Test> ",b"\r\nPS C:\\Users\\Test> ")
        self.assertEqual(a.update(True,False),"")
    def test_unknown(self):
        a=Activity()
        a.submit("command\r",False)
        self.assertEqual(a.update(False,False),"")
