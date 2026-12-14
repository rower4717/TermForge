"""Session metadata and Windows credential encryption (current user DPAPI)."""
import base64
import ctypes
from ctypes import wintypes
import json
import uuid
from pathlib import Path
from frame_core import atomic_json
from connection_monitor import options

class Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

def crypt(raw, decrypt=False):
    buf = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
    inp = Blob(len(raw), buf)
    out = Blob()
    lib = ctypes.WinDLL("crypt32", use_last_error=True)
    fn = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(inp), None, None, None, None, 1, ctypes.byref(out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        free = ctypes.windll.kernel32.LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(out.pbData)

class Sessions:
    def __init__(self, data, protector=crypt):
        self.path = Path(data) / "sessions-v1.json"
        self.protect = protector
    def list(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []
    def save(self, name, host, port, user, password, sid=None, monitoring=None):
        name, host, user = name.strip(), host.strip(), user.strip()
        port = int(port)
        if not name or not host or not user or not 1 <= port <= 65535:
            raise ValueError("Uzupełnij nazwę, adres, port i login.")
        if any(c.isspace() for c in host):
            raise ValueError("Nieprawidłowy adres hosta.")
        sid = sid or uuid.uuid4().hex
        rows = [r for r in self.list() if r["id"] != sid]
        rows.append(dict(id=sid,name=name,host=host,port=port,user=user,
                         secret=base64.b64encode(self.protect(password.encode())).decode() if password else ""))
        rows[-1].update(options(monitoring or {}))
        atomic_json(self.path, rows)
        return sid
    def password(self, row):
        return self.protect(base64.b64decode(row["secret"]), True).decode() if row["secret"] else ""
    def delete(self, sid):
        atomic_json(self.path, [r for r in self.list() if r["id"] != sid])
