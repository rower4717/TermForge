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

def apply_titlebar(root,dark):
    """Use native Windows caption colors without replacing window chrome."""
    import sys
    if sys.platform!="win32":return
    try:
        import ctypes
        from ctypes import wintypes
        user32=ctypes.windll.user32
        user32.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
        user32.GetAncestor.restype=wintypes.HWND
        hwnd=user32.GetAncestor(root.winfo_id(),2)
        if not hwnd:return
        set_attr=ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attr.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        set_attr.restype=ctypes.c_long
        value=ctypes.c_int(int(dark))
        if set_attr(hwnd,20,ctypes.byref(value),ctypes.sizeof(value))!=0:
            set_attr(hwnd,19,ctypes.byref(value),ctypes.sizeof(value))
        # Windows 11 supports explicit caption and text colors.
        caption=ctypes.c_uint32(0x00242120 if dark else 0xffffffff)
        text=ctypes.c_uint32(0x00eeeeee if dark else 0xffffffff)
        set_attr(hwnd,35,ctypes.byref(caption),ctypes.sizeof(caption))
        set_attr(hwnd,36,ctypes.byref(text),ctypes.sizeof(text))
        user32.RedrawWindow.argtypes=[wintypes.HWND,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]
        user32.RedrawWindow(hwnd,None,None,0x0401)
    except (OSError,AttributeError,tk.TclError):pass

def apply_theme(root,mode):
    dark=dark_mode(mode)
    bg,fg,field,button=("#202124","#eeeeee","#303134","#3c4043") if dark else ("#f0f0f0","#202124","#ffffff","#e5e5e5")
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure(".",background=bg,foreground=fg,fieldbackground=field)
    for name in ("TButton","TNotebook.Tab","TCombobox","TSpinbox","TEntry"):
        style.configure(name,background=button,foreground=fg,fieldbackground=field)
        style.map(name,background=[("active",button),("selected",field)],foreground=[("disabled","#888888"),("!disabled",fg)],fieldbackground=[("readonly",field)])
    style.configure("Treeview",background=field,fieldbackground=field,foreground=fg)
    style.map("Treeview",background=[("selected","#365e80")],foreground=[("selected","#ffffff")])
    style.configure("Treeview.Heading",background=button,foreground=fg)
    style.map("Treeview.Heading",background=[("active",button)],foreground=[("!disabled",fg)])
    style.configure("TNotebook",background=bg)
    style.configure("TCheckbutton",background=bg,foreground=fg)
    root.configure(background=bg)
    root.option_add("*Listbox.background",field)
    root.option_add("*Listbox.foreground",fg)
    def walk(w):
        if isinstance(w,CloseNotebook):w.refresh_theme()
        if isinstance(w,tk.Listbox):w.configure(background=field,foreground=fg)
        for child in w.winfo_children():walk(child)
    walk(root)
    apply_titlebar(root,dark)
    root.after_idle(lambda:apply_titlebar(root,dark) if root.winfo_exists() else None)

class CloseNotebook(ttk.Frame):
    """Notebook with individually colored full tab headers and scrollable strip."""
    def __init__(self,parent):
        super().__init__(parent)
        self.pages={}
        self.current=""
        self.strip=tk.Canvas(self,height=32,highlightthickness=0,borderwidth=0)
        self.strip.pack(side="top",fill="x")
        self.headers=tk.Frame(self.strip,borderwidth=0)
        self.window=self.strip.create_window(0,0,anchor="nw",window=self.headers)
        self.scroll=ttk.Scrollbar(self,orient="horizontal",command=self.strip.xview)
        self.strip.configure(xscrollcommand=self.scroll.set)
        self.headers.bind("<Configure>",self._layout)
        self.strip.bind("<Configure>",self._layout)
        self.strip.bind("<MouseWheel>",self._wheel)
        self.refresh_theme()
    def _wheel(self,event):
        self.strip.xview_scroll(-1 if event.delta>0 else 1,"units")
        return "break"
    def _layout(self,event=None):
        self.strip.configure(scrollregion=self.strip.bbox("all"),height=max(30,self.headers.winfo_reqheight()))
        if self.headers.winfo_reqwidth()>self.strip.winfo_width():
            if not self.scroll.winfo_manager():self.scroll.pack(side="top",fill="x",after=self.strip)
        elif self.scroll.winfo_manager():
            self.scroll.pack_forget()
            self.strip.xview_moveto(0)
    def add(self,child,*,text):
        key=str(child)
        if key in self.pages:raise ValueError("Duplicate tab")
        frame=tk.Frame(self.headers,borderwidth=0,highlightthickness=2)
        frame.pack(side="left",padx=(0,2),fill="y")
        title=tk.Label(frame,text=text,padx=10,pady=5,borderwidth=0)
        title.pack(side="left",fill="both",expand=True)
        page=dict(child=child,frame=frame,title=title,text=text,color=None,close=None,button=None)
        self.pages[key]=page
        for widget in (frame,title):
            widget.bind("<Button-1>",lambda e,k=key:self.select(k))
            widget.bind("<MouseWheel>",self._wheel)
        self._paint(key)
        if not self.current:self.select(key)
    def closable(self,child,callback):
        key=str(child);page=self.pages[key]
        page["close"]=callback
        button=tk.Label(page["frame"],text="×",padx=7,pady=5,borderwidth=0,cursor="hand2")
        button.pack(side="right",fill="y")
        button.bind("<Button-1>",lambda e:callback())
        button.bind("<MouseWheel>",self._wheel)
        page["button"]=button
        self._paint(key)
    def set_color(self,child,color):
        key=str(child)
        self.pages[key]["color"]=color
        self._paint(key)
    def _paint(self,key):
        page=self.pages[key]
        style=ttk.Style(self)
        bg=page["color"] or style.lookup("TButton","background") or "#e5e5e5"
        fg=style.lookup(".","foreground") or "#202124"
        if page["color"]:
            from session_colors import contrast_text
            fg=contrast_text(bg)
        border=fg if key==self.current else bg
        page["frame"].configure(background=bg,highlightbackground=border,highlightcolor=border)
        for widget in (page["title"],page["button"]):
            if widget is not None:widget.configure(background=bg,foreground=fg)
    def refresh_theme(self):
        bg=ttk.Style(self).lookup(".","background") or "#f0f0f0"
        self.strip.configure(background=bg)
        self.headers.configure(background=bg)
        for key in self.pages:self._paint(key)
    def tabs(self):return tuple(self.pages)
    def tab(self,child,option):
        page=self.pages[str(child)]
        if option=="text":return page["text"]+("   ×" if page["close"] else "")
        raise ValueError(option)
    def select(self,child=None):
        if child is None:return self.current
        key=str(child)
        if key==self.current:return
        old=self.current
        if old in self.pages:self.pages[old]["child"].pack_forget()
        self.current=key
        self.pages[key]["child"].pack(side="top",fill="both",expand=True)
        if old in self.pages:self._paint(old)
        self._paint(key)
        self.update_idletasks()
        frame=self.pages[key]["frame"]
        total=max(1,self.headers.winfo_width())
        left=self.strip.canvasx(0)
        right=left+self.strip.winfo_width()
        if frame.winfo_x()<left:self.strip.xview_moveto(frame.winfo_x()/total)
        elif frame.winfo_x()+frame.winfo_width()>right:
            self.strip.xview_moveto(max(0,(frame.winfo_x()+frame.winfo_width()-self.strip.winfo_width())/total))
        self.event_generate("<<NotebookTabChanged>>")
    def forget(self,child):
        key=str(child)
        keys=list(self.pages)
        idx=keys.index(key)
        page=self.pages.pop(key)
        page["child"].pack_forget()
        page["frame"].destroy()
        if self.current==key:
            self.current=""
            remaining=list(self.pages)
            if remaining:self.select(remaining[min(idx,len(remaining)-1)])
