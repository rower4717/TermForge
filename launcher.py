"""Stable supervisor. Only the canvas or recovery window is visible."""
import ctypes
import os
from pathlib import Path
import sys
import subprocess
import tkinter as tk
from tkinter import messagebox
from frame_core import Store, latest_release, atomic_json
from recovery import Recovery
from app_icon import set_icon, app_id

from auto_update import auto_update, record_notice

FRAME_VERSION = "1.2.1"

def main():
    app_id()
    if sys.platform == "win32":
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        k.CreateMutexW.restype = ctypes.c_void_p
        mutex = k.CreateMutexW(None, False, "Local\\TermForgeFrame-1")
        if not mutex:
            raise OSError("Nie można utworzyć blokady")
        if ctypes.get_last_error() == 183:
            return
    store = Store(Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TermForge")
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    error = None
    try:
        record_notice(store, auto_update(store))
    except Exception as exc:
        # Update errors cannot prevent normal startup.
        try:
            record_notice(store, str(exc))
        except OSError:
            pass
    while True:
        try:
            if error is not None or not store.valid(store.state()["active"]):
                root = tk.Tk()
                set_icon(root)
                recovery = Recovery(root, store, error)
                root.mainloop()
                if not recovery.launch:
                    return
            proc, warning = store.start_active()
            if warning:
                atomic_json(store.run / "notice.json", {"message": warning})
            code = proc.wait()
            if code == 0:
                return
            if code == 42:
                error = None
                continue
            if code == 43:
                error = "Wybrano tryb odzyskiwania."
                continue
            error = f"Aplikacja zakończyła się błędem ({code})."
        except Exception as exc:
            error = str(exc)

if __name__ == "__main__":
    main()
