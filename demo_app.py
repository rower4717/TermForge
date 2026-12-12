"""Single-window test canvas. SSH is not implemented yet."""
import os
import sys
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from frame_core import atomic_json, Store
from version_panel import VersionPanel
from shortcuts.defaults import build_registry

def self_test():
    # Test the actual packaged Tk runtime and both built-in shortcut modules.
    root = tk.Tk()
    root.withdraw()
    try:
        area = tk.Text(root)
        area.insert("1.0", "test")
        assert area.get("1.0", "end-1c") == "test"
        registry = build_registry()
        class Probe:
            copied = None
            pasted = None
            interrupted = False
            def selected_text(self): return "test"
            def copy_to_clipboard(self, text): self.copied = text
            def clipboard_text(self): return "ąę"
            def paste_text(self, text): self.pasted = text
            def send_interrupt(self): self.interrupted = True
        probe = Probe()
        assert registry.dispatch("Ctrl+C", probe) and probe.copied == "test"
        assert registry.dispatch("Ctrl+V", probe) and probe.pasted == "ąę"
        probe.selected_text = lambda: None
        assert registry.dispatch("Ctrl+C", probe) and probe.interrupted
        root.update_idletasks()
    finally:
        root.destroy()
    return 0

def main():
    if "--self-test" in sys.argv:
        return self_test()
    root = tk.Tk()
    if not all(os.environ.get(k) for k in ("TERMFORGE_DATA", "TERMFORGE_READY", "TERMFORGE_VERSION")):
        root.withdraw()
        messagebox.showerror("TermForge", "Uruchom TermForge.exe zamiast wewnętrznego pliku aplikacji.")
        root.destroy()
        return 1
    v = os.environ["TERMFORGE_VERSION"]
    data = Path(os.environ["TERMFORGE_DATA"])
    marker = Path(os.environ["TERMFORGE_READY"])
    store = Store(data.parent)
    root.title("TermForge " + v)
    root.geometry("900x580")
    root.minsize(650, 400)
    result = 0
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True)
    pane = ttk.Frame(tabs, padding=12)
    tabs.add(pane, text="Terminal")
    ttk.Label(pane, text="TermForge — pole testowe, jeszcze bez SSH").pack(anchor="w")
    area = tk.Text(pane, background="#15191e", foreground="#e7edf3", insertbackground="white", undo=True, font=("Consolas", 12))
    area.pack(fill="both", expand=True, pady=10)
    path = data / "demo.json"
    if path.exists():
        area.insert("1.0", json.loads(path.read_text(encoding="utf-8")).get("note", ""))
    def save():
        atomic_json(path, {"note": area.get("1.0", "end-1c")})
    ttk.Button(pane, text="Zapisz wspólną notatkę", command=save).pack(anchor="w")
    status = tk.StringVar(value="Tryb testowy")
    ttk.Label(pane, textvariable=status).pack(anchor="w")
    class Context:
        def selected_text(self):
            try:
                return area.get("sel.first", "sel.last")
            except tk.TclError:
                return None
        def copy_to_clipboard(self, text):
            root.clipboard_clear()
            root.clipboard_append(text)
        def clipboard_text(self):
            try:
                return root.clipboard_get()
            except tk.TclError:
                return None
        def send_interrupt(self):
            status.set("Ctrl+C bez zaznaczenia: test przerwania (bez SSH)")
        def paste_text(self, text):
            if area.tag_ranges("sel"):
                area.delete("sel.first", "sel.last")
            area.insert("insert", text)
    registry = build_registry()
    context = Context()
    def handle(key):
        try:
            return "break" if registry.dispatch(key, context) else None
        except Exception as e:
            status.set(str(e))
            return "break"
    for letter in ("c", "v"):
        for symbol in (letter, letter.upper()):
            area.bind("<Control-KeyPress-" + symbol + ">", lambda event, k=letter: handle("Ctrl+" + k.upper()))
    def restart():
        nonlocal result
        save()
        result = 42
        root.quit()
    panel = VersionPanel(tabs, store, restart)
    tabs.add(panel, text="Ustawienia / Aktualizacje")
    def close():
        if not panel.busy:
            root.quit()
    root.protocol("WM_DELETE_WINDOW", close)
    def recover():
        nonlocal result
        if not panel.busy:
            result = 43
            root.quit()
    ttk.Button(panel, text="Tryb odzyskiwania", command=recover).pack(anchor="w")
    root.update_idletasks()
    root.after(200, marker.touch)
    def show_notice():
        notice = store.run / "notice.json"
        if notice.exists():
            try:
                status.set(json.loads(notice.read_text(encoding="utf-8"))["message"])
                notice.unlink()
            except (OSError, ValueError, KeyError):
                pass
    root.after(1000, show_notice)
    root.after(800, panel.check)
    root.mainloop()
    root.destroy()
    return result

if __name__ == "__main__":
    raise SystemExit(main())
