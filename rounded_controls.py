"""Rounded, state-aware ttk button backgrounds with native keyboard behavior."""
import tkinter as tk
from PIL import Image,ImageDraw,ImageTk

def rounded(width,height,color,radius=6,background=None,join_bottom=False):
    scale=3
    im=Image.new("RGBA",(width*scale,height*scale),background or (0,0,0,0))
    draw=ImageDraw.Draw(im)
    draw.rounded_rectangle((0,0,width*scale-1,height*scale-1),radius=radius*scale,fill=color)
    if join_bottom:
        draw.rectangle((0,max(0,(height-radius)*scale),width*scale-1,height*scale-1),fill=color)
    return im.resize((width,height),Image.Resampling.LANCZOS)

def install_buttons(root,style,dark):
    # One element set per palette, retained for the lifetime of the root.
    if not hasattr(root,"_rounded_elements"):root._rounded_elements={}
    palettes={
        "TButton":("#3c4043","#4b5158","#30343a","#292d32") if dark else ("#e5e9ef","#d6dfe9","#c8d3df","#edf0f3"),
        "SessionSecondary.TButton":("#343a43","#454e59","#292f37","#292d34") if dark else ("#e9edf2","#dbe3eb","#ccd7e2","#f1f3f5"),
        "SessionPrimary.TButton":("#176ba5","#2184c5","#155985","#405568"),
        "SessionDanger.TButton":("#392e33","#50363c","#38262b","#292d34") if dark else ("#fce9e9","#f6d5d5","#edc0c0","#f1f3f5"),
        "Terminal.TButton":("#3c4043","#4b5158","#30343a","#292d32") if dark else ("#e5e9ef","#d6dfe9","#c8d3df","#edf0f3"),
        "Terminal.TMenubutton":("#3c4043","#4b5158","#30343a","#292d32") if dark else ("#e5e9ef","#d6dfe9","#c8d3df","#edf0f3"),
        "TMenubutton":("#3c4043","#4b5158","#30343a","#292d32") if dark else ("#e5e9ef","#d6dfe9","#c8d3df","#edf0f3")
    }
    for name,palette in palettes.items():
        key=(name,dark)
        element="TF."+name+(".Dark" if dark else ".Light")+".surface"
        if key not in root._rounded_elements:
            surface=("#292d34" if dark else "#ffffff") if name.startswith("Session") else ("#202124" if dark else "#f0f0f0")
            images=[ImageTk.PhotoImage(rounded(24,24,c,background=surface),master=root) for c in palette]
            style.element_create(element,"image",images[0],("disabled",images[3]),("pressed",images[2]),("active",images[1]),border=7,sticky="nsew")
            root._rounded_elements[key]=images
        if name.endswith("TMenubutton"):
            children=[("Menubutton.padding",{"sticky":"nsew","children":[("Menubutton.indicator",{"side":"right","sticky":""}),("Menubutton.label",{"sticky":"nsew"})]})]
        else:
            children=[("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]
        style.layout(name,[(element,{"sticky":"nsew","children":children})])
        style.configure(name,relief="flat",borderwidth=0)
        if name.startswith("Terminal."):style.configure(name,padding=(7,2))
        # Keep visible keyboard focus without a white perimeter.
        foreground="#eeeeee" if dark else "#202124"
        if name=="SessionPrimary.TButton":foreground="#ffffff"
        if name=="SessionDanger.TButton":foreground="#f18b8b" if dark else "#b42318"
        style.map(name,foreground=[("disabled","#888888"),("focus","#8ed0ff" if dark else "#145a8d") if name not in ("SessionPrimary.TButton","SessionDanger.TButton") else ("focus",foreground),("!disabled",foreground)])
