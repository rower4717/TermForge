"""VT screen rendering and per-session keyboard dispatch."""
import codecs
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,font
import pyte
from ssh_connection import Connection
from shortcuts.defaults import build_registry
from shortcuts.ctrl_a import MODULE as CTRL_A
from shortcuts.ctrl_f import MODULE as CTRL_F
from remote_editor import nano_path
from terminal_selection import spans, copy_selection
from terminal_colors import fallback
from file_context import directory, filename_at, resolve
from reconnect import delay, should_retry

class Terminal(ttk.Frame):
    def __init__(self,parent,data,row,password,open_editor,settings):
        super().__init__(parent)
        self.row,self.open_editor=row,open_editor
        self.data=data
        self.password=password
        self.ever_connected=False
        self.fatal=False
        self.clean_exit=False
        self.retry_job=None
        self.retry_attempt=0
        self.screen=pyte.HistoryScreen(100,30,history=2000)
        self.stream=pyte.Stream(self.screen)
        self.decoder=codecs.getincrementaldecoder("utf-8")("replace")
        self.events=queue.Queue()
        self.alive=True
        self.connected=False
        self.settings=settings
        self.selecting=False
        self.pending_render=False
        self.selection=[]
        self.cwd=None
        self.registry=build_registry(tuple(x for x in settings.get("disabled",[]) if x in ("ctrl_c","ctrl_v")))
        for m in (CTRL_A,CTRL_F):
            self.registry.register(m)
            self.registry.enable(m.id,m.id not in settings.get("disabled",[]))
        bar=ttk.Frame(self)
        bar.pack(fill="x")
        self.status=tk.StringVar(value="Łączenie…")
        self.activity=tk.StringVar(value="Nawiązywanie połączenia SSH")
        self.rx=0
        self.tx=0
        self.idle_job=None
        ttk.Label(bar,textvariable=self.status).pack(side="left")
        ttk.Button(bar,text="Edytuj plik",command=self.edit).pack(side="right")
        self.text=tk.Text(self,background=settings.get("background","#101010"),foreground=settings.get("foreground","#dddddd"),font=("Consolas",settings.get("font_size",12)),wrap="none",cursor="xterm",state="disabled",exportselection=False,selectbackground="#39566e",selectforeground="#ffffff",inactiveselectbackground="#39566e")
        self.text.pack(fill="both",expand=True)
        self.text.tag_configure("cursor",background="#cccccc",foreground="#101010")
        self.text.tag_configure("tf_selection",background="#39566e",foreground="#ffffff")
        # Terminal owns its mouse and keyboard events; no native Text selection.
        self.text.bindtags(tuple(tag for tag in self.text.bindtags() if tag != "Text"))
        self.text.bind("<KeyPress>",self.key)
        self.text.bind("<Configure>",self.resize)
        self.text.bind("<MouseWheel>",self.wheel)
        self.text.bind("<Button-1>",self.selection_start)
        self.text.bind("<B1-Motion>",self.selection_drag)
        self.text.bind("<ButtonRelease-1>",self.selection_end)
        self.text.bind("<Button-3>",self.context_menu)
        self.auto_reconnect=tk.BooleanVar(value=settings.get("auto_reconnect",True))
        ttk.Checkbutton(bar,text="Autołączenie",variable=self.auto_reconnect,command=self.toggle_reconnect).pack(side="right")
        self.start_connection()
        self.after(40,self.poll)
    def start_connection(self):
        self.retry_job=None
        if not self.alive:return
        self.fatal=False
        self.clean_exit=False
        self.conn=Connection(self.data,self.ask_host)
        self.conn.connect(self.row["host"],int(self.row["port"]),self.row["user"],self.password,self.screen.columns,self.screen.lines)
    def toggle_reconnect(self):
        if not self.auto_reconnect.get() and self.retry_job is not None:
            self.after_cancel(self.retry_job)
            self.retry_job=None
            self.activity.set("Autołączenie wyłączone")
        elif not self.connected and self.retry_job is None and self.ever_connected and not self.fatal and not self.clean_exit and self.conn.closed.is_set():
            self.schedule_retry()
    def schedule_retry(self):
        if self.retry_job is not None or not should_retry(self.auto_reconnect.get(),self.alive,self.ever_connected,self.fatal,self.clean_exit):return
        seconds=delay(self.retry_attempt)
        self.retry_attempt+=1
        self.activity.set(f"Ponowne połączenie za {seconds} s (próba {self.retry_attempt})")
        self.retry_job=self.after(seconds*1000,self.start_connection)
    def ask_host(self,host,kind,fingerprint):
        answer=threading.Event()
        result=[]
        self.events.put((host,kind,fingerprint,answer,result))
        while self.alive and not answer.wait(.2):pass
        return bool(result and result[0])
    def poll(self):
        if not self.alive:return
        while True:
            try: host,kind,fp,answer,result=self.events.get_nowait()
            except queue.Empty:break
            self.activity.set("Oczekiwanie na akceptację klucza hosta")
            result.append(messagebox.askyesno("Klucz hosta",f"{host}\n{kind}\n{fp}\n\nPorównaj z zaufanym odciskiem serwera. Zaakceptować?",parent=self))
            answer.set()
        dirty=False
        for _ in range(100):
            try: kind,value=self.conn.events.get_nowait()
            except queue.Empty:break
            if kind=="data":
                self.rx+=len(value)
                self.note_activity("Odbieranie danych")
                self.stream.feed(self.decoder.decode(value))
                self.cwd=directory(self.screen.display) or self.cwd
                dirty=True
            elif kind=="activity":
                self.activity.set(value)
            elif kind=="connected":
                self.connected=True
                self.ever_connected=True
                self.retry_attempt=0
                self.cwd=None
                self.decoder.reset()
                self.note_activity("Połączono")
                self.status.set("Połączono: "+self.row["host"])
                self.resize()
                self.text.focus_set()
            elif kind=="clean_exit":
                self.clean_exit=True
            elif kind in ("error","fatal"):
                self.fatal=kind=="fatal"
                self.status.set(value)
                self.activity.set("Błąd połączenia: "+value)
            elif kind=="closed":
                self.connected=False
                self.activity.set("Rozłączono")
                self.status.set("Rozłączono — "+self.status.get())
                self.conn.closed.set()
                self.schedule_retry()
        if dirty:self.render()
        self.after(40,self.poll)
    def render(self):
        if self.selecting or self.selection:
            self.pending_render=True
            return
        self.pending_render=False
        self.text.configure(state="normal")
        self.text.delete("1.0","end")
        colors={"black":"#000000","red":"#cc4444","green":"#44bb66","brown":"#d6b44b","blue":"#568be0","magenta":"#cc66cc","cyan":"#55cccc","white":"#eeeeee","brightblack":"#888888","brightred":"#ff7777","brightgreen":"#77ee88","brightbrown":"#ffee77","brightblue":"#88aaff","brightmagenta":"#ee88ee","brightcyan":"#88eeee","brightwhite":"#ffffff"}
        def color(c,default):
            return colors.get(c,("#"+c if len(c)==6 and all(x in "0123456789abcdefABCDEF" for x in c) else default))
        for y in range(self.screen.lines):
            line=self.screen.buffer[y]
            visible="".join(line[x].data or " " for x in range(self.screen.columns))
            end,prompt_fg,body_fg=fallback(visible,self.settings)
            offset=0
            for x in range(self.screen.columns):
                ch=line[x]
                fg=color(ch.fg,prompt_fg if offset<end else body_fg)
                offset+=len(ch.data or " ")
                bg=color(ch.bg,self.text.cget("background"))
                if ch.reverse:fg,bg=bg,fg
                tag="c"+fg+bg
                if tag not in self.text.tag_names():
                    self.text.tag_configure(tag,foreground=fg,background=bg)
                self.text.insert("end",ch.data or " ",tag)
            if y+1<self.screen.lines:self.text.insert("end","\n")
        cur=self.screen.cursor
        if not cur.hidden:
            pos=f"{cur.y+1}.{cur.x}"
            self.text.tag_add("cursor",pos,pos+"+1c")
            self.text.tag_raise("cursor")
        self.text.tag_raise("tf_selection")
        self.text.configure(state="disabled")
    def resize(self,event=None):
        if not self.alive:return
        f=font.Font(font=self.text.cget("font"))
        cols=max(20,self.text.winfo_width()//max(1,f.measure("M"))-1)
        rows=max(5,self.text.winfo_height()//max(1,f.metrics("linespace"))-1)
        if (cols,rows)!=(self.screen.columns,self.screen.lines):
            self.screen.resize(lines=rows,columns=cols)
            try:self.conn.resize(cols,rows)
            except Exception:pass
            self.render()
    def clear_selection(self):
        self.selection=[]
        self.text.tag_remove("tf_selection","1.0","end")
        self.text.tag_remove("sel","1.0","end")
    def set_selection(self,first,last):
        lengths=[len(line.rstrip()) for line in self.text.get("1.0","end-1c").split("\n")]
        point=lambda p:tuple(map(int,p.split(".")))
        self.clear_selection()
        self.selection=spans(lengths,point(first),point(last))
        for row,start,end in self.selection:
            self.text.tag_add("tf_selection",f"{row}.{start}",f"{row}.{end}")
        self.text.tag_raise("tf_selection")
    def selection_start(self,e):
        self.text.focus_set()
        self.clear_selection()
        self.selecting=False
        if self.pending_render:self.render()
        self.anchor=self.text.index(f"@{e.x},{e.y}")
        self.selecting=True
        return "break"
    def selection_drag(self,e):
        if not self.selecting:return "break"
        p=self.text.index(f"@{e.x},{e.y}")
        self.set_selection(self.anchor,p)
        return "break"
    def selection_end(self,e):
        self.selecting=False
        if not self.selection and self.pending_render:self.render()
        return "break"
    def wheel(self,e):
        self.clear_selection()
        if e.delta>0:self.screen.prev_page()
        else:self.screen.next_page()
        self.render()
        return "break"
    def key(self,e):
        if e.keysym=="Escape" and self.selection:
            self.clear_selection()
            if self.pending_render:self.render()
            return "break"
        ctrl=bool(e.state&4)
        if ctrl:
            try:
                if self.registry.dispatch("Ctrl+"+e.keysym.upper(),self):return "break"
            except Exception as exc:
                self.status.set(str(exc))
                return "break"
        if not self.connected:return "break"
        keys={"Return":"\r","BackSpace":"\x7f","Tab":"\t","Escape":"\x1b","Up":"\x1b[A","Down":"\x1b[B","Right":"\x1b[C","Left":"\x1b[D","Home":"\x1b[H","End":"\x1b[F","Delete":"\x1b[3~","Prior":"\x1b[5~","Next":"\x1b[6~","F1":"\x1bOP","F2":"\x1bOQ","F3":"\x1bOR","F4":"\x1bOS"}
        value=keys.get(e.keysym,e.char)
        if value:
            self.clear_selection()
            self.send(value)
            if self.pending_render:self.render()
        return "break"
    def note_activity(self,label):
        if self.idle_job is not None:self.after_cancel(self.idle_job)
        self.activity.set(label)
        self.idle_job=self.after(1800,self.idle_activity)
    def idle_activity(self):
        self.idle_job=None
        if self.connected:self.activity.set("Połączono — oczekiwanie na dane")
    def send(self,text):
        try:
            raw=text.encode("utf-8")
            self.conn.send(raw)
            self.tx+=len(raw)
            self.note_activity("Wysłano dane do serwera")
        except Exception as e:
            self.status.set(str(e))
            self.activity.set("Błąd wysyłania")
    def selected_text(self):
        return copy_selection(self.selection,lambda row,start,end:self.text.get(f"{row}.{start}",f"{row}.{end}"))
    def copy_to_clipboard(self,text):
        self.clipboard_clear()
        self.clipboard_append(text)
    def clipboard_text(self):
        try:return self.clipboard_get()
        except tk.TclError:return None
    def send_interrupt(self):self.send("\x03")
    def paste_text(self,text):
        if not self.connected:return
        self.clear_selection()
        self.send(text)
        if self.pending_render:self.render()
    def select_all(self):self.set_selection("1.0",self.text.index("end-1c"))
    def find_text(self):
        value=simpledialog.askstring("Znajdź","Tekst:",parent=self)
        if value:
            p=self.text.search(value,"1.0","end")
            if p:
                self.set_selection(p,self.text.index(f"{p}+{len(value)}c"))
                self.text.see(p)
    def context_menu(self,event):
        self.text.focus_set()
        index=self.text.index(f"@{event.x},{event.y}")
        row,column=map(int,index.split("."))
        line=self.text.get(f"{row}.0",f"{row}.end")
        name=filename_at(line,column)
        menu=tk.Menu(self,tearoff=False)
        menu.add_command(label="Kopiuj",command=lambda:self.copy_to_clipboard(self.selected_text() or name or ""),state="normal" if self.selection or name else "disabled")
        menu.add_command(label="Wklej",command=lambda:self.paste_text(self.clipboard_text() or ""),state="normal" if self.connected else "disabled")
        menu.add_command(label="Edytuj",command=lambda:self.edit_name(name),state="normal" if name and self.connected else "disabled")
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return "break"
    def edit_name(self,name):
        try:
            sftp=self.conn.client.open_sftp()
            try:
                path=resolve(name,self.cwd,sftp.normalize("."))
                if not path:raise ValueError("Nie można ustalić bieżącego katalogu z promptu.")
                import stat
                if not stat.S_ISREG(sftp.stat(path).st_mode):raise ValueError("To nie jest zwykły plik.")
            finally:sftp.close()
            self.open_editor(self,path)
        except Exception as e:messagebox.showerror("Edytuj",str(e),parent=self)
    def edit(self):
        if self.connected:
            p=simpledialog.askstring("Edytor","Ścieżka bezwzględna lub nano /ścieżka:",parent=self)
            if p:
                p=nano_path(p) or p
                if p.startswith("/"):self.open_editor(self,p)
                else:messagebox.showerror("Edytor","Podaj ścieżkę bezwzględną.",parent=self)
    def close(self):
        self.alive=False
        self.password=""
        if self.retry_job is not None:
            self.after_cancel(self.retry_job)
            self.retry_job=None
        self.conn.close()
