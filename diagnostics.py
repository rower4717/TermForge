"""Local opt-in structured diagnostics. No terminal content or credentials."""
import os,time,json,threading
from pathlib import Path
from collections import deque
from datetime import datetime,timezone
def clock():return time.perf_counter_ns()
def elapsed(start):return round((clock()-start)/1e6,3)
def counts(value):
    if isinstance(value,str):value=value.encode("utf-8")
    return dict(bytes=len(value),cr=value.count(b"\r"),lf=value.count(b"\n"),crlf=value.count(b"\r\n"),ends_cr=value.endswith(b"\r"),ends_lf=value.endswith(b"\n"))
class Log:
    def __init__(self,data,component,session):
        self.data=Path(data);self.component=component;self.session=session
        self.path=self.data/"diagnostics"/f"{component}-{os.getpid()}-{session}.jsonl"
        self.flag=self.data/"diagnostics.enabled"
        self.lock=threading.Lock()
        self.pending=deque(maxlen=20000)
        self.dropped=0
        self.running=False
        self.enabled=False
        self.checked=0
    def emit(self,event,**fields):
        try:
            current=clock()
            if current-self.checked>250_000_000:
                self.enabled=self.flag.exists();self.checked=current
            if not self.enabled:return
            row=dict(utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),tick_ns=current,component=self.component,session=self.session,event=event,**fields)
            with self.lock:
                if len(self.pending)==self.pending.maxlen:self.dropped+=1
                self.pending.append(row)
                if not self.running:
                    self.running=True
                    threading.Thread(target=self.flush_loop,daemon=True).start()
        except Exception:pass
    def flush_loop(self):
        while True:
            time.sleep(.15)
            with self.lock:
                rows=list(self.pending);self.pending.clear()
                dropped=self.dropped;self.dropped=0
                if not rows:
                    self.running=False;return
            try:
                self.path.parent.mkdir(exist_ok=True)
                if self.path.exists() and self.path.stat().st_size>4*1024*1024:
                    self.path.replace(self.path.with_suffix(".old"))
                with self.path.open("a",encoding="utf-8") as f:
                    if dropped:f.write(json.dumps({"event":"diagnostic_drop","count":dropped})+"\n")
                    f.writelines(json.dumps(row,separators=(",",":"))+"\n" for row in rows)
            except OSError:pass
def report(data):
    folder=Path(data)/"diagnostics"
    rows=[]
    for p in folder.glob("*"):
        if p.suffix not in (".jsonl",".old"):continue
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                try:rows.append(json.loads(line))
                except ValueError:pass
        except OSError:pass
    rows.sort(key=lambda r:r.get("tick_ns",0))
    return "\n".join(json.dumps(r,separators=(",",":")) for r in rows[-5000:])
