"""Diagnostic display registry; frames generated lazily for configured geometry."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Display:
    name: str
    durations: tuple[float, ...]
    native: bool = False

DISPLAYS = {
    "rgb": Display("RGB Color Cycle", (1.,1.,1.)),
    "address": Display("Pixel Addressing", (2.,)),
    "checker": Display("Checkerboard", (1.,1.)),
    "moving": Display("Moving Pixel", (.15,)*20),
    "timing": Display("Variable Timing", (.25,.75,2.)),
    "text": Display("Scrolling Text", (1.,), True),
}

def frame(key, index, width, height):
    """Row-major logical pixels; no physical wiring remapping."""
    black = "000000"
    colors = ("FF0000","00FF00","0000FF")
    out = []
    for y in range(height):
        for x in range(width):
            color = black
            if key == "rgb":
                color = colors[index % 3]
            elif key == "address":
                corners = {(0,0):"FF0000",(width-1,0):"00FF00",(0,height-1):"0000FF",(width-1,height-1):"FFFFFF"}
                color = corners.get((x,y),black)
            elif key == "checker":
                color = "FFFFFF" if ((x//2+y//2+index)%2) else black
            elif key == "moving":
                color = "00FFFF" if x == round(index*(width-1)/19) and y == height//2 else black
            elif key == "timing":
                color = colors[index%3] if width//4 <= x < width-width//4 and height//4 <= y < height-height//4 else black
            else:
                raise ValueError("Unknown pixel display")
            out.append(color)
    return out

def encode(pixels):
    """WLED individual LED ranges, exclusive end index."""
    result = []
    start = 0
    while start < len(pixels):
        end = start+1
        while end < len(pixels) and pixels[end] == pixels[start]:
            end += 1
        result.extend([start,end,pixels[start]])
        start = end
    return result
