"""Two-pane file browser. All remote I/O is outside the Tk thread."""
import os,stat,posixpath,queue,threading,uuid,base64,time
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from datetime import datetime

CHUNK=262144
def valid_name(name):
    if not name or name in (".","..") or "/" in name or "\\" in name or "\x00" in name:
        raise ValueError("Niepoprawna nazwa")
    return name

def copy_chunks(read,write,size,progress):
    offset=0
    while offset<size:
        block=read(offset,min(CHUNK,size-offset))
        if not block:raise IOError("Nieoczekiwany koniec pliku")
        if len(block)>size-offset:raise IOError("Rozmiar pliku zmienił się")
        write(offset,block)
        offset+=len(block);progress(offset,size)
    if read(offset,1):raise IOError("Rozmiar pliku zmienił się")
    progress(size,size)

class FileManager(ttk.Frame):
    def __init__(self,parent,term):
        super().__init__(parent,padding=4)
        self.term=term;self.busy=False;self.results=queue.Queue();self.closed=False
        self.paths={"local":str(Path.home()),"remote":"."}
        self.trees={};self.vars={};self.entries={};self.sort={}
        self.status=tk.StringVar(value="Gotowy")
        self.hidden=tk.BooleanVar(value=True)
        bar=ttk.Frame(self);bar.pack(fill="x")
        ttk.Button(bar,text="Odśwież",command=self.refresh).pack(side="left")
        ttk.Checkbutton(bar,text="Ukryte pliki",variable=self.hidden,command=self.refresh).pack(side="left")
        ttk.Button(bar,text="Pobierz ←",command=lambda:self.transfer("remote")).pack(side="left")
        ttk.Button(bar,text="Wyślij →",command=lambda:self.transfer("local")).pack(side="left")
        panes=ttk.Panedwindow(self,orient="horizontal");panes.pack(fill="both",expand=True)
        for side,title in (("local","Komputer"),("remote","Serwer")):
            pane=ttk.Frame(panes,padding=3);panes.add(pane,weight=1)
            ttk.Label(pane,text=title).pack(anchor="w")
            top=ttk.Frame(pane);top.pack(fill="x")
            var=tk.StringVar(value=self.paths[side]);self.vars[side]=var
            entry=ttk.Entry(top,textvariable=var);entry.pack(side="left",fill="x",expand=True)
            entry.bind("<Return>",lambda e,s=side:self.navigate(s,self.vars[s].get()))
            ttk.Button(top,text="↑",width=3,command=lambda s=side:self.up(s)).pack(side="left")
            ttk.Button(top,text="Idź",command=lambda s=side:self.navigate(s,self.vars[s].get())).pack(side="left")
            body=ttk.Frame(pane);body.pack(fill="both",expand=True)
            tree=ttk.Treeview(body,columns=("name","size","date","mode"),show="headings",selectmode="browse")
            for col,label,width in (("name","Nazwa",180),("size","Bajty",85),("date","Data",140),("mode","Uprawnienia",100)):
                tree.heading(col,text=label,command=lambda s=side,c=col:self.sort_by(s,c))
                tree.column(col,width=width,minwidth=45,stretch=col=="name")
            scroll=ttk.Scrollbar(body,command=tree.yview);scroll.pack(side="right",fill="y")
            tree.configure(yscrollcommand=scroll.set);tree.pack(fill="both",expand=True)
            tree.bind("<Double-1>",lambda e,s=side:self.activate(s))
            tree.bind("<Button-3>",lambda e,s=side:self.context(e,s))
            tree.bind("<ButtonPress-1>",lambda e,s=side:self.drag_start(e,s),add="+")
            tree.bind("<ButtonRelease-1>",lambda e,s=side:self.drag_end(e,s),add="+")
            self.trees[side]=tree;self.entries[side]=[]
        self.progress=ttk.Progressbar(self,maximum=100);self.progress.pack(fill="x")
        ttk.Label(self,textvariable=self.status).pack(anchor="w")
        self.after(50,self.poll)
        self.refresh()
    def task(self,fn,done):
        if self.busy or self.closed:return
        self.busy=True;self.progress["value"]=0;self.status.set("Pracuję…")
        def run():
            try:self.results.put(("done",fn(),done))
            except Exception as exc:self.results.put(("error",str(exc),None))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        if self.closed:return
        while True:
            try:kind,value,done=self.results.get_nowait()
            except queue.Empty:break
            if kind=="progress":
                n,total=value;self.progress["value"]=100*n/max(total,1)
                self.status.set(f"Transfer: {n:,} / {total:,} B")
            else:
                self.busy=False
                if kind=="error":
                    self.status.set("Błąd");messagebox.showerror("Pliki",value,parent=self)
                else:
                    self.status.set("Gotowy")
                    if done:done(value)
        self.after(50,self.poll)
    def remote(self,fn):
        f=self.term.conn.open_sftp()
        try:return fn(f)
        finally:
            try:f.close()
            except Exception:pass
    def listing(self,side,path):
        if side=="local":
            p=Path(path).expanduser().resolve()
            if not p.is_dir():raise ValueError("To nie jest katalog")
            rows=[]
            for item in p.iterdir():
                try:
                    st=item.lstat();rows.append(dict(name=item.name,mode=st.st_mode,size=st.st_size,mtime=st.st_mtime))
                except OSError:continue
            return str(p),rows
        return self.remote(lambda f:(f.normalize(path),f.call("listdir",path)))
    def refresh(self):
        paths=dict(self.paths)
        self.task(lambda:{s:self.listing(s,p) for s,p in paths.items()},lambda result:[self.display(s,*v) for s,v in result.items()])
    def navigate(self,side,path):
        self.task(lambda:self.listing(side,path),lambda v:self.display(side,*v))
    def display(self,side,path,rows):
        self.paths[side]=path;self.vars[side].set(path);self.entries[side]=rows;self.draw(side)
    def draw(self,side):
        tree=self.trees[side];tree.delete(*tree.get_children())
        tree.insert("","end",iid="up",values=("..","","",""))
        col,reverse=self.sort.get(side,("name",False))
        key={"name":lambda x:x["name"].casefold(),"size":lambda x:x["size"] or 0,"date":lambda x:x["mtime"] or 0,"mode":lambda x:x["mode"] or 0}[col]
        rows=sorted(self.entries[side],key=key,reverse=reverse)
        rows.sort(key=lambda x:not stat.S_ISDIR(x["mode"]))
        for row in rows:
            name=row["name"]
            if not self.hidden.get() and name.startswith("."):continue
            mode=row["mode"];directory=stat.S_ISDIR(mode)
            date=datetime.fromtimestamp(row["mtime"]).strftime("%Y-%m-%d %H:%M") if row["mtime"] else ""
            tree.insert("","end",iid="f:"+name,tags=("directory",) if directory else (),values=(("📁 " if directory else "")+name,"" if directory else row["size"],date,stat.filemode(mode)))
    def sort_by(self,side,col):
        old,reverse=self.sort.get(side,("name",False));self.sort[side]=(col,not reverse if old==col else False);self.draw(side)
    def selected(self,side):
        selected=self.trees[side].selection()
        if not selected or selected[0]=="up":return None
        name=selected[0][2:]
        return next((r for r in self.entries[side] if r["name"]==name),None)
    def join(self,side,name):
        return str(Path(self.paths[side])/name) if side=="local" else posixpath.join(self.paths[side],name)
    def up(self,side):
        self.navigate(side,str(Path(self.paths[side]).parent) if side=="local" else posixpath.dirname(self.paths[side].rstrip("/")) or "/")
    def activate(self,side):
        sel=self.trees[side].selection()
        if sel and sel[0]=="up":self.up(side);return
        row=self.selected(side)
        if not row:return
        if stat.S_ISDIR(row["mode"]) or stat.S_ISLNK(row["mode"]):self.navigate(side,self.join(side,row["name"]))
        elif side=="remote" and stat.S_ISREG(row["mode"]):self.edit(side)
    def edit(self,side):
        row=self.selected(side)
        if not self.busy and side=="remote" and row and stat.S_ISREG(row["mode"]):
            self.term.open_editor(self.term,self.join(side,row["name"]))
    def context(self,event,side):
        tree=self.trees[side];iid=tree.identify_row(event.y)
        if iid:tree.selection_set(iid)
        menu=tk.Menu(self,tearoff=False)
        menu.add_command(label="Nowy katalog",command=lambda:self.mkdir(side))
        menu.add_command(label="Zmień nazwę",command=lambda:self.rename(side))
        menu.add_command(label="Usuń",command=lambda:self.remove(side))
        menu.add_command(label="Pobierz" if side=="remote" else "Wyślij",command=lambda:self.transfer(side))
        if side=="remote":menu.add_command(label="Edytuj",command=lambda:self.edit(side))
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    def mkdir(self,side):
        if self.busy:return
        name=simpledialog.askstring("Nowy katalog","Nazwa:",parent=self)
        if not name:return
        try:path=self.join(side,valid_name(name))
        except ValueError as e:messagebox.showerror("Pliki",str(e),parent=self);return
        self.task(lambda:Path(path).mkdir() if side=="local" else self.remote(lambda f:f.call("mkdir",path)),lambda _:self.refresh())
    def rename(self,side):
        row=self.selected(side)
        if self.busy or not row:return
        name=simpledialog.askstring("Zmień nazwę","Nowa nazwa:",initialvalue=row["name"],parent=self)
        if not name or name==row["name"]:return
        try:dst=self.join(side,valid_name(name))
        except ValueError as e:messagebox.showerror("Pliki",str(e),parent=self);return
        src=self.join(side,row["name"])
        def run():
            if side=="local":
                if os.path.lexists(dst):raise FileExistsError(dst)
                os.rename(src,dst)
            else:self.remote(lambda f:f.rename(src,dst))
        self.task(run,lambda _:self.refresh())
    def remove(self,side):
        row=self.selected(side)
        if self.busy or not row:return
        path=self.join(side,row["name"])
        if not messagebox.askyesno("Usuń",f"Usunąć {path}? Katalog musi być pusty.",parent=self):return
        directory=stat.S_ISDIR(row["mode"])
        self.task(lambda:(Path(path).rmdir() if directory else Path(path).unlink()) if side=="local" else self.remote(lambda f:f.call("rmdir" if directory else "remove",path)),lambda _:self.refresh())
    def drag_start(self,e,side):
        self.drag=(side,self.trees[side].identify_row(e.y),e.x_root,e.y_root)
    def drag_end(self,e,side):
        drag=getattr(self,"drag",None);self.drag=None
        if not drag or drag[0]!=side or not drag[1].startswith("f:"):return
        if abs(e.x_root-drag[2])+abs(e.y_root-drag[3])<10:return
        other=self.trees["remote" if side=="local" else "local"]
        if other.winfo_rootx()<=e.x_root<other.winfo_rootx()+other.winfo_width() and other.winfo_rooty()<=e.y_root<other.winfo_rooty()+other.winfo_height():
            self.trees[side].selection_set(drag[1]);self.transfer(side)
    def transfer(self,side):
        row=self.selected(side)
        if self.busy or not row:return
        if not stat.S_ISREG(row["mode"]):
            messagebox.showinfo("Transfer","Wybierz zwykły plik. Transfer katalogów nie jest jeszcze obsługiwany.",parent=self);return
        name=row["name"]
        try:valid_name(name)
        except ValueError as e:messagebox.showerror("Transfer",str(e),parent=self);return
        local=self.join("local",name);remote=self.join("remote",name)
        if not messagebox.askyesno("Transfer",f"{'Pobrać' if side=='remote' else 'Wysłać'} {name}?\nIstniejący plik nie zostanie nadpisany.",parent=self):return
        def progress(n,total):self.results.put(("progress",(n,total),None))
        def run(f):
            if side=="remote":
                size=f.lstat(remote).st_size
                temp=Path(local).with_name(".termforge-"+uuid.uuid4().hex)
                try:
                    with temp.open("xb") as out:
                        copy_chunks(lambda off,n:base64.b64decode(f.call("read_chunk",remote,off,n),validate=True),lambda off,b:out.write(b),size,progress)
                    if os.path.lexists(local):raise FileExistsError(local)
                    os.rename(temp,local)
                finally:temp.unlink(missing_ok=True)
            else:
                size=Path(local).stat().st_size
                temp=posixpath.join(posixpath.dirname(remote),".termforge-"+uuid.uuid4().hex)
                f.call("create",temp)
                try:
                    with open(local,"rb") as inp:
                        copy_chunks(lambda off,n:inp.read(n),lambda off,b:f.call("write_chunk",temp,off,base64.b64encode(b).decode("ascii")),size,progress)
                    f.rename(temp,remote)
                finally:
                    try:f.remove(temp)
                    except OSError:pass
                    except RuntimeError:pass
        self.task(lambda:self.remote(run),lambda _:self.refresh())
    def dispose(self):
        self.closed=True
