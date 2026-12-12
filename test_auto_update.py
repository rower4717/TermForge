import unittest
from unittest.mock import Mock
from auto_update import auto_update

class AutoUpdateTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.store.state.return_value = {"active":"0.2.0","previous":None}
        self.store.valid.return_value = True
        self.store.installed.return_value = ["0.2.0"]
        self.fetch = Mock(return_value=("0.3.0","url","hash"))
        self.test = Mock()
    def run_update(self):
        return auto_update(self.store, self.fetch, self.test)
    def test_success(self):
        self.assertIn("0.3.0", self.run_update())
        self.test.assert_called_once_with(self.store,"0.3.0")
        self.store.activate.assert_called_once_with("0.3.0")
    def test_failure_does_not_activate(self):
        self.test.side_effect = RuntimeError("failed")
        self.assertIn("failed", self.run_update())
        self.store.activate.assert_not_called()
    def test_rollback_not_overwritten(self):
        self.store.installed.return_value = ["0.3.0","0.2.0"]
        self.assertIsNone(self.run_update())
        self.store.install_remote.assert_not_called()
    def test_network_failure(self):
        self.fetch.side_effect = OSError("offline")
        self.assertIn("offline", self.run_update())
        self.store.activate.assert_not_called()
    def test_download_failure(self):
        self.store.install_remote.side_effect = ValueError("hash")
        self.run_update()
        self.test.assert_not_called()
        self.store.activate.assert_not_called()
    def test_no_active(self):
        self.store.valid.return_value = False
        self.assertIsNone(self.run_update())
        self.fetch.assert_not_called()
