"""Compact session cards and connection form."""
import tkinter as tk
from tkinter import ttk
from session_colors import contrast_text
from connection_monitor import options,INTERVALS,ping_host
import threading,queue
from PIL import Image,ImageDraw,ImageTk

def rounded_image(width,height,radius,fill,border=None):
    scale=3
    im=Image.new("RGBA",(width*scale,height*scale))
    draw=ImageDraw.Draw(im)
    draw.rounded_rectangle((0,0,width*scale-1,height*scale-1),radius=radius*scale,fill=fill,outline=border,width=scale)
    return im.resize((width,height),Image.Resampling.LANCZOS)

def server_icon(accent):
    im=rounded_image(52,52,10,accent)
    d=ImageDraw.Draw(im)
    fg=contrast_text(accent)
    for y in (13,28):
        d.rounded_rectangle((11,y,41,y+11),radius=3,outline=fg,width=2)
        d.ellipse((15,y+4,18,y+7),fill=fg)
        d.line((23,y+5,35,y+5),fill=fg,width=2)
    return ImageTk.PhotoImage(im)

class RoundedPanel(tk.Canvas):
    def __init__(self,parent,**kwargs):
        super().__init__(parent,highlightthickness=0,borderwidth=0,**kwargs)
        self.fill="#292d34";self.edge=None
        self.back=self.create_image(0,0,anchor="nw")
        self.bind("<Configure>",self.redraw,add="+")
    def fit_content(self,content,window,padx,pady):
        def measure(event=None):
            height=content.winfo_reqheight()+2*pady
            if int(self.cget("height"))!=height:self.configure(height=height)
        def resize(event):
            self.itemconfigure(window,width=max(1,event.width-2*padx),height=0)
            measure()
        self.bind("<Configure>",resize,add="+")
        content.bind("<Configure>",measure,add="+")
        self.after_idle(measure)
        return measure
    def redraw(self,event=None):
        width,height=self.winfo_width(),self.winfo_height()
        if min(width,height)<2:return
        self.art=ImageTk.PhotoImage(rounded_image(width,height,12,self.fill,self.edge),master=self)
        self.itemconfigure(self.back,image=self.art)
        self.tag_lower(self.back)
    def colors(self,bg,fill,edge=None):
        self.configure(background=bg)
        self.fill,self.edge=fill,edge
        self.redraw()

class SessionCards(ttk.Frame):
    def __init__(self,parent,select,connect,new):
        super().__init__(parent)
        self.on_select,self.on_connect=select,connect
        self.cards={}
        self.new_callback=new
        self.selected=None
        header=ttk.Frame(self)
        header.pack(fill="x",pady=(0,12))
        ttk.Label(header,text="Zapisane sesje",font=("Segoe UI",16,"bold")).pack(side="left")
        ttk.Button(header,text="+ Nowa sesja",command=new).pack(side="right")
        self.canvas=tk.Canvas(self,highlightthickness=0,borderwidth=0,width=280,height=360)
        self.scroll=ttk.Scrollbar(self,command=self.canvas.yview,style="Session.Vertical.TScrollbar")
        self.canvas.pack(side="left",fill="both",expand=True)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.body=tk.Frame(self.canvas,borderwidth=0)
        self.window=self.canvas.create_window(0,0,anchor="nw",window=self.body)
        self.body.bind("<Configure>",self.update_scroll)
        self.canvas.bind("<Configure>",self.resize_list)
        self.canvas.bind("<MouseWheel>",self.wheel)
        self.refresh_theme()
    def resize_list(self,e):
        self.canvas.itemconfigure(self.window,width=e.width)
        self.update_scroll()
    def update_scroll(self,e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        if self.body.winfo_reqheight()>self.canvas.winfo_height()+2:
            if not self.scroll.winfo_manager():self.scroll.pack(side="right",fill="y",before=self.canvas)
        elif self.scroll.winfo_manager():
            self.scroll.pack_forget();self.canvas.yview_moveto(0)
    def wheel(self,e):
        self.canvas.yview_scroll(-1 if e.delta>0 else 1,"units")
        return "break"
    def refresh_theme(self):
        style=ttk.Style(self)
        self.bg=style.lookup(".","background") or "#202124"
        self.fg=style.lookup(".","foreground") or "#eeeeee"
        self.dark=self.bg=="#202124"
        self.card_bg="#292d34" if self.dark else "#ffffff"
        self.sub="#aab4c2" if self.dark else "#546273"
        self.canvas.configure(background=self.bg)
        self.body.configure(background=self.bg)
        style.configure("Session.Vertical.TScrollbar",background=self.card_bg,troughcolor=self.bg,bordercolor=self.bg,arrowcolor=self.sub)
        for key in self.cards:self.paint(key)
    def populate(self,rows,color,selected):
        for child in self.body.winfo_children():child.destroy()
        self.cards={};self.selected=selected
        for row in rows:
            key=row["id"];accent=color(row["host"])
            shell=RoundedPanel(self.body,height=1)
            shell.pack(fill="x",pady=(0,10),padx=2)
            frame=tk.Frame(shell,borderwidth=0)
            win=shell.create_window(12,9,window=frame,anchor="nw")
            measure=shell.fit_content(frame,win,12,9)
            frame.shell=shell
            icon=tk.Label(frame,borderwidth=0)
            icon.art=server_icon(accent)
            icon.configure(image=icon.art)
            icon.pack(side="left",padx=(0,12))
            info=tk.Frame(frame,borderwidth=0);info.pack(side="left",fill="both",expand=True,pady=2)
            frame.icon=icon
            title=tk.Label(info,text=row["name"],font=("Segoe UI",12,"bold"),anchor="w")
            title.pack(fill="x")
            address=tk.Label(info,text=row["host"]+"  ·  "+row["user"]+"@"+str(row["port"]),anchor="w",font=("Segoe UI",9))
            address.pack(fill="x")
            status=tk.Label(info,text="●  Niepołączony",anchor="w",font=("Segoe UI",9))
            status.pack(fill="x")
            button=ttk.Button(frame,text="Połącz",style="SessionSecondary.TButton",width=8,command=lambda k=key:self.on_connect(k))
            button.pack(side="right",padx=8)
            self.cards[key]=(frame,info,title,address,status,row)
            for widget in (shell,frame,icon,info,title,address,status):
                widget.bind("<Button-1>",lambda e,k=key:self.on_select(k))
                widget.bind("<Double-1>",lambda e,k=key:self.on_connect(k))
                widget.bind("<MouseWheel>",self.wheel)
            self.paint(key)
            measure()
        self.add_card=ttk.Button(self.body,text="+  Dodaj nową sesję",style="SessionSecondary.TButton",command=self.new_callback)
        self.add_card.pack(fill="x",padx=2,pady=(4,8))
        self.after_idle(self.update_scroll)
    def paint(self,key):
        frame,info,title,address,status,row=self.cards[key]
        frame.shell.colors(self.bg,self.card_bg,"#3498db" if key==self.selected else None)
        frame.configure(background=self.card_bg)
        frame.icon.configure(background=self.card_bg)
        info.configure(background=self.card_bg)
        title.configure(background=self.card_bg,foreground=self.fg)
        address.configure(background=self.card_bg,foreground=self.sub)
        status.configure(background=self.card_bg)
    def select(self,key):
        self.selected=key
        for k in self.cards:self.paint(k)
    def update_status(self,active):
        for frame,info,title,address,status,row in self.cards.values():
            matches=[t for t in active if all(str(t.row[k])==str(row[k]) for k in ("host","port","user"))]
            count=sum(t.connected for t in matches)
            text=f"●  Połączono ({count})" if count else ("●  Sesja otwarta" if matches else "●  Niepołączony")
            fg=("#79d6a2" if self.dark else "#137446") if count else self.sub
            if status.cget("text")!=text or status.cget("foreground")!=fg:status.configure(text=text,foreground=fg)

class ConnectionForm(RoundedPanel):
    def __init__(self,parent,fields,remember,connect,save,delete,new):
        super().__init__(parent,width=400,height=1)
        self.fields=fields
        self.monitor={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.IntVar(value=v)) for k,v in options({}).items()}
        self.ping_results=queue.Queue()
        self.ping_busy=False
        self.content=ttk.Frame(self,style="SessionForm.TFrame",padding=4)
        self.content_window=self.create_window(20,20,window=self.content,anchor="nw")
        self.measure=self.fit_content(self.content,self.content_window,20,20)
        ttk.Label(self.content,text="Połączenie SSH",style="SessionTitle.TLabel").pack(anchor="w")
        ttk.Label(self.content,text="Dane dostępu do serwera",style="SessionHint.TLabel").pack(anchor="w",pady=(2,14))
        def field(parent,key,label):
            ttk.Label(parent,text=label,style="SessionLabel.TLabel").pack(anchor="w")
            entry=ttk.Entry(parent,textvariable=fields[key],style="Session.TEntry",show="*" if key=="password" else "")
            entry.pack(fill="x",pady=(3,9))
            return entry
        field(self.content,"name","Nazwa sesji")
        row=ttk.Frame(self.content,style="SessionForm.TFrame");row.pack(fill="x")
        host=ttk.Frame(row,style="SessionForm.TFrame");host.pack(side="left",fill="x",expand=True,padx=(0,10))
        port=ttk.Frame(row,style="SessionForm.TFrame",width=75);port.pack(side="right")
        field(host,"host","Adres IP / host")
        ttk.Label(port,text="Port",style="SessionLabel.TLabel").pack(anchor="w")
        ttk.Entry(port,textvariable=fields["port"],width=6,style="Session.TEntry").pack(pady=(3,9))
        field(self.content,"user","Login")
        self.password=field(self.content,"password","Hasło")
        row=ttk.Frame(self.content,style="SessionForm.TFrame");row.pack(fill="x")
        ttk.Checkbutton(row,text="Zapamiętaj hasło",variable=remember,style="Session.TCheckbutton").pack(side="left")
        show=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text="Pokaż",variable=show,style="Session.TCheckbutton",command=lambda:self.password.configure(show="" if show.get() else "*")).pack(side="right")
        ttk.Label(self.content,text="Podtrzymywanie połączenia",style="SessionLabel.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(10,4))
        for key,label in (("ping","Automatyczny ping IP"),("keepalive","SSH Keep Alive")):
            line=ttk.Frame(self.content,style="SessionForm.TFrame");line.pack(fill="x",pady=2)
            ttk.Checkbutton(line,text=label,variable=self.monitor[key+"_enabled"],style="Session.TCheckbutton").pack(side="left")
            ttk.Label(line,text="s",style="SessionLabel.TLabel").pack(side="right")
            ttk.Combobox(line,values=INTERVALS,textvariable=self.monitor[key+"_interval"],width=5,state="readonly").pack(side="right",padx=4)
        line=ttk.Frame(self.content,style="SessionForm.TFrame");line.pack(fill="x",pady=3)
        self.ping_status=tk.StringVar(value="")
        self.ping_button=ttk.Button(line,text="Ping",style="SessionSecondary.TButton",command=self.manual_ping)
        self.ping_button.pack(side="left")
        ttk.Label(line,textvariable=self.ping_status,style="SessionHint.TLabel").pack(side="left",padx=8)
        ttk.Button(self.content,text="Połącz",style="SessionPrimary.TButton",command=connect).pack(fill="x",pady=(15,10))
        actions=ttk.Frame(self.content,style="SessionForm.TFrame");actions.pack(fill="x")
        ttk.Button(actions,text="Zapisz",style="SessionSecondary.TButton",command=save).pack(side="left")
        ttk.Button(actions,text="Nowa",style="SessionSecondary.TButton",command=new).pack(side="left",padx=5)
        ttk.Button(actions,text="Usuń",style="SessionDanger.TButton",command=delete).pack(side="right")
        self.password.bind("<Return>",lambda e:connect())
        self.refresh_theme()
        self.measure()
    def monitor_values(self):return options({k:v.get() for k,v in self.monitor.items()})
    def load_monitor(self,row):
        for k,v in options(row).items():self.monitor[k].set(v)
        self.ping_status.set("")
    def manual_ping(self):
        if self.ping_busy:return
        host=self.fields["host"].get().strip()
        if not host:self.ping_status.set("Podaj adres");return
        self.ping_busy=True
        self.ping_button.configure(state="disabled")
        self.ping_status.set("Sprawdzanie…")
        def run():self.ping_results.put((host,ping_host(host)))
        threading.Thread(target=run,daemon=True).start()
        self.after(100,self.poll_ping)
    def poll_ping(self):
        try:host,result=self.ping_results.get_nowait()
        except queue.Empty:self.after(100,self.poll_ping);return
        self.ping_busy=False
        self.ping_button.configure(state="normal")
        if host==self.fields["host"].get().strip():self.ping_status.set(result)
    def refresh_theme(self):
        s=ttk.Style(self)
        dark=s.lookup(".","background")=="#202124"
        card="#292d34" if dark else "#ffffff"
        fg="#eeeeee" if dark else "#202124"
        hint="#aab4c2" if dark else "#546273"
        self.colors(s.lookup(".","background") or "#202124",card)
        s.configure("SessionForm.TFrame",background=card)
        edge="#414751" if dark else "#d7dde4"
        s.configure("SessionSecondary.TButton",background=card,foreground=fg,bordercolor=edge,lightcolor=card,darkcolor=card,relief="flat",padding=(10,6))
        s.map("SessionSecondary.TButton",background=[("active","#3a414c" if dark else "#e8edf3")],foreground=[("!disabled",fg)])
        s.configure("SessionDanger.TButton",background=card,foreground="#f18b8b" if dark else "#b42318",bordercolor=card,lightcolor=card,darkcolor=card,padding=(10,6))
        s.map("SessionDanger.TButton",foreground=[("!disabled","#f18b8b" if dark else "#b42318")],background=[("active",card)])
        for style in ("SessionTitle.TLabel","SessionHint.TLabel","SessionLabel.TLabel"):
            s.configure(style,background=card,foreground=hint if style=="SessionHint.TLabel" else fg)
        s.configure("SessionTitle.TLabel",font=("Segoe UI",18,"bold"))
        s.configure("Session.TEntry",fieldbackground="#191b20" if dark else "#f2f4f7",foreground=fg,padding=7,bordercolor=edge,lightcolor=edge,darkcolor=edge,insertcolor=fg)
        s.configure("Session.TCheckbutton",background=card,foreground=fg)
        s.configure("SessionPrimary.TButton",background="#176ba5",foreground="#ffffff",padding=10,font=("Segoe UI",11,"bold"),bordercolor="#176ba5",lightcolor="#176ba5",darkcolor="#176ba5")
        s.map("SessionPrimary.TButton",background=[("active","#2184c5"),("pressed","#155985")],foreground=[("!disabled","#ffffff")])
        self.after_idle(self.measure)
