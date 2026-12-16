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

    def test_duration(self):
        now=[100.0]
        a=Activity(clock=lambda:now[0])
        self.assertEqual(a.duration(),"")
        a.submit("sleep 65\r",True)
        now[0]=165
        self.assertEqual(a.duration(),"Czas zadania: 00:01:05")
        a.submit("input\r",False)
        now[0]=170
        a.observe("root@host:~# ",b"\r\nroot@host:~# ")
        a.update(False,False)
        now[0]=200
        self.assertEqual(a.duration(),"Ostatnie zadanie: 00:01:10")
        a.update(True,False)
        self.assertEqual(a.duration(),"Ostatnie zadanie: 00:01:10")
        a.reset()
        self.assertEqual(a.duration(),"")
