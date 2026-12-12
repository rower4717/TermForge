import unittest
from reconnect import delay,should_retry
class ReconnectTests(unittest.TestCase):
    def test_delay(self):
        self.assertEqual([delay(i) for i in range(6)],[5,10,20,30,30,30])
    def test_retry(self):
        self.assertTrue(should_retry(True,True,True,False,False))
    def test_stop(self):
        for args in [(False,True,True,False,False),(True,False,True,False,False),(True,True,False,False,False),(True,True,True,True,False),(True,True,True,False,True)]:
            self.assertFalse(should_retry(*args))
