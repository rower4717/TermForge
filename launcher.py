"""Independent Windows frame. It never writes into an installed application."""
import ctypes
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from frame_core import Store, latest_release, version_key

FRAME_VERSION = "1.0.0"

class Frame:
    def __init__(self, root, store):
        self.root, self.store = root, store
        self.events = queue.Queue()
        self.busy = False
        self.proc = None
        self.release = None
        root.title("TermForge • Rama " + FRAME_VERSION)
        root.geometry("650x390")
        root.minsize(510, 330)
        pane = ttk.Frame(root, padding=22)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="TermForge", font=("Segoe UI", 25, "bold")).pack(anchor="w")
        ttk.Label(pane, text="Niezależna rama aplikacji • Zarządzanie wersjami").pack(anchor="w", pady=(0, 20))
        self.info = tk.StringVar()
        ttk.Label(pane, textvariable=self.info).pack(anchor="w", pady=(0, 10))
        self.choice = ttk.Combobox(pane, state="readonly")
        self.choice.pack(fill="x")
        row = ttk.Frame(pane)
        row.pack(fill="x", pady=12)
        self.activate_btn = ttk.Button(row, text="Ustaw aktywną", command=self.activate)
        self.rollback_btn = ttk.Button(row, text="Poprzednia wersja", command=self.rollback)
        self.start_btn = ttk.Button(row, text="Uruchom aplikację", command=self.launch)
        for b in (self.activate_btn, self.rollback_btn, self.start_btn):
            b.pack(side="left", padx=(0, 7))
        row2 = ttk.Frame(pane)
        row2.pack(fill="x")
        self.check_btn = ttk.Button(row2, text="Sprawdź aktualizacje", command=self.check)
        self.install_btn = ttk.Button(row2, text="Pobierz i ustaw", command=self.install)
        for b in (self.check_btn, self.install_btn):
            b.pack(side="left", padx=(0, 7))
        self.status = tk.StringVar(value="Gotowy")
        ttk.Label(pane, textvariable=self.status, wraplength=540).pack(anchor="w", pady=14)
        ttk.Label(pane, text="Dane wspólne: " + str(store.data), wraplength=540).pack(anchor="w", side="bottom")
        self.refresh()
        root.after(100, self.poll)
        root.after(350, self.check)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def refresh(self):
        try:
            s = self.store.state()
        except Exception as e:
            s = {"active": None, "previous": None}
            self.status.set(str(e))
        versions = self.store.installed()
        self.choice["values"] = versions
        if self.choice.get() not in versions:
            self.choice.set(s["active"] if s["active"] in versions else (versions[0] if versions else ""))
        self.info.set(f"Aktywna: {s['active'] or '—'}    |    Poprzednia: {s['previous'] or '—'}")
        enabled = not self.busy and not self.running()
        for b, allowed in ((self.activate_btn, enabled and bool(versions)),
                           (self.rollback_btn, enabled and self.store.valid(s["previous"])),
                           (self.start_btn, enabled and (self.store.valid(s["active"]) or self.store.valid(s["previous"]))),
                           (self.check_btn, not self.busy),
                           (self.install_btn, enabled and self.release is not None)):
            b.configure(state="normal" if allowed else "disabled")

    def work(self, msg, fn, done):
        if self.busy:
            return
        self.busy = True
        self.status.set(msg)
        self.refresh()
        def run():
            try:
                self.events.put((done, fn(), None))
            except Exception as e:
                self.events.put((done, None, str(e)))
        threading.Thread(target=run, daemon=True).start()

    def poll(self):
        try:
            while True:
                done, result, error = self.events.get_nowait()
                self.busy = False
                if error:
                    self.status.set("Błąd: " + error)
                else:
                    try:
                        done(result)
                    except Exception as e:
                        self.status.set("Błąd: " + str(e))
        except queue.Empty:
            pass
        self.refresh()
        self.root.after(200, self.poll)

    def check(self):
        def done(rel):
            active = self.store.state()["active"]
            self.release = rel if not active or version_key(rel[0]) > version_key(active) else None
            self.status.set("Dostępna wersja: " + rel[0] if self.release else "Brak nowszej wersji.")
        self.work("Sprawdzanie GitHub…", latest_release, done)

    def install(self):
        if self.running() or not self.release:
            return
        rel = self.release
        def job():
            v = self.store.install_remote(rel)
            self.store.activate(v)
            return v
        def done(v):
            self.release = None
            self.choice.set(v)
            self.status.set("Zainstalowano " + v + ". Poprzednia wersja została zachowana.")
        self.work("Pobieranie i sprawdzanie SHA-256…", job, done)

    def activate(self):
        if self.busy or self.running():
            return
        try:
            self.store.activate(self.choice.get())
            self.status.set("Zmieniono aktywną wersję.")
        except Exception as e:
            self.status.set(str(e))
        self.refresh()

    def rollback(self):
        if self.busy or self.running():
            return
        try:
            v = self.store.rollback()
            self.choice.set(v)
            self.status.set("Przywrócono " + v)
        except Exception as e:
            self.status.set(str(e))
        self.refresh()

    def launch(self):
        if self.running():
            return
        def done(result):
            self.proc, warning = result
            self.status.set(warning or "Aplikacja uruchomiona.")
        self.work("Uruchamianie i kontrola gotowości…", self.store.start_active, done)

    def close(self):
        if self.busy or self.running():
            messagebox.showinfo("TermForge", "Najpierw zakończ operację lub zamknij aplikację.")
        else:
            self.root.destroy()

def main():
    mutex = None
    if sys.platform == "win32":
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        k.CreateMutexW.restype = ctypes.c_void_p
        mutex = k.CreateMutexW(None, False, "Local\\TermForgeFrame-1")
        if not mutex:
            raise OSError("Nie można utworzyć blokady ramy")
        if ctypes.get_last_error() == 183:
            ctypes.windll.user32.MessageBoxW(None, "Rama TermForge już działa.", "TermForge", 0)
            return
    root = tk.Tk()
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TermForge"
    try:
        Frame(root, Store(base))
    except Exception as e:
        messagebox.showerror("TermForge", str(e))
        root.destroy()
        return
    root.mainloop()

if __name__ == "__main__":
    main()
