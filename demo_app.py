from terminal_colors import DEFAULT_COLORS,reset_colors
"""TermForge desktop application."""
import os
import sys
import json
from pathlib import Path
from dpi_support import enable_dpi, configure_scaling
from app_icon import set_icon, app_id
import tkinter as tk
from tkinter import ttk,messagebox,colorchooser
from frame_core import Store,atomic_json
from version_panel import VersionPanel
from sessions import Sessions
from appearance import apply_theme, CloseNotebook
from session_colors import host_color
from session_page import SessionCards,ConnectionForm
from terminal_font import font_size,global_font_settings
from help_page import HelpPage
from terminal import Terminal
from local_shell import LocalConnection,shell_path
from ssh_worker import discover,worker_main
from command_buttons import CommandSettings,configured
from diagnostics import report
from remote_editor import Editor
from shortcuts.defaults import build_registry

def self_test():
    from tempfile import TemporaryDirectory
    from sessions import crypt
    from remote_editor import nano_path
    import pyte
    enable_dpi()
    app_id()
    root=tk.Tk()
    set_icon(root)
    configure_scaling(root)
    root.withdraw()
    try:
        assert crypt(crypt("ąę".encode()),True)=="ąę".encode()
        with TemporaryDirectory() as d:
            s=Sessions(d)
            s.save("test","127.0.0.1",22,"root","test")
            assert s.password(s.list()[0])=="test"
        screen=pyte.Screen(80,24)
        pyte.Stream(screen).feed("test")
        assert screen.display[0].startswith("test")
        assert nano_path("nano /etc/test")=="/etc/test"
        assert build_registry()
        from terminal import Terminal
        from types import SimpleNamespace
        probe=Terminal.__new__(Terminal)
        probe.text=tk.Text(root,exportselection=False)
        probe.text.insert("1.0","abc     \\nxyz     \\n        ".replace("\\n","\n"))
        probe.text.configure(state="disabled")
        from terminal_stream import Transcript
        probe.transcript=Transcript()
        probe.transcript_failed=True
        probe.full_selection=None
        probe.selection=[]
        probe.selecting=False
        probe.pending_render=False
        probe.select_all()
        assert probe.selected_text()=="abc\nxyz"
        assert len(probe.text.tag_ranges("tf_selection"))==4
        probe.clear_selection()
        assert not probe.text.tag_ranges("tf_selection") and probe.selected_text() is None
        probe.select_all()
        probe.key(SimpleNamespace(keysym="Escape",state=0))
        assert not probe.text.tag_ranges("tf_selection")
        before=probe.text.get("1.0","end-1c")
        probe.resize=lambda *args: (_ for _ in ()).throw(AssertionError("Zoom must not resize VT"))
        probe.render=lambda: (_ for _ in ()).throw(AssertionError("Zoom must not redraw VT"))
        probe.apply_font(8)
        assert probe.text.get("1.0","end-1c")==before
        probe.apply_font(16)
        assert probe.text.get("1.0","end-1c")==before
        probe.text.tag_add("cursor","2.1","2.2")
        seen=[]
        probe.text.see=lambda index:seen.append(index)
        probe.reveal_cursor()
        assert seen==["2.1"]
        probe.transcript_failed=False
        probe.transcript.append(b"old\r\n")
        probe.transcript.append(b"new\r\n"*20000)
        probe.select_all()
        from shortcuts.ctrl_c import run as ctrl_c
        from shortcuts.ctrl_a import run as ctrl_a
        expected="old\n"+"new\n"*20000
        assert probe.selected_text()==expected
        # A selection is a fixed snapshot, even if output arrives before Ctrl+C.
        probe.transcript.append(b"later\r\n")
        copied=[]
        interrupts=[]
        probe.copy_to_clipboard=copied.append
        probe.send_interrupt=lambda:interrupts.append(True)
        ctrl_c(probe)
        assert copied==[expected] and not interrupts
        ctrl_a(probe)
        ctrl_c(probe)
        assert copied[-1]==expected+"later\n"
        probe.set_selection("1.1","1.3")
        ctrl_c(probe)
        assert copied[-1]=="bc" and not interrupts
        probe.clear_selection()
        ctrl_c(probe)
        assert interrupts==[True]
        probe.clear_selection()
        probe.transcript.close()
        probe.text.destroy()
        probe.session_banner=tk.Label(root)
        probe.terminal_border=tk.Frame(root)
        probe.set_session_color("#3498db")
        assert probe.session_banner.cget("background")=="#3498db"
        assert probe.terminal_border.cget("background")=="#3498db"
        probe.session_banner.destroy()
        probe.terminal_border.destroy()
        apply_theme(root,"Ciemny")
        assert "TF.TButton.Dark.surface" in ttk.Style(root).element_names()
        from rounded_controls import rounded
        im=rounded(24,24,"#3c4043",background="#202124")
        assert im.getpixel((0,0))[:3]==(32,33,36)
        assert im.getpixel((12,12))[:3]==(60,64,67)
        assert "TF.Terminal.TButton.Dark.surface" in ttk.Style(root).element_names()
        book=CloseNotebook(root)
        tab=ttk.Frame(book)
        book.add(tab,text="test")
        book.closable(tab,lambda:None)
        tab.session_banner=True
        book.set_color(tab,"#3498db")
        assert book.pages[str(tab)]["title"].cget("background")=="#3498db"
        assert int(book.pages[str(tab)]["frame"].cget("highlightthickness"))==0
        assert book.pages[str(tab)]["joined"]
        assert rounded(32,32,"#3498db",join_bottom=True).getpixel((0,31))==(52,152,219,255)
        second=ttk.Frame(book)
        book.add(second,text="second")
        book.set_color(second,"#e67e22")
        book.select(second)
        assert book.select()==str(second)
        assert book.pages[str(second)]["title"].cget("background")=="#e67e22"
        assert book.pages[str(tab)]["title"].cget("background")!="#3498db"
        assert not book.pages[str(tab)]["joined"]
        book.select(tab)
        assert book.pages[str(tab)]["title"].cget("background")=="#3498db"
        assert book.pages[str(second)]["title"].cget("background")!="#e67e22"
        book.select(second)
        book.forget(second)
        assert book.select()==str(tab)
        assert book.tab(tab,"text").endswith("×")
        prefs=ttk.Frame(book)
        book.add_settings(prefs)
        assert str(prefs) not in book.tabs()
        assert int(book.settings_button.cget("width"))==2
        assert ttk.Style(root).layout("SettingsGear.TButton")[0][0]=="Button.label"
        book.settings_button.invoke()
        assert book.select()==str(prefs)
        book.select(tab)
        assert book.select()==str(tab)
        apply_theme(root,"Jasny")
        cards=SessionCards(root,lambda k:None,lambda k:None,lambda:None)
        cards.populate([{"id":"a","name":"Test","host":"127.0.0.1","port":22,"user":"root"}],lambda host:"#3498db","a")
        assert "a" in cards.cards
        cards.update_status([])
        root.update_idletasks()
        card=cards.cards["a"][0]
        assert int(card.shell.cget("height"))>=card.winfo_reqheight()+18
        form=ConnectionForm(root,{k:tk.StringVar() for k in ("name","host","port","user","password")},tk.BooleanVar(),lambda:None,lambda:None,lambda:None,lambda:None)
        root.update_idletasks()
        form.measure()
        assert int(form.cget("height"))>=form.content.winfo_reqheight()+40
        form.destroy()
        cards.destroy()
        book.destroy()
        root.update_idletasks()
    finally:root.destroy()
    return 0

def main():
    if len(sys.argv)==4 and sys.argv[1]=="--ssh-worker":return worker_main(sys.argv[2],sys.argv[3])
    if "--self-test" in sys.argv:
        try:return self_test()
        except Exception:
            import traceback
            target=os.environ.get("TERMFORGE_TEST_LOG")
            if target:Path(target).write_text(traceback.format_exc(),encoding="utf-8")
            return 1
    enable_dpi()
    app_id()
    root=tk.Tk()
    set_icon(root)
    configure_scaling(root)
    if not all(os.environ.get(k) for k in ("TERMFORGE_DATA","TERMFORGE_READY","TERMFORGE_VERSION")):
        root.withdraw()
        messagebox.showerror("TermForge","Uruchom TermForge.exe.")
        root.destroy()
        return 1
    data=Path(os.environ["TERMFORGE_DATA"])
    store=Store(data.parent)
    sessions=Sessions(data)
    settings_path=data/"appearance.json"
    settings=json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
    if "command_buttons" in settings:
        migrated=configured(settings)
        if migrated != settings["command_buttons"] and len(migrated)==len(settings["command_buttons"]):
            updated=dict(settings,command_buttons=migrated)
            atomic_json(settings_path,updated)
            settings=updated
    root.title("TermForge "+os.environ["TERMFORGE_VERSION"])
    root.geometry("1000x650")
    root.minsize(720,440)
    apply_theme(root,settings.get("theme","Systemowy"))
    tabs=CloseNotebook(root)
    tabs.pack(fill="both",expand=True)
    home=ttk.Frame(tabs,padding=18)
    tabs.add(home,text="Sesje")
    home_canvas=tk.Canvas(home,highlightthickness=0,borderwidth=0,background=ttk.Style(root).lookup(".","background"))
    home_scroll=ttk.Scrollbar(home,command=home_canvas.yview)
    home_canvas.configure(yscrollcommand=home_scroll.set)
    home_canvas.pack(side="left",fill="both",expand=True)
    layout=ttk.Frame(home_canvas)
    layout_window=home_canvas.create_window(0,12,anchor="n",window=layout)
    def fit_workspace(event=None):
        width=home_canvas.winfo_width()
        height=layout.winfo_reqheight()+24
        home_canvas.coords(layout_window,width//2,12)
        home_canvas.configure(scrollregion=(0,0,width,max(height,home_canvas.winfo_height())))
        if height>home_canvas.winfo_height()+2:
            if not home_scroll.winfo_manager():home_scroll.pack(side="right",fill="y",before=home_canvas)
        elif home_scroll.winfo_manager():
            home_scroll.pack_forget();home_canvas.yview_moveto(0)
    layout.bind("<Configure>",fit_workspace)
    home_canvas.bind("<Configure>",fit_workspace)
    active=[]
    editors=[]
    color_path=data/"session-colors.json"
    try:
        host_colors=json.loads(color_path.read_text(encoding="utf-8"))
        if not isinstance(host_colors,dict):host_colors={}
        host_colors={k:v for k,v in host_colors.items() if isinstance(v,str) and len(v)==7 and v.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in v[1:])}
    except (OSError,ValueError):host_colors={}
    fields={key:tk.StringVar(value=default) for key,default in (("name",""),("host",""),("port","22"),("user","root"),("password",""))}
    remember=tk.BooleanVar(value=True)
    selected=None
    rows=[]
    def color_for(host):
        before=dict(host_colors)
        value=host_color(host,host_colors)
        if before!=host_colors:
            try:atomic_json(color_path,host_colors)
            except OSError:pass
        return value
    def reload():
        nonlocal rows
        rows=sessions.list()
        listing.populate(rows,color_for,selected)
        listing.update_status(active)
    def load(key):
        nonlocal selected
        r=next((x for x in rows if x["id"]==key),None)
        if r is None:return
        selected=key
        listing.select(key)
        for field in ("name","host","port","user"):fields[field].set(r[field])
        remember.set(bool(r.get("secret")))
        right.load_monitor(r)
        try:fields["password"].set(sessions.password(r))
        except Exception as e:
            fields["password"].set("")
            messagebox.showerror("Hasło",str(e))
    def new():
        nonlocal selected
        selected=None
        listing.select(None)
        remember.set(True)
        right.load_monitor({})
        for k,v in fields.items():v.set("22" if k=="port" else ("root" if k=="user" else ""))
    def save():
        nonlocal selected
        try:
            selected=sessions.save(fields["name"].get() or fields["host"].get(),fields["host"].get(),fields["port"].get(),fields["user"].get(),fields["password"].get() if remember.get() else "",selected,monitoring=right.monitor_values())
            reload()
        except Exception as e:messagebox.showerror("Sesja",str(e))
    def delete():
        if selected and messagebox.askyesno("Sesje","Usunąć sesję?"):
            sessions.delete(selected)
            new()
            reload()
    def connect_card(key):
        load(key)
        connect()
    listing=SessionCards(layout,load,connect_card,new)
    listing.pack(side="left",anchor="n",fill="y",padx=(0,24))
    right=ConnectionForm(layout,fields,remember,lambda:connect(),save,delete,new)
    right.pack(side="left",anchor="n")
    def fit_home(event=None):
        available=max(580,min(1060,home_canvas.winfo_width()-24))
        left_width=int((available-24)*.52)
        listing.canvas.configure(width=left_width,height=max(180,min(530,home.winfo_height()-100)))
        right.configure(width=available-24-left_width)
        fit_workspace()
    home_canvas.bind("<Configure>",fit_home,add="+")
    def color_session(term,host):
        color=color_for(host)
        tabs.set_color(term,color)
        term.set_session_color(color)
    def close_editor(editor):
        tabs.forget(editor)
        editors.remove(editor)
        editor.destroy()
    def open_editor(term,path):
        try:
            ed=Editor(tabs,term.conn,path,close_editor)
            ed.term=term
            editors.append(ed)
            tabs.add(ed,text=Path(path).name)
            tabs.select(ed)
        except Exception as e:messagebox.showerror("Edytor",str(e))
    def attach_terminal(row,password="",existing=None,local=None):
        term=Terminal(tabs,data,row,password,open_editor,settings,existing,local)
        active.append(term)
        tabs.add(term,text=row["name"] or row["host"])
        if local:
            tabs.set_color(term,"#8064c7")
            term.set_session_color("#8064c7")
        else:color_session(term,row["host"])
        def disconnect():
            if term.sending_busy() and not messagebox.askyesno("TermForge","Trwa wysyłanie tekstu. Przerwać transmisję?",parent=root):return
            if term.files_busy():
                messagebox.showinfo("Pliki","Poczekaj na zakończenie operacji plikowej.");return
            for ed in list(editors):
                if ed.term is term:
                    ed.close()
                    if ed in editors:return
            term.close()
            active.remove(term)
            tabs.forget(term)
            term.destroy()
        tabs.closable(term,disconnect)
        tabs.select(term)
    def connect():
        try:
            row={k:fields[k].get().strip() for k in ("name","host","port","user")}
            row["port"]=int(row["port"])
            row.update(right.monitor_values())
            if not row["host"] or not row["user"] or not 1<=row["port"]<=65535:raise ValueError("Uzupełnij adres, port i login.")
            attach_terminal(row,fields["password"].get())
        except Exception as e:messagebox.showerror("SSH",str(e))
    reload()
    result=0
    def can_exit():
        if any(term.sending_busy() for term in active):
            if not messagebox.askyesno("TermForge","Trwa wysyłanie tekstu. Przerwać transmisję i zamknąć?"):return False
        if any(term.files_busy() for term in active):
            messagebox.showinfo("Pliki","Poczekaj na zakończenie operacji plikowych.");return False
        if active and not messagebox.askyesno("TermForge","Zamknąć aktywne terminale?"):return False
        for ed in editors:
            if not ed.can_close():return False
        for ed in editors:ed.sftp.close()
        for term in active:term.close()
        return True
    def restart():
        nonlocal result
        for term in active:term.detach()
        result=42
        root.quit()
    update_status=tk.StringVar(value="")
    activity_status=tk.StringVar(value="Gotowy — wybierz sesję")
    transfer_status=tk.StringVar(value="")
    duration_status=tk.StringVar(value="")
    footer=ttk.Frame(root)
    footer.pack(side="bottom",fill="x",before=tabs)
    ttk.Label(footer,textvariable=activity_status).pack(side="left",padx=6)
    ttk.Label(footer,textvariable=transfer_status).pack(side="right",padx=6)
    ttk.Label(footer,textvariable=duration_status).pack(side="left",padx=8)
    update_line=ttk.Frame(root)
    ttk.Label(update_line,textvariable=update_status).pack(side="left",padx=6)
    update_bar=ttk.Progressbar(update_line,length=180)
    update_bar.pack(side="right",padx=6,pady=3)
    def refresh_activity():
        listing.update_status(active)
        current=tabs.select()
        for item in active:
            tabs.set_activity(item,item.command_activity.update(str(item)==current,item.sending_busy()))
        term=next((x for x in active if str(x)==current),None)
        if term:
            activity_status.set(term.activity.get())
            duration_status.set(term.command_activity.duration())
            transfer_status.set(term.monitor_status()+f"   |   ↑ {term.tx/1024:.1f} KB   ↓ {term.rx/1024:.1f} KB")
        else:
            activity_status.set("Edytor pliku" if any(str(x)==current for x in editors) else "Gotowy — aktywne sesje: "+str(len(active)))
            transfer_status.set("")
            duration_status.set("")
        root.after(200,refresh_activity)
    refresh_activity()
    def report_progress(stage,done,total):
        if not update_line.winfo_manager():update_line.pack(side="bottom",fill="x",before=tabs)
        update_status.set(stage)
        update_bar.stop()
        if total:
            update_bar.configure(mode="determinate",value=min(100,100*done/total))
        else:
            update_bar.configure(mode="indeterminate")
            update_bar.start(12)
    settings_page=ttk.Frame(tabs,padding=8)
    tabs.add_settings(settings_page)
    def launch_shell(kind="powershell"):
        connection=None
        try:
            connection=LocalConnection(data,kind)
            row={"name":"PowerShell 7" if kind=="pwsh" else "PowerShell","host":"Komputer lokalny","port":0,"user":""}
            attach_terminal(row,local=connection)
        except Exception as e:
            if connection:connection.close()
            messagebox.showerror("PowerShell",str(e),parent=root)
    shell_button=ttk.Button(tabs.toolbar,text=">_",width=2,style="SettingsGear.TButton",command=launch_shell)
    shell_button.pack(side="right",padx=(3,3),before=tabs.strip)
    def shell_menu(event):
        menu=tk.Menu(root,tearoff=False)
        menu.add_command(label="Windows PowerShell",command=launch_shell)
        menu.add_command(label="PowerShell 7",command=lambda:launch_shell("pwsh"),state="normal" if shell_path("pwsh") else "disabled")
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    shell_button.bind("<Button-3>",shell_menu)
    sections=ttk.Notebook(settings_page)
    sections.pack(fill="both",expand=True)
    panel=VersionPanel(sections,store,restart,report_progress)
    sections.add(panel,text="Aktualizacje")
    help_tab=None
    def show_help():
        nonlocal help_tab
        if help_tab is None:
            def close_help():
                nonlocal help_tab
                sections.forget(help_tab)
                help_tab.destroy()
                help_tab=None
                sections.select(panel)
            help_tab=HelpPage(sections,os.environ["TERMFORGE_VERSION"],settings,close_help)
            sections.add(help_tab,text="Instrukcja obsługi")
        tabs.select(settings_page)
        sections.select(help_tab)
    ttk.Button(panel,text="Instrukcja obsługi — opis funkcji",command=show_help).pack(anchor="w",pady=8)
    def allow_update(version):
        if any(term.sending_busy() for term in active):
            messagebox.showinfo("TermForge","Poczekaj na zakończenie wysyłania tekstu.");return False
        if any(term.local for term in active):
            messagebox.showinfo("TermForge","Zamknij lokalne zakładki PowerShell przed zmianą wersji. Sesje SSH pozostaną otwarte.");return False
        if any(term.files_busy() for term in active):
            messagebox.showinfo("Pliki","Poczekaj na zakończenie operacji plikowych.");return False
        if editors:
            messagebox.showinfo("TermForge","Zamknij edytory plików przed zmianą interfejsu. Sesje SSH pozostaną otwarte.")
            return False
        if active and not (store.versions/version/"live-ssh-v1").is_file():
            messagebox.showinfo("TermForge","Wybrana wersja nie obsługuje zachowania sesji SSH.")
            return False
        return True
    panel.allow_update=allow_update
    appearance=ttk.Frame(sections,padding=18)
    sections.insert(0,appearance,text="Wygląd i skróty")
    transfer_page=ttk.Frame(sections,padding=18)
    sections.add(transfer_page,text="Transmisja i historia")
    from terminal_stream import history_size
    history_lines=tk.StringVar(value=str(history_size(settings.get("history_lines",10000))))
    ttk.Label(transfer_page,text="Historia przewijania terminala (2000–100000 linii)").pack(anchor="w",pady=(0,5))
    ttk.Spinbox(transfer_page,from_=2000,to=100000,increment=1000,textvariable=history_lines,width=12).pack(anchor="w")
    def save_history():
        try:
            n=int(history_lines.get())
            if not 2000<=n<=100000:raise ValueError("Zakres: 2000–100000 linii")
            updated=dict(settings,history_lines=n)
            atomic_json(settings_path,updated)
            settings.update(updated)
            for term in active:term.set_history(n)
        except Exception as e:messagebox.showerror("Historia",str(e),parent=root)
    ttk.Button(transfer_page,text="Zapisz",command=save_history).pack(anchor="w",pady=8)
    ttk.Label(transfer_page,text="Cała historia zakładki: Ctrl+A, następnie Ctrl+C. Zaznaczenie myszą kopiuje tylko zaznaczony fragment.",wraplength=550).pack(anchor="w")
    def save_commands(items):
        updated=dict(settings,command_buttons=items)
        atomic_json(settings_path,updated)
        settings.update(updated)
        for term in active:term.refresh_commands()
    commands_page=CommandSettings(sections,settings,save_commands)
    sections.add(commands_page,text="Przyciski poleceń")
    diag=ttk.Frame(sections,padding=18)
    sections.add(diag,text="Diagnostyka")
    flag=data/"diagnostics.enabled"
    enabled=tk.BooleanVar(value=flag.exists())
    def toggle_log():
        try:
            if enabled.get():flag.touch()
            else:flag.unlink(missing_ok=True)
        except OSError as e:messagebox.showerror("Diagnostyka",str(e))
    ttk.Checkbutton(diag,text="Włącz pełne logi lokalne",variable=enabled,command=toggle_log).pack(anchor="w")
    ttk.Label(diag,text="Logi klawiatury, wklejania, SSH, kolejek, opóźnień i renderowania. Bez treści poleceń, haseł i odpowiedzi. Starsze silniki SSH nie mają logów wewnętrznych.",wraplength=620).pack(anchor="w",pady=8)
    def copy_log():
        root.clipboard_clear();root.clipboard_append(report(data) or "Brak logów")
        messagebox.showinfo("Diagnostyka","Skopiowano ostatnie 5000 zdarzeń.")
    ttk.Button(diag,text="Kopiuj logi",command=copy_log).pack(anchor="w")
    ttk.Button(diag,text="Otwórz folder logów",command=lambda:os.startfile(str(data/"diagnostics")) if (data/"diagnostics").exists() else messagebox.showinfo("Diagnostyka","Brak logów")).pack(anchor="w",pady=6)
    sections.select(appearance)
    ttk.Label(appearance,text="Ustawienia nowych sesji").pack(anchor="w")
    ttk.Label(appearance,text="Motyw programu").pack(anchor="w")
    theme=tk.StringVar(value=settings.get("theme","Systemowy"))
    ttk.Combobox(appearance,textvariable=theme,values=("Jasny","Ciemny","Systemowy"),state="readonly").pack(anchor="w",pady=6)
    auto_reconnect=tk.BooleanVar(value=settings.get("auto_reconnect",True))
    ttk.Checkbutton(appearance,text="Automatycznie połącz ponownie po utracie SSH",variable=auto_reconnect).pack(anchor="w")
    size=tk.IntVar(value=settings.get("font_size",12))
    ttk.Label(appearance,text="Domyślny rozmiar czcionki terminala (bez indywidualnego ustawienia IP)").pack(anchor="w")
    ttk.Spinbox(appearance,from_=8,to=32,textvariable=size,width=8).pack(anchor="w")
    global_box=ttk.LabelFrame(appearance,text="Rozmiar czcionki we wszystkich terminalach",padding=8)
    global_box.pack(fill="x",pady=8)
    global_size=tk.IntVar(value=settings.get("font_size",12))
    ttk.Spinbox(global_box,from_=8,to=32,textvariable=global_size,width=6).pack(side="left",padx=(0,8))
    def apply_global_font():
        try:
            updated=global_font_settings(settings,global_size.get())
            atomic_json(settings_path,updated)
            settings.update(updated)
            size.set(updated["font_size"])
            for term in active:term.apply_font(updated["font_size"])
        except Exception as e:messagebox.showerror("Rozmiar czcionki",str(e),parent=root)
    ttk.Button(global_box,text="Zastosuj do wszystkich",command=apply_global_font).pack(side="left")
    ttk.Label(appearance,text="Zastępuje wcześniejsze indywidualne rozmiary IP. Można je ponownie zmienić w terminalach.",wraplength=620).pack(anchor="w")
    def color(key):
        value=colorchooser.askcolor(settings.get(key,DEFAULT_COLORS[key]),parent=root)[1]
        if value:settings[key]=value
    def apply_terminal_colors():
        for term in active:
            term.text.configure(background=settings.get("background",DEFAULT_COLORS["background"]),foreground=settings.get("foreground",DEFAULT_COLORS["foreground"]))
            term.render()
    def restore_colors():
        if not messagebox.askyesno("Kolory terminala","Przywrócić domyślne kolory terminala? Pozostałe ustawienia pozostaną bez zmian.",parent=root):return
        try:
            updated=reset_colors(settings)
            # Save only the color reset; retain all other previously saved preferences.
            stored=json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
            atomic_json(settings_path,reset_colors(stored))
            settings.update(updated)
            apply_terminal_colors()
        except Exception as e:messagebox.showerror("Kolory terminala",str(e),parent=root)
    color_row=ttk.Frame(appearance)
    color_row.pack(anchor="w",fill="x",pady=(4,4))
    for label,key in (("Kolor tła","background"),("Kolor promptu","prompt_color"),("Kolor polecenia","command_color"),("Kolor wyniku","output_color")):
        ttk.Button(color_row,text=label,command=lambda k=key:color(k)).pack(side="left",padx=(0,5))
    ttk.Button(appearance,text="Przywróć domyślne kolory",command=restore_colors).pack(anchor="w",pady=(0,6))
    switches={}
    for k in ("ctrl_c","ctrl_v","ctrl_a","ctrl_f"):
        switches[k]=tk.BooleanVar(value=k not in settings.get("disabled",[]))
        ttk.Checkbutton(appearance,text=k.replace("_","+").upper(),variable=switches[k]).pack(anchor="w")
    def save_settings():
        try:
            n=size.get()
            if not 8<=n<=32:raise ValueError("Rozmiar 8–32")
            settings["font_size"]=n
            global_size.set(n)
            settings["auto_reconnect"]=auto_reconnect.get()
            settings["theme"]=theme.get()
            apply_theme(root,theme.get())
            home_canvas.configure(background=ttk.Style(root).lookup(".","background"))
            listing.refresh_theme()
            listing.update_status(active)
            right.refresh_theme()
            settings["disabled"]=[k for k,v in switches.items() if not v.get()]
            atomic_json(settings_path,settings)
            for term in active:
                term.text.configure(background=settings.get("background","#101010"))
                term.apply_font(font_size(settings,term.font_key))
            apply_terminal_colors()
        except Exception as e:messagebox.showerror("Ustawienia",str(e))
    ttk.Button(appearance,text="Zapisz ustawienia",command=save_settings).pack(anchor="w")
    def close():
        if not panel.busy and can_exit():root.quit()
    root.protocol("WM_DELETE_WINDOW",close)
    for existing in discover(data):
        attach_terminal(existing.info["row"],existing=existing)
    root.update_idletasks()
    root.after(200,Path(os.environ["TERMFORGE_READY"]).touch)
    root.mainloop()
    root.destroy()
    return result

if __name__=="__main__":
    raise SystemExit(main())
