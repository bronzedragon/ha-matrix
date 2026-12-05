"""Hebrew bitmap text in visual RTL order, scrolling right."""
from .registry import encode
KEY = "hanukkah_text_hebrew"
NAME = "ST Happy Hanukkah [א\"ב]"
TEXT = "חנוכה שמח!"
FRAME_MS = 120
GLYPHS = {
    "ח": ["11111","10001","10001","10001","10001","10001","10001"],
    "נ": ["00110","00010","00010","00010","00010","00010","11110"],
    "ו": ["111","001","001","001","001","001","001"],
    "כ": ["11110","00001","00001","00001","00001","00001","11110"],
    "ה": ["11111","00001","00001","10001","10001","10001","10001"],
    "ש": ["10101","10101","10101","10101","10101","01010","00100"],
    "מ": ["10110","11001","10001","10001","10001","10001","10011"],
    "!": ["1","1","1","1","1","0","1"],
    " ": ["000","000","000","000","000","000","000"],
}
WHITE = "FFFFFF"
BLUE = "2468FF"
BLACK = "000000"
RIBBON = tuple("0".join(GLYPHS[c][y] for c in reversed(TEXT)) for y in range(7))
RIBBON_WIDTH = len(RIBBON[0])
FRAME_COUNT = RIBBON_WIDTH + 21

def pixels(index):
    origin = -RIBBON_WIDTH + index % FRAME_COUNT
    out = [BLACK] * 400
    for row, pattern in enumerate(RIBBON):
        for column, bit in enumerate(pattern):
            x = origin + column
            if bit == "1" and 0 <= x < 20:
                for dy in (0, 1):
                    out[(3 + row * 2 + dy) * 20 + x] = WHITE if row < 4 else BLUE
    return out

def encoded_frames():
    return {str(i): encode(pixels(i)) for i in range(FRAME_COUNT)}
