"""Persistent host colors, independent of session names and ports."""
import ipaddress
import colorsys

PALETTE=("#3498db","#e67e22","#2ecc71","#9b59b6","#e74c3c","#16a085","#d4ac0d","#e84393","#64748b","#795548","#00bcd4","#8bc34a")

def host_key(host):
    host=host.strip().strip("[]")
    try:return str(ipaddress.ip_address(host))
    except ValueError:return host.lower().rstrip(".")

def host_color(host,mapping):
    key=host_key(host)
    if key in mapping:return mapping[key]
    used=set(mapping.values())
    for color in PALETTE:
        if color not in used:break
    else:
        n=len(mapping)
        while True:
            rgb=colorsys.hsv_to_rgb((n*.61803398875)%1,.65,.85)
            color="#%02x%02x%02x"%tuple(round(x*255) for x in rgb)
            if color not in used:break
            n+=1
    mapping[key]=color
    return color

def contrast_text(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    lum=sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))
    return "#ffffff" if lum<.179 else "#000000"
