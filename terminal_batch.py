"""Batch consecutive terminal data events without reordering control events."""
import queue
import time

def poll_delay(events):
    return 1 if not events.empty() else 40

def drain(events,limit=2048,max_bytes=16384,budget_ms=12):
    parts=[]
    size=0
    deadline=time.perf_counter()+budget_ms/1000
    for i in range(limit):
        if i and time.perf_counter()>=deadline:break
        try:kind,value=events.get_nowait()
        except queue.Empty:break
        if kind=="data":
            parts.append(value)
            size+=len(value)
            if size>=max_bytes:
                yield "data", (b"".join(parts),len(parts))
                parts=[];size=0
        else:
            if parts:
                yield "data",(b"".join(parts),len(parts))
                parts=[];size=0
            yield kind,value
    if parts:yield "data",(b"".join(parts),len(parts))
