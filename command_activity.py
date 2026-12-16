"""Conservative shell prompt based command activity indicators."""
import re
import time
SSH=re.compile(r"^(?:\([^\r\n)]{1,80}\)\s+)?[\w.-]+@[\w.-]+:[^\r\n]*[#$]$")
PS=re.compile(r"^PS [^\r\n]*>$",re.I)

def is_prompt(line,local=False):
    return bool((PS if local else SSH).fullmatch(line.rstrip()))

class Activity:
    def __init__(self,local=False,clock=None):
        self.local=local
        self.clock=clock or time.monotonic
        self.started=None
        self.finished=None
        self.state=""
        self.returned=False
        self.linebreak=False
    def submit(self,text,at_prompt):
        if ("\r" in text or "\n" in text) and (at_prompt or self.state=="busy"):
            if self.state!="busy":
                self.started=self.clock()
                self.finished=None
            self.state="busy"
            self.returned=False
            self.linebreak=False
    def observe(self,line,raw):
        if self.state!="busy":return
        if b"\n" in raw or b"\r" in raw:self.linebreak=True
        self.returned=self.linebreak and is_prompt(line,self.local)
    def update(self,active,sending):
        if self.state=="busy" and self.returned and not sending:
            self.finished=self.clock()
            self.state="" if active else "done"
        if active and self.state=="done":self.state=""
        return self.state
    def duration(self):
        if self.started is None:return ""
        end=self.finished if self.finished is not None else self.clock()
        seconds=max(0,int(end-self.started))
        hours,rest=divmod(seconds,3600)
        minutes,seconds=divmod(rest,60)
        prefix="Czas zadania" if self.finished is None else "Ostatnie zadanie"
        return f"{prefix}: {hours:02d}:{minutes:02d}:{seconds:02d}"
    def reset(self):
        self.started=None
        self.finished=None
        self.state=""
        self.returned=False
        self.linebreak=False
