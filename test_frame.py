import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from frame_core import Store, digest, ENTRY

class FakeProcess:
    returncode = 1
    def __init__(self, ready, env):
        self.ready = ready
        if ready:
            Path(env["TERMFORGE_READY"]).touch()
    def poll(self):
        return None if self.ready else 1

class FrameTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = Store(self.root / "state")
    def tearDown(self):
        self.tmp.cleanup()
    def package(self, v, extra=None):
        p = self.root / (v + ".zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("manifest.json", json.dumps({"version":v, "entry":ENTRY, "protocol":1}))
            z.writestr(ENTRY, b"demo-" + v.encode())
            if extra:
                z.writestr(extra, "bad")
        return p
    def install(self, v):
        p = self.package(v)
        self.store.install(p, digest(p), v)
    def test_switch_and_shared_data(self):
        self.install("0.1.0")
        self.store.activate("0.1.0")
        note = self.store.data / "note"
        note.write_text("test")
        self.install("0.1.1")
        self.store.activate("0.1.1")
        self.assertEqual(self.store.rollback(), "0.1.0")
        self.assertEqual(self.store.rollback(), "0.1.1")
        self.assertEqual(note.read_text(), "test")
        self.assertEqual(self.store.installed(), ["0.1.1", "0.1.0"])
    def test_wrong_hash(self):
        p = self.package("0.1.0")
        with self.assertRaises(ValueError):
            self.store.install(p, "0"*64, "0.1.0")
        self.assertEqual(self.store.installed(), [])
    def test_zip_traversal(self):
        p = self.package("0.1.0", "../escape")
        with self.assertRaises(ValueError):
            self.store.install(p, digest(p), "0.1.0")
        self.assertFalse((self.store.versions / "escape").exists())
        self.assertEqual(self.store.installed(), [])
    def test_automatic_rollback(self):
        for v in ("0.1.0","0.1.1"):
            self.install(v)
            self.store.activate(v)
        def spawn(args, cwd, env):
            return FakeProcess(env["TERMFORGE_VERSION"] == "0.1.0", env)
        proc, warning = self.store.start_active(spawn=spawn, timeout=1)
        self.assertIsNotNone(warning)
        self.assertEqual(self.store.state()["active"], "0.1.0")
        self.assertIsNone(self.store.state()["previous"])
        self.assertEqual(list(self.store.run.iterdir()), [])
    def test_failed_install_keeps_active(self):
        self.install("0.1.0")
        self.store.activate("0.1.0")
        p = self.package("0.1.1", "C:/bad")
        with self.assertRaises(ValueError):
            self.store.install(p, digest(p), "0.1.1")
        self.assertEqual(self.store.state()["active"], "0.1.0")
    def test_first_start_failure(self):
        self.install("0.1.0")
        self.store.activate("0.1.0")
        with self.assertRaises(RuntimeError):
            self.store.start_active(spawn=lambda args,cwd,env: FakeProcess(False,env),timeout=1)
        self.assertEqual(self.store.state()["active"], "0.1.0")

if __name__ == "__main__":
    unittest.main()
