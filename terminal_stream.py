"""Ordered input chunks and session-only, disk-backed output."""
import queue,threading,tempfile,re
from collections import deque

def chunks(text,size=8192):
    # Split Unicode characters, never UTF-8 bytes.
    for i in range(0,len(text),size):
        yield text[i:i+size].encode("utf-8")

def history_size(value):
    try:return max(2000,min(100000,int(value)))
    except (ValueError,TypeError):return 10000

class Sender:
    def __init__(self,send,report):
        self.send,self.report=send,report
        self.queue=queue.Queue()
        self.lock=threading.Lock()
        self.generation=0
        self.closed=False
        self.pending=0
        threading.Thread(target=self.run,daemon=True).start()
    def submit(self,text):
        with self.lock:
            if self.closed:return
            self.pending+=1
            self.queue.put((self.generation,text))
    def busy(self):
        with self.lock:return self.pending>0
    def cancel(self):
        with self.lock:self.generation+=1
    def close(self):
        with self.lock:
            self.closed=True
            self.generation+=1
            self.queue.put(None)
    def run(self):
        while True:
            job=self.queue.get()
            if job is None:return
            generation,text=job
            try:
                for raw in chunks(text):
                    with self.lock:
                        if self.closed or generation!=self.generation:break
                    self.send(raw)
                    self.report("sent",len(raw))
            except Exception as e:
                self.cancel()
                self.report("send_error",str(e))
            finally:
                with self.lock:self.pending-=1

# Strip common terminal control sequences for readable copying; raw export
# retains everything including cursor movement and full-screen programs.
CONTROL=re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b[@-_]")
def readable(raw):
    text=CONTROL.sub("",raw.decode("utf-8","replace"))
    return text.replace("\r\n","\n").replace("\r","\n").replace("\x00","")

class Transcript:
    def __init__(self):
        self.file=tempfile.TemporaryFile(mode="w+b")
    def append(self,raw):
        self.file.seek(0,2)
        self.file.write(raw)
    def end(self):
        return self.file.seek(0,2)
    def copy(self,start=0,end=None):
        self.file.seek(start)
        return readable(self.file.read() if end is None else self.file.read(max(0,end-start)))
    def export(self,path):
        import shutil
        self.file.seek(0)
        with open(path,"wb") as target:shutil.copyfileobj(self.file,target,1024*1024)
    def close(self):self.file.close()

def resize_history(screen,value):
    from collections import deque
    n=history_size(value)
    history=screen.history
    screen.history=history._replace(top=deque(history.top,maxlen=n),bottom=deque(history.bottom,maxlen=n),size=n,position=n)
