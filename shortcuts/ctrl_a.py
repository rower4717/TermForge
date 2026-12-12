from .core import Shortcut
def run(context):
    context.select_all()
MODULE=Shortcut("ctrl_a","Ctrl+A",run)
