import unittest
from paste_diagnostics import PasteTrace
class TraceTests(unittest.TestCase):
    def test_numeric_only(self):
        t=PasteTrace();t.begin(10,1000000)
        t.sent(1000000,3000000,{"ssh_send_ms":1,"worker_received_ms":0.1})
        t.receive(5,4000000,5000000);t.render(5000000,9000000)
        row=t.finish()
        self.assertEqual(row["rpc_ms"],2)
        self.assertEqual(row["parse_ms"],1)
        self.assertEqual(row["render_ms"],4)
        self.assertEqual(row["first_gui_data_ms"],3)
        self.assertNotIn("start",row)
    def test_old_worker(self):
        t=PasteTrace();t.begin(1);t.sent(1,2,None)
        self.assertIsNone(t.finish()["ssh_send_ms"])
