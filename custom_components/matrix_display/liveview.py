"""Shared, read-only WLED live stream with bounded reconnect and frame delivery."""
import asyncio
import json
import re
import aiohttp
from .wled import normalize_host,probe

HEX=re.compile(r"[0-9a-fA-F]+")

def decode_frame(raw,width,height):
    """Accept full-resolution WLED JSON or binary L frames; reject subsampling."""
    count=width*height
    if isinstance(raw,bytes):
        if len(raw)<2 or raw[:1]!=b"L":
            return None
        if raw[1]==1:
            offset=2
            if len(raw)!=offset+count*3: return None
        elif raw[1]==2:
            offset=4
            if len(raw)<offset+count*3 or raw[2]!=width or raw[3]!=height:
                return None
        else:
            return None
        return [raw[i:i+3].hex() for i in range(offset,offset+count*3,3)]
    try:
        data=json.loads(raw)
        if not isinstance(data,dict): return None
        pixels=data.get("leds")
        if not isinstance(pixels,list) or len(pixels)!=count: return None
        if data.get("n",1)!=1: return None
        if not all(isinstance(p,str) and len(p)==6 and HEX.fullmatch(p) for p in pixels): return None
        return pixels
    except (ValueError,TypeError): return None

class LiveView:
    def __init__(self,renderer):
        self.r=renderer
        self.listeners={}
        self.task=None
        self.closed=False

    def subscribe(self,callback,fps):
        if self.closed: raise ValueError("Preview unavailable")
        token=object()
        self.listeners[token]=(callback,fps,0.)
        if self.task is None or self.task.done():
            self.task=asyncio.create_task(self.run())
        def unsubscribe():
            self.listeners.pop(token,None)
            if not self.listeners and self.task:
                self.task.cancel()
                self.task=None
        return unsubscribe

    def emit(self,data,limited=False):
        now=asyncio.get_running_loop().time()
        for token,(callback,fps,last) in list(self.listeners.items()):
            if limited and now-last<1/fps: continue
            try:
                callback(data)
                self.listeners[token]=(callback,fps,now if limited else last)
            except Exception:
                self.listeners.pop(token,None)

    async def close(self):
        self.closed=True
        self.listeners.clear()
        task=self.task
        self.task=None
        if task:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def run(self):
        delay=1
        w,h=self.r.data["width"],self.r.data["height"]
        while self.listeners and not self.closed:
            if self.r.state!="playing":
                await asyncio.sleep(.5)
                continue
            try:
                info=await probe(self.r.session,self.r.data["host"])
                if info["mac"]!=self.r.data["mac"] or (info["matrix_width"],info["matrix_height"])!=(w,h) or self.r.data.get("segment","full")!="full":
                    raise ValueError("Live preview requires matching full matrix geometry")
                async with self.r.session.ws_connect("http://"+normalize_host(self.r.data["host"])+"/ws",heartbeat=15,max_msg_size=65536) as ws:
                    await ws.send_json({"lv":True})
                    last_frame=asyncio.get_running_loop().time()
                    while self.listeners and self.r.state=="playing":
                        msg=await asyncio.wait_for(ws.receive(),timeout=5)
                        if msg.type not in (aiohttp.WSMsgType.TEXT,aiohttp.WSMsgType.BINARY): break
                        pixels=decode_frame(msg.data,w,h)
                        now=asyncio.get_running_loop().time()
                        if pixels is None and now-last_frame>5:
                            raise ValueError("No compatible full-resolution WLED pixel frame")
                        if pixels is not None:
                            last_frame=now
                            delay=1
                            self.emit({"mode":"live","width":w,"height":h,"pixels":pixels,"display":self.r.displays[self.r.current].name if self.r.current else ""},True)
            except (aiohttp.ClientError,TimeoutError,ValueError,KeyError,TypeError) as err:
                self.emit({"mode":"waiting","reason":str(err) or type(err).__name__})
                await asyncio.sleep(delay)
                delay=min(delay*2,30)
            else:
                self.emit({"mode":"waiting"})
                await asyncio.sleep(.5)
