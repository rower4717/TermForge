"""Disposable test canvas, not an SSH implementation."""
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from frame_core import atomic_json

def main():
    v = os.environ.get("TERMFORGE_VERSION", "nieznana")
    data = Path(os.environ["TERMFORGE_DATA"])
    marker = Path(os.environ["TERMFORGE_READY"])
    root = tk.Tk()
    root.title("TermForge • Płótno testowe " + v)
    root.geometry("520x240")
    pane = ttk.Frame(root, padding=22)
    pane.pack(fill="both", expand=True)
    ttk.Label(pane, text="TermForge " + v, font=("Segoe UI", 24, "bold")).pack(anchor="w")
    ttk.Label(pane, text="Płótno testowe. SSH nie jest jeszcze zaimplementowane.").pack(anchor="w", pady=10)
    path = data / "demo.json"
    import json
    value = json.loads(path.read_text(encoding="utf-8")).get("note", "") if path.exists() else ""
    note = tk.StringVar(value=value)
    ttk.Entry(pane, textvariable=note).pack(fill="x")
    ttk.Button(pane, text="Zapisz wspólną notatkę", command=lambda: atomic_json(path, {"note": note.get()})).pack(anchor="w", pady=10)
    root.update_idletasks()
    root.after(200, lambda: marker.touch())
    root.mainloop()

if __name__ == "__main__":
    main()
