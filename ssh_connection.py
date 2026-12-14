"""SSH transport: verified host keys, interactive PTY, SFTP."""
import base64
import hashlib
import queue
import threading
import paramiko
from diagnostics import clock,elapsed,counts

class HostRejected(paramiko.SSHException):
    pass

class VerifyHost(paramiko.MissingHostKeyPolicy):
    def __init__(self, path, ask):
        self.path, self.ask = path, ask
    def missing_host_key(self, client, hostname, key):
        fp = base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")
        if not self.ask(hostname, key.get_name(), "SHA256:" + fp):
            raise HostRejected("Klucz hosta nie został zaakceptowany")
        client.get_host_keys().add(hostname, key.get_name(), key)
        client.save_host_keys(str(self.path))

class Connection:
    def __init__(self, data, ask):
        self.data, self.ask = data, ask
        self.client = paramiko.SSHClient()
        self.channel = None
        self.log=None
        self.keepalive_interval=30
        self.events = queue.Queue()
        self.closed = threading.Event()
    def connect(self, host, port, user, password, cols=80, rows=24):
        def worker():
            try:
                path = self.data / "known_hosts"
                if path.exists():
                    self.client.load_host_keys(str(path))
                self.client.set_missing_host_key_policy(VerifyHost(path,self.ask))
                self.events.put(("activity","Łączenie SSH / uwierzytelnianie"))
                self.client.connect(host, port=port, username=user, password=password or None,
                                    look_for_keys=not bool(password), allow_agent=not bool(password),
                                    timeout=12, auth_timeout=20, banner_timeout=15)
                if self.closed.is_set():
                    return
                self.events.put(("activity","Otwieranie terminala zdalnego"))
                self.client.get_transport().set_keepalive(self.keepalive_interval)
                self.channel = self.client.invoke_shell(term="xterm-256color",width=cols,height=rows)
                self.events.put(("connected", None))
                while not self.closed.is_set():
                    start=clock()
                    chunk = self.channel.recv(65536)
                    if self.log:self.log.emit("ssh_recv",ms=elapsed(start),bytes=len(chunk))
                    if not chunk:
                        if self.channel.exit_status_ready() and self.channel.recv_exit_status()==0:
                            self.events.put(("clean_exit",None))
                        break
                    self.events.put(("data", chunk))
            except Exception as e:
                if not self.closed.is_set():
                    self.events.put(("fatal" if isinstance(e,(paramiko.AuthenticationException,paramiko.BadHostKeyException,HostRejected)) else "error", str(e)))
            finally:
                self.client.close()
                self.events.put(("closed", None))
        threading.Thread(target=worker, daemon=True).start()
    def send(self, data):
        if self.channel and not self.closed.is_set():
            start=clock()
            self.channel.sendall(data)
            if self.log:self.log.emit("ssh_send",ms=elapsed(start),**counts(data))
        else:
            raise ConnectionError("Brak aktywnego kanału SSH")
    def resize(self, cols, rows):
        if self.channel and not self.channel.closed:
            self.channel.resize_pty(width=cols,height=rows)
    def close(self):
        self.closed.set()
        self.client.close()
