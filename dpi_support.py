"""Opt in to native Windows rendering before any Tk window exists."""
import sys
import ctypes

def enable_dpi():
    if sys.platform!="win32":
        return
    # System-DPI awareness is compatible with Tk 8.6. Per-monitor v2
    # needs additional handling of WM_DPICHANGED and widget scaling.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError,OSError):
        ctypes.windll.user32.SetProcessDPIAware()

def configure_scaling(root):
    if sys.platform!="win32":
        return
    try:
        user=ctypes.windll.user32
        user.GetDpiForWindow.argtypes=[ctypes.c_void_p]
        user.GetDpiForWindow.restype=ctypes.c_uint
        dpi=user.GetDpiForWindow(root.winfo_id())
        if dpi:
            root.tk.call("tk","scaling",dpi/72.0)
    except (AttributeError,OSError):
        pass
