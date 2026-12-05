"""Read-only static artwork previews."""
import base64
from .production import read_preview
from .registry import frame
from . import hebrew, hanukkah_text
from .lunar import ART,lunar_frame,phase_frame,PHASE_ORDER

async def static_preview(hass,renderer):
    key=renderer.display
    w,h=renderer.data["width"],renderer.data["height"]
    if key is None:
        return {"mode":"static","display":"None / Off","width":w,"height":h,"pixels":["000000"]*(w*h)}
    display=renderer.displays[key]
    result={"mode":"static","display":display.name,"width":w,"height":h}
    production=renderer.production.get(key)
    if key == hebrew.KEY:
        result['pixels'] = hebrew.pixels(hebrew.RIBBON_WIDTH)
        result['text'] = hebrew.TEXT
    elif production and production.name == hanukkah_text.ENGLISH_NAME:
        result['pixels'] = hanukkah_text.english_pixels(20)
        result['text'] = hanukkah_text.ENGLISH_TEXT
    elif production and production.preview:
        data=await hass.async_add_executor_job(read_preview,production.preview)
        result["png"]=base64.b64encode(data).decode("ascii")
    elif display.native:
        result["text"]=production.native_settings["n"] if production else "MATRIX TEST"
    elif key == "lunar_phase":
        phase=renderer.read_phase()
        if phase in PHASE_ORDER:
            result["pixels"]=phase_frame(phase,w,h,renderer.southern)
            result["display"]="Lunar Phase · "+phase.replace("_"," ").title()
        else:
            result["text"]="Moon phase unavailable; enable the native Moon integration"
    elif key in ART:
        result["pixels"]=lunar_frame(key,0,w,h)
    else:
        result["pixels"]=frame(key,0,w,h)
    return result
