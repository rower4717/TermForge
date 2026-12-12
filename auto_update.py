"""Automatic update policy, independent of the canvas UI."""
import os
import subprocess
from frame_core import latest_release, version_key, ENTRY, atomic_json

def smoke_test(store, version):
    exe = store.versions / version / ENTRY
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.run([str(exe.resolve()), "--self-test"], cwd=str(exe.parent),
                   env=env, timeout=30, check=True)

def auto_update(store, fetch=latest_release, test=smoke_test):
    """Keep the current version until the candidate passes its isolated test."""
    current = store.state()["active"]
    if not store.valid(current):
        return None
    candidate = None
    try:
        release = fetch()
        candidate = release[0]
        installed = store.installed()
        # A manual rollback must not immediately reinstall an already tried version.
        if any(version_key(v) >= version_key(candidate) for v in installed):
            return None
        store.install_remote(release)
        test(store, candidate)
        store.activate(candidate)
        return "Zaktualizowano automatycznie do " + candidate
    except Exception as exc:
        return "Aktualizacja pominięta: " + str(exc)

def record_notice(store, message):
    if message:
        atomic_json(store.run / "notice.json", {"message": message})
