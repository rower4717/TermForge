"""Opt-in paste timing, numeric metadata only."""
import time
import json
from pathlib import Path
from collections import deque

def now():return time.perf_counter_ns()
def ms(start,end):return round((end-start)/1000000,3)

class PasteTrace:
    def __init__(self):
        self.rows=deque(maxlen=200)
        self.active=None
    def begin(self,n,when=None):
        self.active={"start":now() if when is None else when,"bytes":n,"received_bytes":0,"chunks":0,"batches":0,"parse_ms":0,"render_ms":0,"renders":0}
    def sent(self,start,end,worker):
        if self.active is None:return
        p=self.active
        p["rpc_ms"]=ms(start,end)
        p["ssh_send_ms"]=worker.get("ssh_send_ms") if isinstance(worker,dict) else None
        p["worker_received_ms"]=worker.get("worker_received_ms") if isinstance(worker,dict) else None
    def receive(self,n,start,end,chunks=1):
        if self.active is None:return
        p=self.active
        if not p["chunks"]:p["first_gui_data_ms"]=ms(p["start"],start)
        p["last_data"]=end
        p["received_bytes"]+=n;p["chunks"]+=chunks;p["batches"]+=1
        p["parse_ms"]+=ms(start,end)
    def render(self,start,end):
        if self.active is None:return
        p=self.active
        p["renders"]+=1;p["render_ms"]+=ms(start,end)
        p["last_render_ms"]=ms(p["start"],end)
    def finish(self,reason="quiet"):
        if self.active is None:return
        p=self.active;self.active=None
        row={k:v for k,v in p.items() if k not in ("start","last_data")}
        row["reason"]=reason
        row["elapsed_ms"]=ms(p["start"],now())
        self.rows.append(row)
        return row
    def tick(self):
        p=self.active
        if p is None:return None
        t=now()
        if t-p["start"]>=15_000_000_000:return self.finish("timeout")
        if "last_data" in p and t-p["last_data"]>=1_000_000_000:return self.finish()
        return None
def append_report(path,row):
    if row is None:return
    path=Path(path)
    if path.exists() and path.stat().st_size>1024*1024:
        path.replace(path.with_suffix(".old"))
    with path.open("a",encoding="utf-8") as f:f.write(json.dumps(row,ensure_ascii=True)+"\n")
