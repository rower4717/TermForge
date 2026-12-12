import unittest
from diagnostics import counts
class DiagnosticsTests(unittest.TestCase):
    def test_counts_only(self):
        self.assertEqual(counts("secret\r\nx\r"),dict(bytes=10,cr=2,lf=1,crlf=1,ends_cr=True,ends_lf=False))
