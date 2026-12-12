"""Ctrl+C: copy a selection; otherwise interrupt the terminal command."""
from .core import Context, Shortcut

def run(context: Context) -> None:
    text = context.selected_text()
    if text is not None and text != "":
        context.copy_to_clipboard(text)
    else:
        context.send_interrupt()

MODULE = Shortcut("ctrl_c", "Ctrl+C", run)
