import tkinter as tk
from tkinter import ttk

def dark_mode(mode):
    if mode=="Ciemny":return True
    if mode!="Systemowy":return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key,"AppsUseLightTheme")[0]==0
    except OSError:return False

def apply_theme(root,mode):
    dark=dark_mode(mode)
    bg,fg,field,button=("#202124","#eeeeee","#303134","#3c4043") if dark else ("#f0f0f0","#202124","#ffffff","#e5e5e5")
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure(".",background=bg,foreground=fg,fieldbackground=field)
    for name in ("TButton","TNotebook.Tab","TCombobox","TSpinbox","TEntry"):
        style.configure(name,background=button,foreground=fg,fieldbackground=field)
        style.map(name,background=[("active",button),("selected",field)],foreground=[("disabled","#888888"),("!disabled",fg)],fieldbackground=[("readonly",field)])
    style.configure("TNotebook",background=bg)
    style.configure("TCheckbutton",background=bg,foreground=fg)
    root.configure(background=bg)
    root.option_add("*Listbox.background",field)
    root.option_add("*Listbox.foreground",fg)
    def walk(w):
        if isinstance(w,tk.Listbox):w.configure(background=field,foreground=fg)
        for child in w.winfo_children():walk(child)
    walk(root)

class CloseNotebook(ttk.Notebook):
    def __init__(self,parent):
        super().__init__(parent)
        self.callbacks={}
        self.bind("<Button-1>",self.click,add="+")
    def closable(self,child,callback):
        self.callbacks[str(child)]=callback
        self.tab(child,text=self.tab(child,"text")+"   ×")
    def forget(self,child):
        self.callbacks.pop(str(child),None)
        super().forget(child)
    def click(self,event):
        try:
            index=self.index(f"@{event.x},{event.y}")
            child=self.tabs()[index]
            if child not in self.callbacks:return
            # Detect the rightmost portion of the tab using hit testing.
            right=event.x
            while right<self.winfo_width():
                try:
                    if self.index(f"@{right},{event.y}")!=index:break
                except tk.TclError:break
                right+=1
            if right-event.x<=24:
                self.callbacks[child]()
                return "break"
        except tk.TclError:pass
