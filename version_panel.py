"""Version management inside the canvas, no separate launcher window."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from frame_core import latest_release, version_key
from auto_update import smoke_test

class VersionPanel(ttk.Frame):
    def __init__(self, parent, store, restart, progress_callback=None):
        super().__init__(parent, padding=18)
        self.store, self.restart = store, restart
        self.progress_callback = progress_callback or (lambda stage,done,total: None)
        self.progress_events = queue.Queue()
        self.allow_update=lambda version:True
        self.release = None
        self.busy = False
        self.events = queue.Queue()
        self.status = tk.StringVar()
        self.info = tk.StringVar()
        ttk.Label(self, textvariable=self.info).pack(anchor="w")
        self.choice = ttk.Combobox(self, state="readonly")
        self.choice.pack(fill="x", pady=10)
        self.buttons = []
        for label, callback in (("Sprawdź aktualizacje", self.check),
                                ("Pobierz i uruchom nową wersję", self.install),
                                ("Przełącz na wybraną wersję", self.switch),
                                ("Wróć do poprzedniej wersji", self.rollback)):
            b = ttk.Button(self, text=label, command=callback)
            b.pack(anchor="w", pady=3)
            self.buttons.append(b)
        ttk.Label(self, textvariable=self.status, wraplength=600).pack(anchor="w", pady=15)
        self.bar = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.bar.pack(fill="x", pady=5)
        self.refresh()
        self.after(100, self.poll)
    def refresh(self):
        s = self.store.state()
        self.info.set(f"Aktywna: {s['active']} | Poprzednia: {s['previous'] or '—'}")
        versions = self.store.installed()
        self.choice["values"] = versions
        if self.choice.get() not in versions:
            self.choice.set(s["active"] or "")
        allowed = [True, self.release is not None, bool(versions), self.store.valid(s["previous"])]
        for b, a in zip(self.buttons, allowed):
            b.configure(state="normal" if a and not self.busy else "disabled")
    def work(self, fn, done):
        if self.busy:
            return
        self.busy = True
        self.show_progress("Trwa operacja…",0,0)
        self.refresh()
        def run():
            try:
                self.events.put((done, fn(), None))
            except Exception as e:
                self.events.put((done, None, str(e)))
        threading.Thread(target=run, daemon=True).start()
    def show_progress(self, stage, done, total):
        self.bar.stop()
        if total > 0:
            self.bar.configure(mode="determinate",value=min(100,100*done/total))
            stage += f" — {min(100,100*done/total):.0f}% ({done/1048576:.1f}/{total/1048576:.1f} MB)"
        else:
            self.bar.configure(mode="indeterminate")
            self.bar.start(12)
        self.status.set(stage)
        self.progress_callback(stage,done,total)
    def poll(self):
        latest=None
        while True:
            try: latest=self.progress_events.get_nowait()
            except queue.Empty: break
        if latest: self.show_progress(*latest)
        try:
            done, result, error = self.events.get_nowait()
        except queue.Empty:
            self.after(100, self.poll)
            return
        self.busy = False
        self.bar.stop()
        self.bar.configure(mode="determinate",value=0 if error else 100)
        self.progress_callback("Błąd aktualizacji" if error else "Operacja zakończona",0 if error else 1,1)
        try:
            if error:
                self.status.set(error)
            else:
                done(result)
        except Exception as e:
            self.status.set(str(e))
        if self.winfo_exists():
            self.refresh()
            self.after(100, self.poll)
    def check(self):
        def done(rel):
            self.release = rel if version_key(rel[0]) > version_key(self.store.state()["active"]) else None
            self.status.set("Dostępna: " + rel[0] if self.release else "Brak nowszej wersji.")
        self.work(latest_release, done)
    def install(self):
        if self.release and messagebox.askyesno("TermForge", "Pobrać aktualizację i ponownie uruchomić program?"):
            def job():
                version = self.store.install_remote(self.release, progress=lambda *args: self.progress_events.put(args))
                self.progress_events.put(("Test nowej wersji",0,0))
                smoke_test(self.store, version)
                return version
            self.work(job, self.activate)
    def activate(self, version):
        if not self.allow_update(version):return
        self.show_progress("Uruchamianie nowej wersji",1,1)
        self.update_idletasks()
        self.store.activate(version)
        self.restart()
    def switch(self):
        if not self.busy and messagebox.askyesno("TermForge", "Przełączyć wersję i uruchomić ponownie?"):
            self.activate(self.choice.get())
    def rollback(self):
        if not self.busy and messagebox.askyesno("TermForge", "Przywrócić poprzednią wersję?"):
            previous=self.store.state()["previous"]
            if self.allow_update(previous):
                self.store.rollback()
                self.restart()
