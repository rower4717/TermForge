"""Independent recovery screen, used only when no canvas is running."""
import tkinter as tk
from tkinter import ttk
import queue
import threading
from frame_core import latest_release

class Recovery:
    def __init__(self, root, store, error):
        self.root, self.store = root, store
        self.launch = False
        self.busy = False
        self.events = queue.Queue()
        root.title("TermForge")
        root.geometry("650x340")
        p = ttk.Frame(root, padding=24)
        p.pack(fill="both", expand=True)
        ttk.Label(p, text="TermForge", font=("Segoe UI", 26, "bold")).pack(anchor="w")
        self.status = tk.StringVar(value=error or "Pierwsze uruchomienie — pobierz aplikację.")
        ttk.Label(p, textvariable=self.status, wraplength=560).pack(anchor="w", pady=15)
        self.choice = ttk.Combobox(p, state="readonly", values=store.installed())
        self.choice.pack(fill="x")
        versions = store.installed()
        if versions:
            self.choice.set(versions[0])
        self.buttons = []
        for label, fn in (("Pobierz najnowszą wersję i uruchom", self.download),
                          ("Uruchom wybraną wersję", self.selected)):
            b = ttk.Button(p, text=label, command=fn)
            b.pack(fill="x", pady=5)
            self.buttons.append(b)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)
    def close(self):
        if not self.busy:
            self.root.destroy()
    def finish(self, v):
        self.store.activate(v)
        self.launch = True
        self.root.destroy()
    def selected(self):
        try:
            self.finish(self.choice.get())
        except Exception as e:
            self.status.set(str(e))
    def download(self):
        self.busy = True
        for b in self.buttons:
            b.configure(state="disabled")
        self.status.set("Pobieranie i sprawdzanie pakietu…")
        def work():
            try:
                self.events.put((self.store.install_remote(latest_release()), None))
            except Exception as e:
                self.events.put((None, str(e)))
        threading.Thread(target=work, daemon=True).start()
    def poll(self):
        try:
            v, error = self.events.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll)
            return
        self.busy = False
        if not error:
            try:
                self.finish(v)
                return
            except Exception as e:
                error = str(e)
        self.status.set(error)
        for b in self.buttons:
            b.configure(state="normal")
        self.root.after(100, self.poll)
