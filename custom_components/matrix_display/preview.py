"""Read-only static artwork previews."""
import base64
from .production import read_preview
from .registry import frame
from .lunar import ART,lunar_frame

async def static_preview(hass,renderer):
    key=renderer.display
    display=renderer.displays[key]
    w,h=renderer.data["width"],renderer.data["height"]
    result={"mode":"static","display":display.name,"width":w,"height":h}
    production=renderer.production.get(key)
    if production and production.preview:
        data=await hass.async_add_executor_job(read_preview,production.preview)
        result["png"]=base64.b64encode(data).decode("ascii")
    elif display.native:
        result["text"]=production.native_settings["n"] if production else "MATRIX TEST"
    elif key in ART:
        result["pixels"]=lunar_frame(key,0,w,h)
    else:
        result["pixels"]=frame(key,0,w,h)
    return result
