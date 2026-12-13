import unittest
from session_colors import host_color,host_key

class SessionColorTests(unittest.TestCase):
    def test_same_host(self):
        m={}
        self.assertEqual(host_color("192.168.1.1",m),host_color(" 192.168.1.1 ",m))
        self.assertNotEqual(host_color("192.168.1.2",m),m["192.168.1.1"])
    def test_ipv6(self):
        m={}
        self.assertEqual(host_color("[2001:db8::1]",m),host_color("2001:0db8:0:0:0:0:0:1",m))
    def test_distinct_and_persistent(self):
        m={}
        result=[host_color("192.168.1."+str(i),m) for i in range(1,51)]
        self.assertEqual(len(set(result)),50)
        self.assertEqual(host_color("192.168.1.1",dict(m)),result[0])
    def test_hostname(self):
        self.assertEqual(host_key("Server.Local."),"server.local")
