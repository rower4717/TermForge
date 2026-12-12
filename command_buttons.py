"""Configurable single-line terminal command buttons."""
import tkinter as tk
from tkinter import ttk,messagebox
import unicodedata

def validate(label,command,enter=False):
    label=label.strip()
    if not label or len(label)>32:raise ValueError("Nazwa przycisku: 1–32 znaki.")
    if not command.strip() or len(command)>4096:raise ValueError("Polecenie: 1–4096 znaków.")
    if any(unicodedata.category(c).startswith("C") or c in "\u2028\u2029" for c in label+command):
        raise ValueError("Nazwa i polecenie nie mogą zawierać znaków sterujących ani nowych wierszy.")
    return {"label":label,"command":command,"enter":enter is True}

def command_text(item):
    item=validate(item["label"],item["command"],item.get("enter",False))
    return item["command"]+("\r" if item["enter"] else "")

def configured(settings):
    result=[]
    for item in settings.get("command_buttons",[]):
        try:result.append(validate(item["label"],item["command"],item.get("enter",False)))
        except (ValueError,TypeError,KeyError,AttributeError):continue
    return result

class CommandSettings(ttk.Frame):
    def __init__(self,parent,settings,save):
        super().__init__(parent,padding=12)
        self.items=configured(settings)
        self.save_callback=save
        ttk.Label(self,text="Przyciski poleceń",font=("Segoe UI",13,"bold")).pack(anchor="w")
        ttk.Label(self,text="Zmiany listy zapisują się automatycznie. Każdy przycisk może działać z Enterem lub bez.").pack(anchor="w",pady=(4,10))
        self.tree=ttk.Treeview(self,columns=("name","command","enter"),show="headings",height=8,selectmode="browse")
        self.tree.heading("name",text="Nazwa przycisku")
        self.tree.heading("command",text="Polecenie")
        self.tree.column("name",width=140,stretch=False)
        self.tree.column("command",width=350)
        self.tree.heading("enter",text="Enter")
        self.tree.column("enter",width=75,stretch=False)
        self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.select)
        self.label=tk.StringVar()
        self.command=tk.StringVar()
        self.enter=tk.BooleanVar(value=False)
        for caption,var in (("Nazwa przycisku",self.label),("Polecenie",self.command)):
            ttk.Label(self,text=caption).pack(anchor="w",pady=(6,0))
            ttk.Entry(self,textvariable=var).pack(fill="x")
        ttk.Checkbutton(self,text="Wykonaj polecenie z Enterem",variable=self.enter).pack(anchor="w",pady=6)
        row=ttk.Frame(self)
        row.pack(fill="x",pady=8)
        for label,fn in (("Dodaj",self.add),("Zmień",self.change),("Usuń",self.remove),("↑",lambda:self.move(-1)),("↓",lambda:self.move(1)),("Zapisz",self.save)):
            ttk.Button(row,text=label,command=fn).pack(side="left",padx=(0,5))
        self.refresh()
    def index(self):
        selected=self.tree.selection()
        return int(selected[0]) if selected else None
    def select(self,event=None):
        i=self.index()
        if i is not None and i<len(self.items):
            self.label.set(self.items[i]["label"])
            self.command.set(self.items[i]["command"])
            self.enter.set(self.items[i]["enter"])
    def refresh(self,i=None):
        self.tree.delete(*self.tree.get_children())
        for n,item in enumerate(self.items):self.tree.insert("","end",iid=str(n),values=(item["label"],item["command"],"Tak" if item["enter"] else "Nie"))
        if i is not None and 0<=i<len(self.items):self.tree.selection_set(str(i))
    def edit(self,replace=False):
        try:
            item=validate(self.label.get(),self.command.get(),self.enter.get())
            i=self.index() if replace else len(self.items)
            if i is None:return
            previous=[dict(x) for x in self.items]
            if replace:self.items[i]=item
            else:
                if len(self.items)>=30:raise ValueError("Maksymalnie 30 przycisków.")
                self.items.append(item)
            if not self.persist(previous):return
            self.refresh(i)
        except ValueError as e:messagebox.showerror("Przyciski",str(e),parent=self)
    def add(self):self.edit()
    def change(self):self.edit(True)
    def remove(self):
        i=self.index()
        if i is not None:
            previous=[dict(x) for x in self.items]
            del self.items[i]
            if not self.persist(previous):return
            self.refresh()
            self.label.set("");self.command.set("");self.enter.set(False)
    def move(self,delta):
        i=self.index()
        if i is not None and 0<=i+delta<len(self.items):
            previous=[dict(x) for x in self.items]
            self.items[i],self.items[i+delta]=self.items[i+delta],self.items[i]
            if not self.persist(previous):return
            self.refresh(i+delta)
    def persist(self,previous):
        try:
            self.save_callback([dict(x) for x in self.items])
            return True
        except Exception as e:
            self.items=previous
            self.refresh()
            messagebox.showerror("Przyciski",str(e),parent=self)
            return False
    def save(self):
        try:
            self.save_callback([dict(x) for x in self.items])
            messagebox.showinfo("Przyciski","Zapisano.",parent=self)
        except Exception as e:messagebox.showerror("Przyciski",str(e),parent=self)
