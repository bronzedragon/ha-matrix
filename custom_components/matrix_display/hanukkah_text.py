"""WLED 16.0.1 scrolling text Cloud palette emulation (palette 7)."""
# FastLED CloudColors_p, in original index order.
CLOUD = ("0000FF",) + ("00008B",)*7 + ("0000FF","00008B","87CEEB","87CEEB","ADD8E6","FFFFFF","ADD8E6","87CEEB")
BLACK = "000000"
FRAME_MS = 150

def cloud_color(index):
    """Linear non-wrapping palette lookup; matches default solid palette blend policy."""
    # LINEARBLEND_NOWRAP remaps the byte index to 0..239.
    i = ((index & 255)*240)//256
    slot, frac = divmod(i,16)
    a,b = CLOUD[slot],CLOUD[min(slot+1,15)]
    return "".join(f"{round((int(a[k:k+2],16)*(16-frac)+int(b[k:k+2],16)*frac)/16):02X}" for k in (0,2,4))

def ribbon_pixels(ribbon, index, right=True):
    width = len(ribbon[0])
    offset = index % (width+21)
    origin = -width+offset if right else 20-offset
    color = cloud_color(index)
    out = [BLACK]*400
    for row,pattern in enumerate(ribbon):
        for column,bit in enumerate(pattern):
            x=origin+column
            if bit=="1" and 0<=x<20:
                out[(3+row)*20+x]=color
    return out
