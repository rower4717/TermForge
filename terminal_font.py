"""Resolve the saved font size for an SSH host."""
def font_size(settings,key):
    mapping=settings.get("host_font_sizes",{})
    if not isinstance(mapping,dict):mapping={}
    for value in (mapping.get(key),settings.get("font_size"),12):
        try:return max(8,min(32,int(value)))
        except (ValueError,TypeError,OverflowError):continue
    return 12

def global_font_settings(settings,size):
    """Apply a new default to every host, clearing previous overrides."""
    size=int(size)
    if not 8<=size<=32:raise ValueError("Rozmiar 8–32")
    return dict(settings,font_size=size,host_font_sizes={})
