"""Resolve ordinary file names using the last recognizable shell prompt."""
import posixpath
import re
PROMPT=re.compile(r"^[\w.-]+@[\w.-]+:(.*?)[#$](?:\s|$)")
def directory(lines):
    for line in reversed(lines):
        match=PROMPT.match(line)
        if match:return match.group(1)
    return None
def filename_at(line,column):
    for match in re.finditer(r"\S+",line):
        if match.start()<=column<match.end():
            return match.group().strip("'\"")
    return None
def resolve(name,cwd,home):
    if not name or "\x00" in name:return None
    if name.startswith("/"):return posixpath.normpath(name)
    if cwd=="~":cwd=home
    elif cwd and cwd.startswith("~/"):cwd=posixpath.join(home,cwd[2:])
    if not cwd or not cwd.startswith("/"):return None
    return posixpath.normpath(posixpath.join(cwd,name))
