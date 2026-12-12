"""Ctrl+V: send clipboard text through the terminal paste adapter."""
from .core import Context, Shortcut

def run(context: Context) -> None:
    text = context.clipboard_text()
    if text:
        context.paste_text(text)

MODULE = Shortcut("ctrl_v", "Ctrl+V", run)
