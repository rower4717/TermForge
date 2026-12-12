from .core import Shortcut
def run(context):
    context.find_text()
MODULE=Shortcut("ctrl_f","Ctrl+F",run)
