"""TermForge application mark, generated at build time."""
from pathlib import Path
import sys
import ctypes

def set_icon(root):
    path=Path(getattr(sys,"_MEIPASS",Path(__file__).parent))/"termforge.ico"
    if path.is_file():
        root.iconbitmap(default=str(path))

def app_id():
    if sys.platform=="win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TermForge.Desktop")

def generate():
    from PIL import Image,ImageDraw
    im=Image.new("RGBA",(256,256),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((8,8,248,248),radius=44,fill="#182433",outline="#45677d",width=8)
    d.rounded_rectangle((34,47,222,210),radius=18,fill="#0b121b")
    d.line([(65,84),(112,128),(65,172)],fill="#61e6ae",width=16,joint="curve")
    d.rounded_rectangle((128,158,192,174),radius=7,fill="#f3f6fa")
    im.save("termforge.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
if __name__=="__main__":
    generate()
