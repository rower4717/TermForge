"""Local Windows pseudoconsole adapter; no SSH or network access."""
import os,queue,threading,shutil,uuid,subprocess
from pathlib import Path

def shell_path(kind):
    if kind=="pwsh":
        return shutil.which("pwsh.exe")
    path=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    return str(path) if path.is_file() else shutil.which("powershell.exe")

class LocalConnection:
    def __init__(self,data,kind):
        from winpty import PtyProcess
        exe=shell_path(kind)
        if not exe:raise RuntimeError("Wybrany PowerShell nie jest zainstalowany.")
        self.descriptor=Path(data)/("local-"+uuid.uuid4().hex)
        self.info={"auto":False}
        self.events=queue.Queue()
        self.closed=threading.Event()
        self.proc=PtyProcess.spawn([exe,"-NoLogo"],cwd=str(Path.home()),dimensions=(30,100))
        self.events.put(("connected",None))
        self.input=queue.Queue()
        threading.Thread(target=self.writer,daemon=True).start()
    def writer(self):
        while not self.closed.is_set():
            item=self.input.get()
            if item is None:return
            try:
                if isinstance(item,tuple):self.proc.setwinsize(item[1],item[0])
                else:self.proc.write(item)
            except Exception as e:
                if not self.closed.is_set():self.events.put(("error",str(e)))
    def start_poll(self,ask):
        def read():
            try:
                while not self.closed.is_set():
                    value=self.proc.read(65536)
                    if not value:break
                    self.events.put(("data",value.encode("utf-8")))
            except EOFError:pass
            except Exception as e:
                if not self.closed.is_set():self.events.put(("error",str(e)))
            finally:
                self.events.put(("closed",None))
        threading.Thread(target=read,daemon=True).start()
    def send(self,data):
        if self.closed.is_set():raise ConnectionError("PowerShell zamknięty")
        self.input.put(data.decode("utf-8"))
    def resize(self,cols,rows):
        if not self.closed.is_set():self.input.put((cols,rows))
    def close(self):
        self.closed.set()
        self.input.put(None)
        threading.Thread(target=self._close,daemon=True).start()
    def _close(self):
        try:self.proc.close(force=True)
        except Exception:pass
    def detach(self):
        raise RuntimeError("Zamknij lokalny PowerShell przed aktualizacją.")
