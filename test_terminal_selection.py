import unittest
from terminal_selection import spans,copy_selection
class SelectionTests(unittest.TestCase):
    def test_all(self):
        self.assertEqual(spans([5,0,3,0,0],(1,0),(5,80)),[(1,0,5),(3,0,3)])
    def test_drag(self):
        self.assertEqual(spans([5,3],(2,2),(1,3)),[(1,3,5),(2,0,2)])
    def test_empty(self):
        self.assertEqual(spans([5,0],(1,10),(2,80)),[])
    def test_copy(self):
        data=["hello","","  x"]
        self.assertEqual(copy_selection([(1,0,5),(3,0,3)],lambda r,s,e:data[r-1][s:e]),"hello\n\n  x")
