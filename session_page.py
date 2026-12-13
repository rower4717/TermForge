"""Compact session cards and connection form."""
import tkinter as tk
from tkinter import ttk
from session_colors import contrast_text

class SessionCards(ttk.Frame):
    def __init__(self,parent,select,connect,new):
        super().__init__(parent)
        self.on_select,self.on_connect=select,connect
        self.cards={}
        self.selected=None
        header=ttk.Frame(self)
        header.pack(fill="x",pady=(0,12))
        ttk.Label(header,text="Zapisane sesje",font=("Segoe UI",16,"bold")).pack(side="left")
        ttk.Button(header,text="+ Nowa sesja",command=new).pack(side="right")
        self.canvas=tk.Canvas(self,highlightthickness=0,borderwidth=0,width=280,height=360)
        scroll=ttk.Scrollbar(self,command=self.canvas.yview)
        scroll.pack(side="right",fill="y")
        self.canvas.pack(side="left",fill="both",expand=True)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.body=tk.Frame(self.canvas,borderwidth=0)
        self.window=self.canvas.create_window(0,0,anchor="nw",window=self.body)
        self.body.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(self.window,width=e.width))
        self.canvas.bind("<MouseWheel>",self.wheel)
        self.refresh_theme()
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
        for key in self.cards:self.paint(key)
    def populate(self,rows,color,selected):
        for child in self.body.winfo_children():child.destroy()
        self.cards={};self.selected=selected
        for row in rows:
            key=row["id"];accent=color(row["host"])
            frame=tk.Frame(self.body,highlightthickness=2,borderwidth=0)
            frame.pack(fill="x",pady=(0,8),padx=2)
            icon=tk.Label(frame,text="SSH",font=("Segoe UI",10,"bold"),background=accent,foreground=contrast_text(accent),width=5,height=2)
            icon.pack(side="left",padx=10,pady=10)
            info=tk.Frame(frame,borderwidth=0);info.pack(side="left",fill="both",expand=True,pady=7)
            title=tk.Label(info,text=row["name"],font=("Segoe UI",12,"bold"),anchor="w")
            title.pack(fill="x")
            address=tk.Label(info,text=row["host"]+"  ·  "+row["user"]+"@"+str(row["port"]),anchor="w",font=("Segoe UI",9))
            address.pack(fill="x")
            status=tk.Label(info,text="●  Niepołączony",anchor="w",font=("Segoe UI",9))
            status.pack(fill="x")
            button=ttk.Button(frame,text="Połącz",width=8,command=lambda k=key:self.on_connect(k))
            button.pack(side="right",padx=8)
            self.cards[key]=(frame,info,title,address,status,row)
            for widget in (frame,icon,info,title,address,status):
                widget.bind("<Button-1>",lambda e,k=key:self.on_select(k))
                widget.bind("<Double-1>",lambda e,k=key:self.on_connect(k))
                widget.bind("<MouseWheel>",self.wheel)
            self.paint(key)
        if not rows:
            ttk.Label(self.body,text="Brak zapisanych sesji. Dodaj pierwsze połączenie.",wraplength=280).pack(anchor="w",pady=12)
    def paint(self,key):
        frame,info,title,address,status,row=self.cards[key]
        frame.configure(background=self.card_bg,highlightbackground="#3498db" if key==self.selected else self.card_bg,highlightcolor="#3498db")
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

class ConnectionForm(ttk.Frame):
    def __init__(self,parent,fields,remember,connect,save,delete,new):
        super().__init__(parent,style="SessionForm.TFrame",padding=18)
        self.fields=fields
        ttk.Label(self,text="Połączenie SSH",style="SessionTitle.TLabel").pack(anchor="w")
        ttk.Label(self,text="Dane dostępu do serwera",style="SessionHint.TLabel").pack(anchor="w",pady=(2,14))
        def field(parent,key,label):
            ttk.Label(parent,text=label,style="SessionLabel.TLabel").pack(anchor="w")
            entry=ttk.Entry(parent,textvariable=fields[key],style="Session.TEntry",show="*" if key=="password" else "")
            entry.pack(fill="x",pady=(3,9))
            return entry
        field(self,"name","Nazwa sesji")
        row=ttk.Frame(self,style="SessionForm.TFrame");row.pack(fill="x")
        host=ttk.Frame(row,style="SessionForm.TFrame");host.pack(side="left",fill="x",expand=True,padx=(0,10))
        port=ttk.Frame(row,style="SessionForm.TFrame",width=75);port.pack(side="right")
        field(host,"host","Adres IP / host")
        ttk.Label(port,text="Port",style="SessionLabel.TLabel").pack(anchor="w")
        ttk.Entry(port,textvariable=fields["port"],width=6,style="Session.TEntry").pack(pady=(3,9))
        field(self,"user","Login")
        self.password=field(self,"password","Hasło")
        row=ttk.Frame(self,style="SessionForm.TFrame");row.pack(fill="x")
        ttk.Checkbutton(row,text="Zapamiętaj hasło",variable=remember,style="Session.TCheckbutton").pack(side="left")
        show=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text="Pokaż",variable=show,style="Session.TCheckbutton",command=lambda:self.password.configure(show="" if show.get() else "*")).pack(side="right")
        ttk.Button(self,text="Połącz",style="SessionPrimary.TButton",command=connect).pack(fill="x",pady=(15,10))
        actions=ttk.Frame(self,style="SessionForm.TFrame");actions.pack(fill="x")
        ttk.Button(actions,text="Zapisz",command=save).pack(side="left")
        ttk.Button(actions,text="Nowa",command=new).pack(side="left",padx=5)
        ttk.Button(actions,text="Usuń",command=delete).pack(side="right")
        self.password.bind("<Return>",lambda e:connect())
        self.refresh_theme()
    def refresh_theme(self):
        s=ttk.Style(self)
        dark=s.lookup(".","background")=="#202124"
        card="#292d34" if dark else "#ffffff"
        fg="#eeeeee" if dark else "#202124"
        hint="#aab4c2" if dark else "#546273"
        s.configure("SessionForm.TFrame",background=card)
        for style in ("SessionTitle.TLabel","SessionHint.TLabel","SessionLabel.TLabel"):
            s.configure(style,background=card,foreground=hint if style=="SessionHint.TLabel" else fg)
        s.configure("SessionTitle.TLabel",font=("Segoe UI",18,"bold"))
        s.configure("Session.TEntry",fieldbackground="#191b20" if dark else "#f2f4f7",foreground=fg,padding=5)
        s.configure("Session.TCheckbutton",background=card,foreground=fg)
        s.configure("SessionPrimary.TButton",background="#176ba5",foreground="#ffffff",padding=9,font=("Segoe UI",11,"bold"))
        s.map("SessionPrimary.TButton",background=[("active","#2184c5"),("pressed","#155985")],foreground=[("!disabled","#ffffff")])
