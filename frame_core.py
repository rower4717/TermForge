"""Version storage, verified packages and startup supervision. No GUI dependencies."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.request
import uuid
import zipfile

REPO = "rower4717/TermForge"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
LIMIT = 150 * 1024 * 1024
ENTRY = "TermForge-App.exe"

def version_key(v):
    if not isinstance(v, str) or not VERSION.fullmatch(v):
        raise ValueError("Nieprawidłowa wersja")
    return tuple(map(int, v.split(".")))

def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def request(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={
        "User-Agent": "TermForge-Frame/1.0", "Accept": "application/vnd.github+json"
    }), timeout=20)

def latest_release():
    with request(API) as r:
        release = json.load(r)
    v = release["tag_name"].removeprefix("v")
    version_key(v)
    name = f"TermForge-App-{v}-windows-x64.zip"
    assets = {a["name"]: a for a in release["assets"]}
    if name not in assets or name + ".sha256" not in assets:
        raise ValueError("Wydanie nie zawiera kompletnego pakietu")
    base = f"https://github.com/{REPO}/releases/download/v{v}/"
    for n in (name, name + ".sha256"):
        if assets[n]["browser_download_url"] != base + n:
            raise ValueError("Nieoczekiwany adres pakietu")
    return v, base + name, base + name + ".sha256"

def download(url, dest, limit=LIMIT, progress=None):
    with request(url) as r, open(dest, "wb") as f:
        total = 0
        try:
            expected = int(r.headers.get("Content-Length", "0"))
        except (ValueError, AttributeError):
            expected = 0
        if progress: progress(0, expected)
        while chunk := r.read(128 * 1024):
            total += len(chunk)
            if total > limit:
                raise ValueError("Przekroczono limit rozmiaru")
            f.write(chunk)
            if progress: progress(total, expected)

def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.versions = self.root / "versions"
        self.data = self.root / "data"
        self.state_path = self.root / "state.json"
        self.run = self.root / "run"
        for p in (self.versions, self.data, self.run):
            p.mkdir(parents=True, exist_ok=True)

    def valid(self, v):
        try:
            version_key(v)
            p = self.versions / v
            m = json.loads((p / "manifest.json").read_text(encoding="utf-8"))
            return m == {"version": v, "entry": ENTRY, "protocol": 1} and (p / ENTRY).is_file()
        except (ValueError, TypeError, OSError):
            return False

    def installed(self):
        return sorted((p.name for p in self.versions.iterdir() if p.is_dir() and self.valid(p.name)),
                      key=version_key, reverse=True)

    def state(self):
        if not self.state_path.exists():
            return {"active": None, "previous": None}
        raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Uszkodzony stan ramy")
        return {"active": raw.get("active"), "previous": raw.get("previous")}

    def activate(self, v):
        if not self.valid(v):
            raise ValueError("Wersja nie jest poprawnie zainstalowana")
        s = self.state()
        if s["active"] != v:
            atomic_json(self.state_path, {"active": v, "previous": s["active"]})

    def rollback(self):
        s = self.state()
        if not self.valid(s["previous"]):
            raise ValueError("Brak działającej poprzedniej wersji")
        self.activate(s["previous"])
        return s["previous"]

    def install(self, archive, expected, v):
        version_key(v)
        if not re.fullmatch(r"[a-fA-F0-9]{64}", expected) or digest(archive) != expected.lower():
            raise ValueError("Niezgodna suma SHA-256")
        target = self.versions / v
        if target.exists():
            if self.valid(v):
                return
            raise ValueError("Istnieje uszkodzony katalog wersji; nie nadpisuję go")
        stage = Path(tempfile.mkdtemp(dir=self.versions, prefix=".stage-"))
        try:
            with zipfile.ZipFile(archive) as z:
                if sum(i.file_size for i in z.infolist()) > LIMIT * 3:
                    raise ValueError("Pakiet po rozpakowaniu jest za duży")
                seen = set()
                for i in z.infolist():
                    n = i.filename
                    p = PurePosixPath(n)
                    if (not n or "\\" in n or p.is_absolute() or any(
                        part in (".", "..") or ":" in part or part.rstrip(" .") != part
                        or part.split(".")[0].upper() in {"CON","PRN","AUX","NUL", *("COM"+str(x) for x in range(1,10)), *("LPT"+str(x) for x in range(1,10))}
                        for part in p.parts) or stat.S_ISLNK(i.external_attr >> 16)):
                        raise ValueError("Niedozwolona ścieżka w ZIP")
                    if n.casefold() in seen:
                        raise ValueError("Powtórzona ścieżka w ZIP")
                    seen.add(n.casefold())
                    out = stage.joinpath(*p.parts)
                    if i.is_dir():
                        out.mkdir(parents=True, exist_ok=True)
                    else:
                        out.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(i) as src, open(out, "xb") as dst:
                            shutil.copyfileobj(src, dst)
            manifest = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))
            if manifest != {"version": v, "entry": ENTRY, "protocol": 1} or not (stage / ENTRY).is_file():
                raise ValueError("Niezgodny manifest pakietu")
            os.rename(stage, target)
        finally:
            if stage.exists():
                shutil.rmtree(stage, ignore_errors=True)

    def install_remote(self, release, progress=None):
        v, url, hash_url = release
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            p = Path(tmp) / "package.zip"
            h = Path(tmp) / "package.sha256"
            if progress: progress("Pobieranie sumy SHA-256",0,0)
            download(hash_url, h, 4096)
            download(url, p, progress=(lambda done,total: progress("Pobieranie aktualizacji",done,total)) if progress else None)
            if progress: progress("Weryfikacja i rozpakowywanie",0,0)
            self.install(p, h.read_text(encoding="ascii").split()[0], v)
        return v

    def start(self, v, timeout=20, spawn=subprocess.Popen):
        if not self.valid(v):
            raise ValueError("Nie można uruchomić wersji " + str(v))
        marker = self.run / (uuid.uuid4().hex + ".ready")
        env = dict(os.environ, TERMFORGE_DATA=str(self.data.resolve()),
                   TERMFORGE_READY=str(marker.resolve()), TERMFORGE_VERSION=v)
        proc = None
        try:
            proc = spawn([str((self.versions / v / ENTRY).resolve())],
                         cwd=str(self.versions / v), env=env)
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if proc.poll() is not None:
                    raise RuntimeError(f"Aplikacja zakończyła się z kodem {proc.returncode}")
                if marker.is_file():
                    return proc
                time.sleep(.1)
            raise RuntimeError("Brak potwierdzenia uruchomienia")
        except Exception:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            raise
        finally:
            marker.unlink(missing_ok=True)

    def start_active(self, **kwargs):
        s = self.state()
        try:
            return self.start(s["active"], **kwargs), None
        except Exception as first:
            old = s["previous"]
            if not self.valid(old) or old == s["active"]:
                raise
            proc = self.start(old, **kwargs)
            atomic_json(self.state_path, {"active": old, "previous": None})
            return proc, f"Awaria {s['active']}: {first}. Przywrócono {old}."
