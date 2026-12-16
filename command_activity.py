"""Conservative shell prompt based command activity indicators."""
import re
SSH=re.compile(r"^(?:\([^\r\n)]{1,80}\)\s+)?[\w.-]+@[\w.-]+:[^\r\n]*[#$]$")
PS=re.compile(r"^PS [^\r\n]*>$",re.I)

def is_prompt(line,local=False):
    return bool((PS if local else SSH).fullmatch(line.rstrip()))

class Activity:
    def __init__(self,local=False):
        self.local=local
        self.state=""
        self.returned=False
        self.linebreak=False
    def submit(self,text,at_prompt):
        if ("\r" in text or "\n" in text) and (at_prompt or self.state=="busy"):
            self.state="busy"
            self.returned=False
            self.linebreak=False
    def observe(self,line,raw):
        if self.state!="busy":return
        if b"\n" in raw or b"\r" in raw:self.linebreak=True
        self.returned=self.linebreak and is_prompt(line,self.local)
    def update(self,active,sending):
        if self.state=="busy" and self.returned and not sending:
            self.state="" if active else "done"
        if active and self.state=="done":self.state=""
        return self.state
    def reset(self):
        self.state=""
        self.returned=False
        self.linebreak=False
