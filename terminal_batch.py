"""Batch consecutive terminal data events without reordering control events."""
import queue

def drain(events,limit=100,max_bytes=262144):
    parts=[]
    size=0
    for _ in range(limit):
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
