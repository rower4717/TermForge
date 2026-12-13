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

def tab_marker(master,color):
    import tkinter as tk
    # Native ttk notebooks support a per-tab image, but not a per-tab background.
    # A wide color swatch remains visible under either theme and selection state.
    image=tk.PhotoImage(master=master,width=18,height=14)
    image.put(color,to=(0,0,18,14))
    return image
