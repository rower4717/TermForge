"""Independent SSH process; local authenticated JSON protocol."""
import base64, json, hmac, queue, secrets, socket, socketserver, subprocess, sys, os, threading, time, uuid
from pathlib import Path
from types import SimpleNamespace
from frame_core import atomic_json
from sessions import crypt
from reconnect import delay, should_retry
from connection_monitor import keepalive_seconds
from diagnostics import Log,clock,elapsed,counts

def enc(b):return base64.b64encode(b).decode("ascii")
def dec(s):return base64.b64decode(s,validate=True)
def read(f):
    b=f.readline(16*1024*1024+1)
    if not b or len(b)>16*1024*1024:raise ValueError("Invalid message")
    return json.loads(b)
def write(f,obj):
    f.write(json.dumps(obj,ensure_ascii=True).encode()+b"\n")
    f.flush()

class Engine:
    def __init__(self,data,row,password,factory=None,auto=True,log=None):
        if factory is None:
            from ssh_connection import Connection
            factory=Connection
        self.row=row
        self.log=log
        self.lock=threading.RLock()
        self.events=[]
        self.size=0
        self.state="connecting"
        self.question=None
        self.answer=False
        self.response=threading.Event()
        self.stop=threading.Event()
        self.factory,self.data,self.password=factory,data,password
        self.auto=auto
        self.ever=False
        self.fatal=False
        self.clean=False
        self.attempt=0
        self.due=None
        self.cols,self.rows=100,30
        self.conn=factory(data,self.ask)
        self.conn.keepalive_interval=keepalive_seconds(self.row)
        if self.log:self.conn.log=self.log
        self.files={}
        self.conn.connect(row["host"],int(row["port"]),row["user"],password,100,30)
        threading.Thread(target=self.collect,daemon=True).start()
    def append(self,kind,value):
        with self.lock:
            self.events.append([kind,value])
            self.size+=len(value) if isinstance(value,str) else 64
    def ask(self,host,kind,fingerprint):
        with self.lock:
            self.question=[host,kind,fingerprint]
            self.response.clear()
        return self.response.wait(120) and self.answer
    def collect(self):
        while not self.stop.is_set():
            try:kind,value=self.conn.events.get(timeout=.2)
            except queue.Empty:
                self.retry_tick()
                continue
            with self.lock:
                if kind=="connected":
                    self.state="connected";self.ever=True;self.attempt=0;self.due=None
                if kind=="fatal":self.fatal=True
                if kind=="clean_exit":self.clean=True
                if kind=="closed":self.state="closed"
                self.append(kind,enc(value) if kind=="data" else value)
                if self.log and kind!="data":self.log.emit("engine_event",kind=kind)
                if self.log and kind=="data":self.log.emit("engine_receive",bytes=len(value),queue=self.conn.events.qsize(),sequence=len(self.events))
                if kind=="closed":self.schedule()
    def schedule(self):
        if self.due is None and should_retry(self.auto,not self.stop.is_set(),self.ever,self.fatal,self.clean):
            seconds=delay(self.attempt);self.attempt+=1
            self.due=time.monotonic()+seconds
            self.append("activity",f"Ponowne połączenie za {seconds} s (próba {self.attempt})")
    def retry_tick(self):
        with self.lock:
            if self.due is None or time.monotonic()<self.due or not self.auto or self.stop.is_set():return
            self.due=None;self.fatal=False;self.clean=False;self.state="connecting"
            self.conn=self.factory(self.data,self.ask)
            self.conn.keepalive_interval=keepalive_seconds(self.row)
            if self.log:self.conn.log=self.log
            self.conn.connect(self.row["host"],int(self.row["port"]),self.row["user"],self.password,self.cols,self.rows)
    def execute(self,op,args):
        if op=="poll":
            with self.lock:return {"events":self.events[args[0]:args[0]+64],"question":self.question}
        if op=="auto":
            with self.lock:
                self.auto=bool(args[0])
                if not self.auto:self.due=None
                elif self.state=="closed":self.schedule()
            return self.auto
        if op=="info":
            with self.lock:return {"row":self.row,"state":self.state,"protocol":1,"auto":self.auto,"keepalive_interval":keepalive_seconds(self.row)}
        if op=="answer":
            with self.lock:
                self.answer=bool(args[0]);self.question=None;self.response.set()
            return None
        if op=="send":
            if self.state!="connected":raise ConnectionError("Brak SSH")
            raw=dec(args[0]);start=clock()
            if self.log:self.log.emit("engine_send_begin",**counts(raw))
            self.conn.send(raw)
            if self.log:self.log.emit("engine_send_end",ms=elapsed(start),bytes=len(raw))
            return None
        if op=="resize":
            cols,rows=map(int,args)
            if not (20<=cols<=1000 and 5<=rows<=500):raise ValueError("Invalid size")
            self.cols,self.rows=cols,rows
            self.conn.resize(cols,rows)
            self.append("resize",[cols,rows])
            return None
        if op=="close":
            self.stop.set();self.password="";self.response.set();self.conn.close();return None
        if op=="file_manager_capability":return 1
        if op=="sftp_open":
            ident=uuid.uuid4().hex
            self.files[ident]=self.conn.client.open_sftp()
            return ident
        if op=="sftp":
            ident,method,*values=args
            f=self.files[ident]
            if method=="close":
                f.close();del self.files[ident];return None
            if method=="listdir":
                return [{"name":a.filename,"mode":a.st_mode,"size":a.st_size,"mtime":a.st_mtime} for a in f.listdir_attr(values[0])]
            if method=="read_chunk":
                with f.open(values[0],"rb") as stream:
                    stream.seek(int(values[1]));return enc(stream.read(min(int(values[2]),262144)))
            if method=="create":
                with f.open(values[0],"wx"):pass
                return None
            if method=="write_chunk":
                payload=dec(values[2])
                if len(payload)>262144:raise ValueError("Chunk too large")
                with f.open(values[0],"r+b") as stream:
                    stream.seek(int(values[1]));stream.write(payload)
                return None
            if method=="read":
                with f.open(values[0],"rb") as stream:return enc(stream.read(min(int(values[1]),4*1024*1024+1)))
            if method=="write":
                with f.open(values[0],"wx") as stream:stream.write(dec(values[1]))
                return None
            if method in ("stat","lstat"):
                a=getattr(f,method)(*values)
                return {k:getattr(a,k) for k in ("st_mode","st_uid","st_gid","st_size")}
            if method in ("normalize","chown","chmod","rename","posix_rename","remove","mkdir","rmdir"):
                return getattr(f,method)(*values)
        raise ValueError("Unknown operation")

class Server(socketserver.ThreadingTCPServer):
    daemon_threads=True

def worker_main(data,ident):
    data=Path(data)
    descriptor=data.parent/"run"/("ssh-"+ident+".json")
    secret=secrets.token_hex(32)
    log=Log(data,"worker","ssh-"+ident)
    engine=None
    lock=threading.RLock()
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            nonlocal engine
            self.request.settimeout(130)
            try:
                request=read(self.rfile)
                if not hmac.compare_digest(str(request.get("token","")),secret):return
                op=request["op"];args=request.get("args",[])
                start=clock()
                with lock:
                    wait=elapsed(start)
                    if op=="start":
                        if engine is not None:raise ValueError("Already started")
                        engine=Engine(data,args[0],args[1],auto=args[2] if len(args)>2 else True,log=log);result=None
                    elif engine is None:raise ValueError("Not started")
                    else:result=engine.execute(op,args)
                write(self.wfile,{"ok":True,"result":result})
                if op!="poll" or result.get("events") or wait>20:log.emit("worker_rpc",op=op,lock_ms=wait,ms=elapsed(start),events=len(result["events"]) if op=="poll" else 0)
            except Exception as exc:
                log.emit("worker_error",error_type=type(exc).__name__)
                try:write(self.wfile,{"ok":False,"error":str(exc),"missing":isinstance(exc,FileNotFoundError)})
                except OSError:pass
    with Server(("127.0.0.1",0),Handler) as server:
        server.timeout=.25
        atomic_json(descriptor,{"port":server.server_address[1],"secret":enc(crypt(secret.encode())),"protocol":1})
        deadline=time.monotonic()+30
        try:
            while (engine is None and time.monotonic()<deadline) or (engine is not None and not engine.stop.is_set()):
                server.handle_request()
        finally:
            if engine:engine.conn.close()
            descriptor.unlink(missing_ok=True)
    return 0

class ProxyFile:
    def __init__(self,sftp,path,mode):self.sftp,self.path,self.mode=sftp,path,mode
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return dec(self.sftp.call("read",self.path,n))
    def write(self,data):return self.sftp.call("write",self.path,enc(data))

class SFTP:
    def __init__(self,connection):
        self.connection=connection
        self.ident=connection.rpc("sftp_open")
    def call(self,method,*args):return self.connection.rpc("sftp",self.ident,method,*args)
    def open(self,path,mode):return ProxyFile(self,path,mode)
    def stat(self,path):return SimpleNamespace(**self.call("stat",path))
    def lstat(self,path):return SimpleNamespace(**self.call("lstat",path))
    def __getattr__(self,name):
        if name in ("normalize","chown","chmod","rename","posix_rename","remove","close"):
            return lambda *args:self.call(name,*args)
        raise AttributeError(name)

class RemoteConnection:
    def __init__(self,descriptor):
        self.descriptor=Path(descriptor)
        config=json.loads(self.descriptor.read_text(encoding="utf-8"))
        if config["protocol"]!=1:raise ValueError("Niezgodny protokół SSH")
        self.port=config["port"]
        self.secret=crypt(dec(config["secret"]),True).decode()
        self.events=queue.Queue()
        self.sequence=0
        self.closed=threading.Event()
        self.client=self
        self.info=None
        self.log=Log(self.descriptor.parent.parent/"data","rpc",self.descriptor.stem)
    def rpc(self,op,*args):
        start=clock()
        with socket.create_connection(("127.0.0.1",self.port),timeout=10) as sock:
            sock.settimeout(120 if op in ("sftp","send") else 15)
            with sock.makefile("rwb") as f:
                write(f,{"token":self.secret,"op":op,"args":args})
                response=read(f)
        if op!="poll" or (response.get("result") or {}).get("events") or elapsed(start)>100:self.log.emit("client_rpc",op=op,ms=elapsed(start),ok=response["ok"])
        if not response["ok"]:
            if response.get("missing"):raise FileNotFoundError(response["error"])
            raise RuntimeError(response["error"])
        return response["result"]
    @classmethod
    def launch(cls,data,row,password,auto=True):
        ident=uuid.uuid4().hex
        descriptor=Path(data).parent/"run"/("ssh-"+ident+".json")
        cmd=[sys.executable] if getattr(sys,"frozen",False) else [sys.executable,str(Path(__file__).with_name("demo_app.py"))]
        env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1")
        proc=subprocess.Popen(cmd+["--ssh-worker",str(data),ident],env=env,creationflags=getattr(subprocess,"CREATE_NEW_PROCESS_GROUP",0)|getattr(subprocess,"DETACHED_PROCESS",0),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        end=time.monotonic()+15
        while not descriptor.exists():
            if proc.poll() is not None or time.monotonic()>end:raise RuntimeError("Nie uruchomiono silnika SSH")
            time.sleep(.05)
        obj=cls(descriptor)
        obj.rpc("start",row,password,auto)
        obj.info=obj.rpc("info")
        return obj
    def start_poll(self,ask):
        def work():
            while not self.closed.is_set():
                try:
                    result=self.rpc("poll",self.sequence)
                    before=self.events.qsize()
                    for kind,value in result["events"]:
                        self.sequence+=1
                        self.events.put((kind,dec(value) if kind=="data" else value))
                    if result["events"]:self.log.emit("queue_fill",before=before,after=self.events.qsize(),events=len(result["events"]),sequence=self.sequence)
                    if result["question"]:self.rpc("answer",ask(*result["question"]))
                    if not result["events"]:self.closed.wait(.08)
                except Exception as e:
                    self.log.emit("poll_error",error_type=type(e).__name__)
                    if not self.closed.is_set():
                        self.events.put(("error",str(e)));self.events.put(("closed",None))
                    break
        threading.Thread(target=work,daemon=True).start()
    def open_sftp(self):return SFTP(self)
    def send(self,data):return self.rpc("send",enc(data))
    def resize(self,cols,rows):return self.rpc("resize",cols,rows)
    def close(self):
        self.closed.set()
        try:self.rpc("close")
        except (OSError,RuntimeError):pass
    def detach(self):self.closed.set()

def discover(data):
    result=[]
    for p in (Path(data).parent/"run").glob("ssh-*.json"):
        try:
            obj=RemoteConnection(p)
            obj.info=obj.rpc("info")
            result.append(obj)
        except (OSError,ValueError,RuntimeError,KeyError):continue
    return result
