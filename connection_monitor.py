"""Independent ICMP monitoring; never controls SSH lifetime."""
import subprocess,threading,time,re
INTERVALS=(15,30,60,120)
def options(row):
    def interval(key):
        try:n=int(row.get(key,30))
        except (ValueError,TypeError):n=30
        return n if n in INTERVALS else 30
    return dict(ping_enabled=row.get("ping_enabled",False) is True,
                ping_interval=interval("ping_interval"),
                keepalive_enabled=row.get("keepalive_enabled",True) is True,
                keepalive_interval=interval("keepalive_interval"))
def keepalive_seconds(row):
    o=options(row)
    return o["keepalive_interval"] if o["keepalive_enabled"] else 0
def ping_host(host):
    host=host.strip()
    if not host or host.startswith(("-","/")) or any(x.isspace() for x in host):
        return "Nieprawidłowy adres"
    try:
        p=subprocess.run(["ping.exe","-n","1","-w","3000",host],
            capture_output=True,timeout=8,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        # Windows localized output: match RTT token, not TTL or packet statistics.
        text=p.stdout.decode("oem",errors="replace")
        match=re.search(r"(?:time|czas)\s*([=<])\s*(\d+)\s*ms",text,re.I)
        if not match:
            # Other locales use an RTT field followed by ms on the reply line.
            match=re.search(r"([=<])\s*(\d+)\s*ms",text,re.I)
        if p.returncode==0 and match:
            return ("<" if match[1]=="<" else "")+match[2]+" ms"
        return "Brak odpowiedzi"
    except (OSError,subprocess.TimeoutExpired,LookupError):
        return "Brak odpowiedzi"
class PingMonitor:
    def __init__(self,host,interval,probe=ping_host):
        self.result="Oczekiwanie";self.stop=threading.Event()
        def run():
            while not self.stop.is_set():
                self.result=probe(host)
                if self.stop.wait(interval):break
        threading.Thread(target=run,daemon=True).start()
    def close(self):self.stop.set()
