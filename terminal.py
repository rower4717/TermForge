"""VT screen rendering and per-session keyboard dispatch."""
import codecs
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,font,filedialog
import pyte
from ssh_worker import RemoteConnection
from command_buttons import configured,command_text
from terminal_batch import drain,poll_delay
from command_activity import Activity,is_prompt
from terminal_stream import Sender,Transcript,history_size,resize_history
from diagnostics import Log,clock,elapsed,counts
from shortcuts.defaults import build_registry
from shortcuts.ctrl_a import MODULE as CTRL_A
from shortcuts.ctrl_f import MODULE as CTRL_F
from remote_editor import nano_path
from terminal_selection import spans, copy_selection
from terminal_colors import fallback
from session_colors import contrast_text,host_key
from frame_core import atomic_json
from terminal_font import font_size
from connection_monitor import options,PingMonitor
from file_manager import FileManager
from file_context import directory, filename_at, resolve

class Terminal(ttk.Frame):
    def __init__(self,parent,data,row,password,open_editor,settings,existing=None,local=None):
        super().__init__(parent)
        self.row,self.open_editor=row,open_editor
        self.local=local is not None
        self.command_activity=Activity(self.local)
        self.prompt_input=False
        self.screen=pyte.HistoryScreen(100,30,history=history_size(settings.get("history_lines",10000)))
        self.stream=pyte.Stream(self.screen)
        self.decoder=codecs.getincrementaldecoder("utf-8")("replace")
        self.events=queue.Queue()
        self.alive=True
        self.connected=False
        self.settings=settings
        self.data=data
        self.font_key=host_key(row["host"])
        self.font_size=font_size(settings,self.font_key)
        self.viewport_size=None
        self.selecting=False
        self.pending_render=False
        self.selection=[]
        self.full_selection=None
        self.response_start=0
        self.cwd=None
        self.registry=build_registry(tuple(x for x in settings.get("disabled",[]) if x in ("ctrl_c","ctrl_v")))
        for m in (CTRL_A,CTRL_F):
            self.registry.register(m)
            self.registry.enable(m.id,m.id not in settings.get("disabled",[]))
        self.session_banner=tk.Label(self,text=(row["name"] or row["host"])+"   |   "+row["host"],font=("Segoe UI",12,"bold"),anchor="center",pady=6,borderwidth=0)
        self.session_banner.pack(fill="x")
        bar=ttk.Frame(self)
        bar.pack(fill="x")
        self.status=tk.StringVar(value="Łączenie…")
        self.activity=tk.StringVar(value="Uruchamianie PowerShell" if self.local else "Nawiązywanie połączenia SSH")
        self.rx=0
        self.tx=0
        self.idle_job=None
        ttk.Label(bar,textvariable=self.status).pack(side="left")
        self.command_bar=ttk.Frame(bar)
        self.command_bar.pack(side="left",fill="x",expand=True)
        self.command_widgets=[]
        self.refresh_commands()
        if not self.local:ttk.Button(bar,text="Edytuj plik",style="Terminal.TButton",command=self.edit).pack(side="right",padx=(4,4),pady=3)
        self.files_view=None
        self.view_mode=tk.StringVar(value="terminal")
        self.terminal_border=tk.Frame(self,borderwidth=0,padx=5,pady=5)
        self.terminal_border.pack(fill="both",expand=True)
        self.text=tk.Text(self.terminal_border,background=settings.get("background","#101010"),foreground=settings.get("foreground","#dddddd"),font=("Courier New",self.font_size),width=1,height=1,wrap="none",cursor="xterm",state="disabled",exportselection=False,selectbackground="#39566e",selectforeground="#ffffff",inactiveselectbackground="#39566e")
        self.text.pack(fill="both",expand=True)
        self.text.tag_configure("cursor",background="#cccccc",foreground="#101010")
        self.text.tag_configure("tf_selection",background="#39566e",foreground="#ffffff")
        # Terminal owns its mouse and keyboard events; no native Text selection.
        self.text.bindtags(tuple(tag for tag in self.text.bindtags() if tag != "Text"))
        self.text.bind("<KeyPress>",self.key)
        self.text.bind("<Configure>",self.resize)
        self.text.bind("<MouseWheel>",self.wheel)
        self.text.bind("<Control-MouseWheel>",self.zoom_wheel)
        self.text.bind("<Button-1>",self.selection_start)
        self.text.bind("<B1-Motion>",self.selection_drag)
        self.text.bind("<ButtonRelease-1>",self.selection_end)
        self.text.bind("<Button-3>",self.context_menu)
        self.conn=local or existing or RemoteConnection.launch(data,row,password,settings.get("auto_reconnect",True))
        monitor=options(row)
        self.ping_monitor=PingMonitor(row["host"],monitor["ping_interval"]) if monitor["ping_enabled"] else None
        self.keepalive_actual=self.conn.info.get("keepalive_interval")
        self.auto_reconnect=tk.BooleanVar(value=self.conn.info.get("auto",False))
        if not self.local:
            ttk.Checkbutton(bar,text="Autołączenie",variable=self.auto_reconnect,command=self.toggle_reconnect).pack(side="right")
            ttk.Radiobutton(bar,text="Pliki",variable=self.view_mode,value="files",command=self.switch_view).pack(side="right")
            ttk.Radiobutton(bar,text="Terminal",variable=self.view_mode,value="terminal",command=self.switch_view).pack(side="right")
        self.log=Log(data,"gui",self.conn.descriptor.stem)
        self.send_events=queue.Queue()
        self.sender=Sender(self.conn.send,lambda k,v:self.send_events.put((k,v)))
        self.transcript=Transcript()
        self.transcript_failed=False
        self.last_poll=clock()
        self.replaying=existing is not None
        self.conn.start_poll(self.ask_host)
        self.log.emit("attach",replay=self.replaying)
        self.after(poll_delay(self.conn.events),self.poll)
    def monitor_status(self):
        if self.local:return "Lokalny PowerShell"
        ping=self.ping_monitor.result if self.ping_monitor else "Wył."
        if self.keepalive_actual is None:ka="stary silnik (10 s)"
        elif not self.keepalive_actual:ka="Wył."
        elif not self.connected:ka=f"oczekuje ({self.keepalive_actual} s)"
        else:ka=f"Wł. ({self.keepalive_actual} s)"
        return f"Ping: {ping} | Keep Alive: {ka}"
    def switch_view(self):
        if self.view_mode.get()=="files":
            if not self.connected:
                self.view_mode.set("terminal");return
            if self.files_view is None:
                try:self.conn.rpc("file_manager_capability")
                except Exception:
                    self.view_mode.set("terminal")
                    messagebox.showinfo("Pliki","Otwórz ponownie tę sesję SSH, aby uruchomić nowy silnik obsługujący menedżer plików.",parent=self);return
                self.files_view=FileManager(self.terminal_border,self)
            self.text.pack_forget()
            self.files_view.pack(fill="both",expand=True)
        else:
            if self.files_view:self.files_view.pack_forget()
            self.text.pack(fill="both",expand=True)
            self.text.focus_set()
    def sending_busy(self):return self.sender.busy()
    def set_history(self,value):
        resize_history(self.screen,value)
    def files_busy(self):
        return self.files_view is not None and self.files_view.busy
    def zoom_wheel(self,event):
        self.change_font(1 if event.delta>0 else -1)
        return "break"
    def apply_font(self,size):
        self.font_size=size
        # Zoom is presentation only: never resize the VT buffer or remote PTY.
        self.text.configure(font=("Courier New",size))
        self.text.after_idle(self.reveal_cursor)
    def reveal_cursor(self):
        if not self.text.winfo_exists():return
        if self.selecting or self.selection or self.full_selection is not None:return
        ranges=self.text.tag_ranges("cursor")
        if ranges:self.text.see(str(ranges[0]))
    def change_font(self,delta):
        size=max(8,min(32,self.font_size+delta))
        if size==self.font_size:return
        mapping=dict(self.settings.get("host_font_sizes",{}))
        mapping[self.font_key]=size
        updated=dict(self.settings,host_font_sizes=mapping)
        try:atomic_json(self.data/"appearance.json",updated)
        except OSError as e:
            messagebox.showerror("Rozmiar czcionki",str(e),parent=self)
            return
        self.settings.update(updated)
        for sibling in self.master.winfo_children():
            if isinstance(sibling,Terminal) and sibling.font_key==self.font_key:
                sibling.apply_font(size)
        self.text.focus_set()
    def set_session_color(self,color):
        self.session_banner.configure(background=color,foreground=contrast_text(color))
        self.terminal_border.configure(background=color)
    def refresh_commands(self):
        for widget in self.command_bar.winfo_children():widget.destroy()
        self.command_widgets=[]
        items=[{"label":"Wyczyść","command":"Clear-Host","enter":True}] if self.local else configured(self.settings)
        for item in items[:6]:
            b=ttk.Button(self.command_bar,text=item["label"],style="Terminal.TButton",command=lambda item=item:self.insert_command(command_text(item)),state="normal" if self.connected else "disabled")
            b.pack(side="left",padx=4,pady=3)
            self.command_widgets.append(b)
        if len(items)>6:
            more=ttk.Menubutton(self.command_bar,text="Więcej",style="Terminal.TMenubutton",state="normal" if self.connected else "disabled")
            menu=tk.Menu(more,tearoff=False)
            for item in items[6:]:menu.add_command(label=item["label"],command=lambda cmd=item["command"]:self.insert_command(cmd))
            more.configure(menu=menu)
            more.pack(side="left",padx=4,pady=3)
            self.command_widgets.append(more)
    def insert_command(self,command):
        if self.connected and not getattr(self,"replaying",False):
            self.paste_text(command)
            self.text.focus_set()
    def toggle_reconnect(self):
        try:self.conn.rpc("auto",self.auto_reconnect.get())
        except Exception as e:
            self.auto_reconnect.set(False)
            messagebox.showerror("Autołączenie",str(e),parent=self)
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
        while True:
            try:kind,value=self.send_events.get_nowait()
            except queue.Empty:break
            if kind=="sent":
                self.tx+=value
                self.note_activity("Wysyłanie danych" if self.sender.busy() else "Wysłano dane")
            else:
                self.command_activity.reset()
                self.prompt_input=False
                self.status.set(value)
                self.activity.set("Błąd wysyłania — kolejka anulowana")
        start=clock()
        gap=elapsed(self.last_poll)
        self.last_poll=start
        before=self.conn.events.qsize()
        dirty=False
        for kind,value in drain(self.conn.events):
            if kind=="data":
                value,chunks=value
                parse_start=clock()
                self.rx+=len(value)
                if not self.transcript_failed:
                    try:self.transcript.append(value)
                    except OSError as e:
                        self.transcript_failed=True
                        messagebox.showerror("Zapis odpowiedzi",f"Niepełny zapis odpowiedzi: {e}",parent=self)
                self.note_activity("Odbieranie danych")
                self.stream.feed(self.decoder.decode(value))
                line=self.screen.display[self.screen.cursor.y]
                self.command_activity.observe(line,value)
                if is_prompt(line,self.local):self.prompt_input=True
                self.cwd=directory(self.screen.display) or self.cwd
                self.log.emit("parse",chunks=chunks,ms=elapsed(parse_start),**counts(value))
                dirty=True
            elif kind=="activity":
                self.log.emit("activity_event")
                self.activity.set(value)
            elif kind=="resize":
                cols,rows=value
                self.screen.resize(lines=rows,columns=cols)
                dirty=True
            elif kind=="connected":
                self.command_activity.reset()
                self.prompt_input=False
                self.connected=True
                for widget in self.command_widgets:widget.configure(state="normal")
                self.cwd=None
                self.decoder.reset()
                self.note_activity("Połączono")
                self.status.set("PowerShell — gotowy" if self.local else "Połączono: "+self.row["host"])
                if not self.replaying:self.resize()
                self.text.focus_set()
            elif kind in ("error","fatal"):
                self.status.set(value)
                self.activity.set("Błąd połączenia: "+value)
            elif kind=="closed":
                self.command_activity.reset()
                self.prompt_input=False
                self.sender.cancel()
                self.connected=False
                for widget in self.command_widgets:widget.configure(state="disabled")
                self.activity.set("Rozłączono")
                self.status.set("Rozłączono — "+self.status.get())
        if dirty:self.render()
        if self.replaying and self.conn.events.empty():self.replaying=False
        if before or gap>100:self.log.emit("gui_poll",gap_ms=gap,ms=elapsed(start),before=before,after=self.conn.events.qsize(),dirty=dirty,pending=self.pending_render,selected=bool(self.selection),selecting=self.selecting,replay=self.replaying)
        self.after(poll_delay(self.conn.events),self.poll)
    def render(self):
        start=clock()
        if self.selecting or self.selection:
            if hasattr(self,"log"):self.log.emit("render_blocked",selecting=self.selecting,selected=bool(self.selection))
            self.pending_render=True
            return
        self.pending_render=False
        self.text.configure(state="normal")
        self.text.delete("1.0","end")
        colors={"black":"#000000","red":"#cc4444","green":"#44bb66","brown":"#d6b44b","blue":"#568be0","magenta":"#cc66cc","cyan":"#55cccc","white":"#eeeeee","brightblack":"#888888","brightred":"#ff7777","brightgreen":"#77ee88","brightbrown":"#ffee77","brightblue":"#88aaff","brightmagenta":"#ee88ee","brightcyan":"#88eeee","brightwhite":"#ffffff"}
        def color(c,default):
            return colors.get(c,("#"+c if len(c)==6 and all(x in "0123456789abcdefABCDEF" for x in c) else default))
        known_tags=set(self.text.tag_names())
        background=self.text.cget("background")
        for y in range(self.screen.lines):
            line=self.screen.buffer[y]
            visible="".join(line[x].data or " " for x in range(self.screen.columns))
            end,prompt_fg,body_fg=fallback(visible,self.settings)
            offset=0
            run=[]
            previous=None
            for x in range(self.screen.columns):
                ch=line[x]
                fg=color(ch.fg,prompt_fg if offset<end else body_fg)
                offset+=len(ch.data or " ")
                bg=color(ch.bg,background)
                if ch.reverse:fg,bg=bg,fg
                tag="c"+fg+bg
                if tag not in known_tags:
                    self.text.tag_configure(tag,foreground=fg,background=bg)
                    known_tags.add(tag)
                if previous is not None and tag!=previous:
                    self.text.insert("end","".join(run),previous)
                    run=[]
                run.append(ch.data or " ")
                previous=tag
            if run:self.text.insert("end","".join(run),previous)
            if y+1<self.screen.lines:self.text.insert("end","\n")
        cur=self.screen.cursor
        if not cur.hidden:
            pos=f"{cur.y+1}.{cur.x}"
            self.text.tag_add("cursor",pos,pos+"+1c")
            self.text.tag_raise("cursor")
        self.text.tag_raise("tf_selection")
        self.text.configure(state="disabled")
        if self.screen.history.position==self.screen.history.size:
            self.reveal_cursor()
        if hasattr(self,"log"):self.log.emit("render",ms=elapsed(start),rows=self.screen.lines,cols=self.screen.columns)
    def resize(self,event=None):
        if not self.alive or getattr(self,"replaying",False):return
        if not self.text.winfo_ismapped():return
        viewport=(self.text.winfo_width(),self.text.winfo_height())
        if min(viewport)<=1:return
        if event is not None and viewport==self.viewport_size:return
        self.viewport_size=viewport
        f=font.Font(font=self.text.cget("font"))
        cols=max(20,self.text.winfo_width()//max(1,f.measure("M"))-1)
        rows=max(5,self.text.winfo_height()//max(1,f.metrics("linespace"))-1)
        if (cols,rows)!=(self.screen.columns,self.screen.lines):
            self.screen.resize(lines=rows,columns=cols)
            try:self.conn.resize(cols,rows)
            except Exception:pass
            self.render()
    def clear_selection(self):
        self.full_selection=None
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
        self.log.emit("selection_end",selected=bool(self.selection),pending=self.pending_render)
        if not self.selection and self.pending_render:self.render()
        return "break"
    def wheel(self,e):
        self.clear_selection()
        if e.delta>0:self.screen.prev_page()
        else:self.screen.next_page()
        self.render()
        return "break"
    def key(self,e):
        if hasattr(self,"log"):self.log.emit("key",kind="enter" if e.keysym in ("Return","KP_Enter") else "other",connected=self.connected,selected=bool(self.selection),pending=self.pending_render)
        if e.keysym=="Escape" and (self.selection or self.full_selection is not None):
            self.clear_selection()
            if self.pending_render:self.render()
            return "break"
        ctrl=bool(e.state&4)
        if ctrl and e.keysym in ("plus","equal","KP_Add","minus","KP_Subtract"):
            self.change_font(-1 if e.keysym in ("minus","KP_Subtract") else 1)
            return "break"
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
        if self.connected and not self.replaying:
            # Start a new response at the first input after output/idle, not at every line of a multiline paste.
            if text not in ("\r","\n","\x03") and not self.sender.busy() and self.screen.cursor.y>=0 and not getattr(self,"input_pending",False):
                self.response_start=self.transcript.end()
                self.input_pending=True
            if "\r" in text or "\n" in text:self.input_pending=False
            self.command_activity.submit(text,self.prompt_input)
            if "\r" in text or "\n" in text:self.prompt_input=False
            self.sender.submit(text)
            self.note_activity("Wysyłanie danych")
    def copy_transcript(self):
        try:self.copy_to_clipboard(self.transcript.copy())
        except Exception as e:messagebox.showerror("Kopiowanie odpowiedzi",str(e),parent=self)
    def export_transcript(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".log",filetypes=[("Surowy zapis terminala","*.log"),("Wszystkie pliki","*.*")])
        if path:
            try:self.transcript.export(path)
            except Exception as e:messagebox.showerror("Zapis odpowiedzi",str(e),parent=self)
    def selected_text(self):
        if self.full_selection is not None:
            start,end=self.full_selection
            try:return self.transcript.copy(start,end)
            except OSError as e:
                messagebox.showerror("Kopiowanie",str(e),parent=self)
                return None
        return copy_selection(self.selection,lambda row,start,end:self.text.get(f"{row}.{start}",f"{row}.{end}"))
    def copy_to_clipboard(self,text):
        self.clipboard_clear()
        self.clipboard_append(text)
    def clipboard_text(self):
        try:return self.clipboard_get()
        except tk.TclError:return None
    def send_interrupt(self):
        self.sender.cancel()
        self.send("\x03")
    def paste_text(self,text):
        self.log.emit("paste",connected=self.connected,**counts(text))
        if not self.connected:return
        self.clear_selection()
        self.send(text)
        if self.pending_render:self.render()
    def select_all(self):
        self.set_selection("1.0",self.text.index("end-1c"))
        if not self.transcript_failed:
            self.full_selection=(self.response_start,self.transcript.end())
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
        menu.add_command(label="Kopiuj",command=lambda:self.copy_to_clipboard(self.selected_text() or name or ""),state="normal" if self.selection or self.full_selection is not None or name else "disabled")
        menu.add_command(label="Wklej",command=lambda:self.paste_text(self.clipboard_text() or ""),state="normal" if self.connected else "disabled")
        if not self.local:menu.add_command(label="Edytuj",command=lambda:self.edit_name(name),state="normal" if name and self.connected else "disabled")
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
    def detach(self):
        self.sender.close()
        self.transcript.close()
        if self.ping_monitor:self.ping_monitor.close()
        if self.files_view:self.files_view.dispose()
        self.alive=False
        self.conn.detach()
    def close(self):
        self.sender.close()
        self.transcript.close()
        if self.ping_monitor:self.ping_monitor.close()
        if self.files_view:self.files_view.dispose()
        self.alive=False
        self.conn.close()
