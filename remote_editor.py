"""SFTP editor; write only after explicit save, detect concurrent changes."""
import posixpath
import shlex
import uuid
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

def nano_path(command):
    try:
        parts=shlex.split(command)
    except ValueError:
        return None
    if len(parts)==2 and parts[0]=="nano" and parts[1].startswith("/"):
        return parts[1]
    return None

class Editor(ttk.Frame):
    def __init__(self, parent, connection, path, close):
        super().__init__(parent)
        self.path, self.close_tab = path, close
        self.sftp=connection.client.open_sftp()
        self.original=None
        try:
            with self.sftp.open(path,"rb") as f:
                self.original=f.read(4*1024*1024+1)
            if len(self.original)>4*1024*1024:
                raise ValueError("Plik przekracza 4 MB")
        except FileNotFoundError:
            pass
        except Exception:
            self.sftp.close()
            raise
        self.encoding="utf-8"
        try:
            text=(self.original or b"").decode(self.encoding)
            if "\x00" in text: raise ValueError("Plik binarny")
        except Exception:
            self.sftp.close()
            raise
        bar=ttk.Frame(self)
        bar.pack(fill="x")
        for label, fn in (("Zapisz",self.save),("Znajdź",self.find),("Zamień",self.replace),("Zamknij",self.close)):
            ttk.Button(bar,text=label,command=fn).pack(side="left")
        ttk.Label(bar,text=path).pack(side="left",padx=8)
        body=ttk.Frame(self)
        body.pack(fill="both",expand=True)
        self.lines=tk.Text(body,width=5,state="disabled",background="#ececec",font=("Consolas",11),takefocus=False)
        self.lines.pack(side="left",fill="y")
        self.text=tk.Text(body,undo=True,wrap="none",font=("Consolas",11))
        self.text.pack(side="left",fill="both",expand=True)
        scroll=ttk.Scrollbar(body,command=self.scroll)
        scroll.pack(side="right",fill="y")
        self.text.configure(yscrollcommand=lambda a,b:(scroll.set(a,b),self.lines.yview_moveto(a)))
        self.text.insert("1.0",text)
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.text.bind("<<Modified>>",self.changed)
        for key,fn in (("s",self.save),("f",self.find),("h",self.replace)):
            self.text.bind("<Control-"+key+">",lambda e,f=fn:(f(),"break")[1])
        self.refresh_lines()
        self.text.focus_set()
    def scroll(self,*args):
        self.text.yview(*args)
        self.lines.yview(*args)
    def changed(self,event=None):
        if self.text.edit_modified():
            self.refresh_lines()
            self.text.edit_modified(False)
    def refresh_lines(self):
        count=int(self.text.index("end-1c").split(".")[0])
        self.lines.configure(state="normal")
        self.lines.delete("1.0","end")
        self.lines.insert("1.0","\n".join(map(str,range(1,count+1))))
        self.lines.configure(state="disabled")
        self.lines.yview_moveto(self.text.yview()[0])
    def content(self):
        return self.text.get("1.0","end-1c").encode(self.encoding)
    def dirty(self):
        return self.content()!=(self.original or b"")
    def save(self):
        tmp=None
        try:
            try:
                with self.sftp.open(self.path,"rb") as f:
                    current=f.read(4*1024*1024+1)
                attrs=self.sftp.stat(self.path)
            except FileNotFoundError:
                current=None
                attrs=None
            if current!=self.original:
                raise RuntimeError("Plik zmienił się na serwerze. Zapis przerwany.")
            if attrs and self.sftp.lstat(self.path).st_mode != attrs.st_mode:
                raise RuntimeError("Dowiązanie symboliczne — zapis niedostępny.")
            # Preserve ownership and permissions where supported; never truncate original.
            tmp=posixpath.join(posixpath.dirname(self.path),".termforge-"+uuid.uuid4().hex)
            content=self.content()
            with self.sftp.open(tmp,"wx") as f:
                f.write(content)
            if attrs:
                ta=self.sftp.stat(tmp)
                if (ta.st_uid,ta.st_gid)!=(attrs.st_uid,attrs.st_gid):
                    self.sftp.chown(tmp,attrs.st_uid,attrs.st_gid)
                self.sftp.chmod(tmp,attrs.st_mode & 0o7777)
            else:
                self.sftp.chmod(tmp,0o600)
            if current is None:
                self.sftp.rename(tmp,self.path)
            else:
                self.sftp.posix_rename(tmp,self.path)
            tmp=None
            self.original=content
            return True
        except Exception as e:
            messagebox.showerror("Zapis",str(e),parent=self)
            return False
        finally:
            if tmp:
                try: self.sftp.remove(tmp)
                except OSError: pass
    def find(self):
        query=simpledialog.askstring("Znajdź","Tekst:",parent=self)
        if query:
            pos=self.text.search(query,"insert","end") or self.text.search(query,"1.0","end")
            if pos:
                end=f"{pos}+{len(query)}c"
                self.text.tag_remove("sel","1.0","end")
                self.text.tag_add("sel",pos,end)
                self.text.mark_set("insert",end)
                self.text.see(pos)
    def replace(self):
        a=simpledialog.askstring("Zamień","Szukaj:",parent=self)
        if not a:return
        b=simpledialog.askstring("Zamień","Zamień na:",parent=self)
        if b is not None:
            value=self.text.get("1.0","end-1c").replace(a,b)
            self.text.delete("1.0","end")
            self.text.insert("1.0",value)
    def can_close(self):
        if not self.dirty():return True
        answer=messagebox.askyesnocancel("TermForge","Zapisać zmiany?",parent=self)
        return answer is False or (answer is True and self.save())
    def close(self):
        if self.can_close():
            self.sftp.close()
            self.close_tab(self)
