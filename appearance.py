import tkinter as tk
from tkinter import ttk
from rounded_controls import rounded,install_buttons
from PIL import ImageTk

def dark_mode(mode):
    if mode=="Ciemny":return True
    if mode!="Systemowy":return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key,"AppsUseLightTheme")[0]==0
    except OSError:return False

def apply_titlebar(root,dark):
    """Apply DWM attributes to Tk's actual decorated wrapper HWND."""
    import sys
    if sys.platform!="win32":return
    try:
        import ctypes
        from ctypes import wintypes
        user32=ctypes.windll.user32
        user32.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
        user32.GetAncestor.restype=wintypes.HWND
        user32.GetParent.argtypes=[wintypes.HWND]
        user32.GetParent.restype=wintypes.HWND
        inner=root.winfo_id()
        wrapper=int(str(root.tk.call("wm","frame",root._w)),0)
        hwnd=user32.GetAncestor(wrapper or inner,2) or user32.GetParent(inner) or wrapper
        if not hwnd:return
        set_attr=ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attr.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        set_attr.restype=ctypes.c_long
        def put(attr,value):
            v=ctypes.c_uint32(value)
            return set_attr(hwnd,attr,ctypes.byref(v),ctypes.sizeof(v))
        result=put(20,int(dark))
        if result!=0:result=put(19,int(dark))
        caption=put(35,0x00242120 if dark else 0xffffffff)
        text=put(36,0x00eeeeee if dark else 0xffffffff)
        put(34,0x00242120 if dark else 0xffffffff)
        # Recalculate non-client area, without moving, resizing or activating.
        user32.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
        user32.SetWindowPos.restype=wintypes.BOOL
        user32.SetWindowPos(hwnd,None,0,0,0,0,0x0237)
        user32.RedrawWindow.argtypes=[wintypes.HWND,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]
        user32.RedrawWindow(hwnd,None,None,0x0501)
        root._titlebar_result=(result,caption,text)
    except (OSError,AttributeError,tk.TclError,ValueError,TypeError):
        return

def schedule_titlebar(root,dark):
    root._titlebar_dark=dark
    def refresh():
        if root.winfo_exists() and root.winfo_ismapped():
            apply_titlebar(root,root._titlebar_dark)
    if not getattr(root,"_titlebar_bound",False):
        def mapped(event):
            if event.widget is root:
                root.after_idle(refresh)
                root.after(250,refresh)
        root.bind("<Map>",mapped,add="+")
        root._titlebar_bound=True
    refresh()
    root.after_idle(refresh)
    root.after(250,refresh)
    root.after(1000,refresh)

def apply_theme(root,mode):
    dark=dark_mode(mode)
    bg,fg,field,button=("#202124","#eeeeee","#303134","#3c4043") if dark else ("#f0f0f0","#202124","#ffffff","#e5e5e5")
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure(".",background=bg,foreground=fg,fieldbackground=field)
    for name in ("TButton","TNotebook.Tab","TCombobox","TSpinbox","TEntry"):
        style.configure(name,background=button,foreground=fg,fieldbackground=field)
        style.map(name,background=[("active",button),("selected",field)],foreground=[("disabled","#888888"),("!disabled",fg)],fieldbackground=[("readonly",field)])
    install_buttons(root,style,dark)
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
    schedule_titlebar(root,dark)

class CloseNotebook(ttk.Frame):
    """Notebook with individually colored full tab headers and scrollable strip."""
    def __init__(self,parent):
        super().__init__(parent)
        self.pages={}
        self.current=""
        self.toolbar=ttk.Frame(self)
        self.toolbar.pack(side="top",fill="x")
        self.settings_key=None
        self.settings_button=None
        self.strip=tk.Canvas(self.toolbar,height=32,highlightthickness=0,borderwidth=0)
        self.strip.pack(side="left",fill="both",expand=True)
        self.headers=tk.Frame(self.strip,borderwidth=0)
        self.window=self.strip.create_window(0,0,anchor="nw",window=self.headers)
        self.scroll=ttk.Scrollbar(self,orient="horizontal",command=self.strip.xview)
        self.strip.configure(xscrollcommand=self.scroll.set)
        self.headers.bind("<Configure>",self._layout)
        self.strip.bind("<Configure>",self._layout)
        self.strip.bind("<MouseWheel>",self._wheel)
        self.refresh_theme()
    def add_settings(self,child):
        key=str(child)
        if self.settings_key is not None or key in self.pages:raise ValueError("Duplicate settings page")
        self.settings_key=key
        self.pages[key]=dict(child=child,text="Ustawienia",close=None,frame=None)
        self.settings_button=ttk.Button(self.toolbar,text="⚙",width=2,style="SettingsGear.TButton",command=lambda:self.select(key),takefocus=True)
        self.settings_button.pack(side="right",padx=(5,6),before=self.strip)
        self._paint_gear()
    def _paint_gear(self):
        if self.settings_button is None:return
        style=ttk.Style(self)
        bg=style.lookup(".","background") or "#f0f0f0"
        dark=bg=="#202124"
        active=self.current==self.settings_key
        fg=("#eeeeee" if active else "#aab4c2") if dark else ("#174d78" if active else "#59636f")
        style.layout("SettingsGear.TButton",[("Button.label",{"sticky":"nsew"})])
        style.configure("SettingsGear.TButton",font=("Segoe UI Symbol",12),padding=0,foreground=fg,background=bg,anchor="center",borderwidth=0)
        style.map("SettingsGear.TButton",background=[("!disabled",bg)],foreground=[("active","#ffffff" if dark else "#174d78"),("focus","#8ed0ff" if dark else "#145a8d"),("!disabled",fg)])
    def _wheel(self,event):
        self.strip.xview_scroll(-1 if event.delta>0 else 1,"units")
        return "break"
    def _layout(self,event=None):
        height=max(30,self.headers.winfo_reqheight(),self.settings_button.winfo_reqheight() if self.settings_button else 0)
        if int(self.strip.cget("height"))!=height:self.strip.configure(height=height)
        if int(float(self.strip.itemcget(self.window,"height")))!=self.strip.winfo_height():
            self.strip.itemconfigure(self.window,height=self.strip.winfo_height())
        self.strip.configure(scrollregion=self.strip.bbox("all"))
        if self.headers.winfo_reqwidth()>self.strip.winfo_width():
            if not self.scroll.winfo_manager():self.scroll.pack(side="top",fill="x",before=self.toolbar)
        elif self.scroll.winfo_manager():
            self.scroll.pack_forget()
            self.strip.xview_moveto(0)
    def add(self,child,*,text):
        key=str(child)
        if key in self.pages:raise ValueError("Duplicate tab")
        frame=tk.Canvas(self.headers,borderwidth=0,highlightthickness=0,height=30,width=60)
        frame.pack(side="left",padx=(0,3),pady=(2,2),fill="y")
        art=frame.create_image(0,0,anchor="nw")
        title=tk.Label(frame,text=text,padx=8,pady=4,borderwidth=0)
        title_window=frame.create_window(5,0,anchor="nw",window=title)
        page=dict(child=child,frame=frame,title=title,text=text,color=None,close=None,button=None,art=art,title_window=title_window,activity="")
        frame.bind("<Configure>",lambda e,k=key:self._draw_tab(k),add="+")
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
        page["button_window"]=page["frame"].create_window(0,0,anchor="nw",window=button)
        button.bind("<Button-1>",lambda e:callback())
        button.bind("<MouseWheel>",self._wheel)
        page["button"]=button
        self._paint(key)
    def set_activity(self,child,state):
        page=self.pages.get(str(child))
        if page is None or page.get("activity")==state:return
        page["activity"]=state
        self._paint(str(child))
    def set_color(self,child,color):
        key=str(child)
        self.pages[key]["color"]=color
        self._paint(key)
    def _paint(self,key):
        if key==self.settings_key:
            self._paint_gear()
            return
        page=self.pages[key]
        style=ttk.Style(self)
        active=key==self.current
        surface=style.lookup(".","background") or "#f0f0f0"
        dark=surface=="#202124"
        bg=page["color"] or style.lookup("TButton","background") or "#e5e5e5"
        fg=style.lookup(".","foreground") or "#202124"
        if page["color"]:
            from session_colors import contrast_text
            if not active:
                # Preserve the host hue but mute inactive tabs.
                rgb=[int(bg[i:i+2],16) for i in (1,3,5)]
                base=[int(surface[i:i+2],16) for i in (1,3,5)]
                bg="#%02x%02x%02x"%tuple(round(.42*c+.58*b) for c,b in zip(rgb,base))
            fg=contrast_text(bg)
        elif active:
            bg="#505660" if dark else "#d2e6f8"
        page["frame"].configure(background=surface)
        page["fill"]=bg
        page["joined"]=active and bool(page["color"]) and hasattr(page["child"],"session_banner")
        page["frame"].pack_configure(pady=(2,0) if page["joined"] else (2,2))
        for widget in (page["title"],page["button"]):
            if widget is not None:widget.configure(background=bg,foreground=fg)
        page["title"].configure(font=("Segoe UI",10,"bold" if active else "normal"))
        title=page["title"];button=page["button"]
        width=title.winfo_reqwidth()+10+(button.winfo_reqwidth() if button else 0)+(17 if page.get("activity") else 0)
        height=max(title.winfo_reqheight(),button.winfo_reqheight() if button else 0)+4
        page["frame"].configure(width=width,height=height+(2 if page["joined"] else 0))
        self._draw_tab(key)
    def _draw_tab(self,key):
        if key not in self.pages:return
        page=self.pages[key];frame=page["frame"]
        if "fill" not in page:return
        width,height=frame.winfo_width(),frame.winfo_height()
        if min(width,height)<2:return
        page["image"]=ImageTk.PhotoImage(rounded(width,height,page["fill"],join_bottom=page["joined"]),master=frame)
        frame.itemconfigure(page["art"],image=page["image"])
        title=page["title"]
        frame.coords(page["title_window"],5,max(2,(height-title.winfo_reqheight())//2))
        if page["button"]:
            button=page["button"]
            frame.coords(page["button_window"],width-button.winfo_reqwidth()-5,max(2,(height-button.winfo_reqheight())//2))
        frame.delete("activity_mark")
        state=page.get("activity")
        if state:
            x=width-(page["button"].winfo_reqwidth() if page["button"] else 0)-14
            y=height//2
            if state=="busy":
                frame.create_oval(x-5,y-5,x+5,y+5,outline="#ffd166",width=1,tags="activity_mark")
                frame.create_line(x,y-3,x,y,x+3,y+1,fill="#ffd166",width=1,tags="activity_mark")
            elif state=="done":
                frame.create_oval(x-4,y-4,x+4,y+4,fill="#65dc83",outline="",tags="activity_mark")
    def refresh_theme(self):
        bg=ttk.Style(self).lookup(".","background") or "#f0f0f0"
        self.strip.configure(background=bg)
        self.headers.configure(background=bg)
        for key in self.pages:self._paint(key)
    def tabs(self):return tuple(k for k in self.pages if k!=self.settings_key)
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
        if frame is None:
            self.event_generate("<<NotebookTabChanged>>")
            return
        total=max(1,self.headers.winfo_width())
        left=self.strip.canvasx(0)
        right=left+self.strip.winfo_width()
        if frame.winfo_x()<left:self.strip.xview_moveto(frame.winfo_x()/total)
        elif frame.winfo_x()+frame.winfo_width()>right:
            self.strip.xview_moveto(max(0,(frame.winfo_x()+frame.winfo_width()-self.strip.winfo_width())/total))
        self.event_generate("<<NotebookTabChanged>>")
    def forget(self,child):
        key=str(child)
        if key==self.settings_key:raise ValueError("Settings page cannot be closed")
        keys=list(self.tabs())
        idx=keys.index(key)
        page=self.pages.pop(key)
        page["child"].pack_forget()
        page["frame"].destroy()
        if self.current==key:
            self.current=""
            remaining=list(self.tabs())
            if remaining:self.select(remaining[min(idx,len(remaining)-1)])
