"""Opt-in diagnostic and production playback; serialized writes and bounded restoration."""
import asyncio
import logging
from .registry import DISPLAYS, frame, encode
from .selection import ALL
from . import hebrew
from .lunar import ART, lunar_frame, phase_frame, PHASE_ORDER
from .wled import normalize_host, identity, segments, geometry

_LOGGER = logging.getLogger(__name__)
RESTORE_KEYS = ("on","bri","fx","sx","ix","pal","col","n","frz","m12","c1","c2","c3","o1","o2","o3","si","sel")

class Renderer:
    def __init__(self, session, data, changed, *, production=None, read_night=None, library_error=None, read_phase=None, southern=False):
        self.session = session
        self.data = data
        self.changed = changed
        library = production or {}
        self.library_count = len(library)
        self.library_error = library_error
        self.production = library if (data["width"],data["height"]) == (20,20) else {}
        self.displays = {**DISPLAYS, **self.production, **(ART if self.production else {})}
        self.night = "Auto"
        self.read_night = read_night or (lambda: None)
        self.read_phase = read_phase or (lambda: None)
        self.southern = southern
        self.enabled = False
        self.theme = ALL
        self.display = None
        self.duration = 20
        self.state = "idle"
        self.current = None
        self.error = None
        self.fps = 0.
        self.task = None
        self.stop_event = asyncio.Event()
        self.lock = asyncio.Lock()

    @property
    def url(self):
        return f"http://{normalize_host(self.data['host'])}/json"

    async def get(self):
        async with asyncio.timeout(10):
            async with self.session.get(self.url, allow_redirects=False) as response:
                response.raise_for_status()
                if response.status != 200:
                    raise ValueError("Unexpected WLED response")
                return await response.json(content_type=None)

    async def post(self, payload):
        async with asyncio.timeout(10):
            async with self.session.post(self.url+"/state", json=payload, allow_redirects=False) as response:
                response.raise_for_status()
                if response.status != 200:
                    raise ValueError("Unexpected WLED response")
                body = await response.json(content_type=None)
                if body.get("success") is not True:
                    raise ValueError("WLED did not acknowledge state write")

    def target(self, raw):
        info = identity(raw["info"])
        if info["mac"] != self.data["mac"]:
            raise ValueError("Controller identity changed")
        info["segments"] = segments(raw["state"],info)
        selected = self.data.get("segment","full")
        w,h = geometry(info,selected,self.data["width"],self.data["height"])
        if (w,h) != (self.data["width"],self.data["height"]):
            raise ValueError("Geometry changed; reconfigure")
        if not info["matrix_width"] or w*h > 1024:
            raise ValueError("Diagnostic writes require native 2D geometry, up to 1024 pixels")
        if selected == "full":
            matches = [s for s in info["segments"].values() if (s["x"],s["y"],s["width"],s["height"]) == (0,0,w,h)]
            if len(matches) != 1:
                raise ValueError("Full matrix requires exactly one existing full-size segment")
            sid = matches[0]["id"]
        else:
            sid = int(selected)
        seg = next(s for s in raw["state"]["seg"] if s["id"] == sid)
        if seg.get("frz") or seg.get("grp",1)!=1 or seg.get("spc",0)!=0 or seg.get("of",0)!=0 or seg.get("tp") or seg.get("mi") or seg.get("mY"):
            raise ValueError("Diagnostic renderer requires ungrouped, unfrozen, non-mirrored segment")
        if raw["info"].get("live"):
            raise ValueError("WLED realtime input active")
        return sid,seg,w,h

    async def authorize(self, enabled):
        async with self.lock:
            self.enabled = enabled
            if not enabled:
                await self._stop()
            self.changed()

    async def _stop(self):
        self.stop_event.set()
        if self.task:
            await self.task
            self.task = None

    async def stop(self):
        async with self.lock:
            await self._stop()

    async def play(self):
        if self.display is None:
            raise ValueError("Select a display first")
        await self.play_slot(self.display,self.duration)

    async def play_slot(self,key,duration,text=None):
        async with self.lock:
            if not self.enabled:
                raise ValueError("Enable renderer explicitly; stop legacy YAML playback first")
            if text is not None and (key!='text' or not isinstance(text,str) or not 1<=len(text)<=96):
                raise ValueError('Invalid notification text')
            if key not in self.displays:
                raise ValueError("Display unavailable for configured geometry")
            if key == "lunar_phase" and self.read_phase() not in PHASE_ORDER:
                raise ValueError("Moon phase unavailable; enable the native Moon integration")
            production = self.production.get(key)
            night = None
            if production and production.kind == "nightly":
                night = self.read_night() if self.night == "Auto" else self.night
                production.cycle(night)  # Reject missing/invalid night before any write.
            await self._stop()
            self.stop_event = asyncio.Event()
            self.current = key
            self.error = None
            self.state = "playing"
            self.fps = 0.
            self.changed()
            self.task = asyncio.create_task(self.run(key,duration,night,text))

    async def wait(self, seconds):
        if seconds <= 0:
            return
        try:
            await asyncio.wait_for(self.stop_event.wait(), seconds)
        except asyncio.TimeoutError:
            pass

    async def run(self, key, duration, night=None, text=None):
        snapshot = None
        wrote = False
        loop = asyncio.get_running_loop()
        try:
            raw = await self.get()
            sid,seg,w,h = self.target(raw)
            state = raw["state"]
            if state.get("live"):
                raise ValueError("Realtime playback active")
            snapshot = {k:state[k] for k in ("on","bri") if k in state}
            snapshot["tt"] = 0
            snapshot["seg"] = [{"id":sid,**{k:seg[k] for k in RESTORE_KEYS if k in seg}}]
            display = self.displays[key]
            production = self.production.get(key)
            if production and (w,h) != (20,20):
                raise ValueError("Original production artwork requires a 20 × 20 target")
            cycle = production.cycle(night) if production and not display.native else None
            if display.native:
                snapshot["seg"][0]["n"] = seg.get("n","")
                effects = raw.get("effects", [])
                fx = next((i for i,n in enumerate(effects) if "scrolling text" in n.lower()),None)
                if fx is None:
                    raise ValueError("Scrolling Text effect not advertised")
            if self.stop_event.is_set():
                return
            phase_pixels = phase_frame(self.read_phase(),w,h,self.southern) if key == "lunar_phase" else None
            # Mark before sending: timeout may mean a write actually succeeded.
            wrote = True
            # Retain the opt-in 25% development brightness and existing segment geometry.
            initial = {"id":sid,"on":True,"frz":False,"fx":0,"m12":0,"col":[[0,0,0],[0,0,0],[0,0,0]]}
            if production:
                initial["bri"] = 255
            await self.post({"on":True,"bri":64,"tt":0,"seg":[initial]})
            await self.wait(1)
            start = loop.time()
            deadline = start + duration
            if display.native:
                if not self.stop_event.is_set():
                    settings = production.native_settings if production else {"n":"MATRIX TEST","sx":128,"ix":128,"col":[[255,180,0],[0,0,0],[0,0,0]]}
                    if text is not None: settings={**settings,"n":text}
                    await self.post({"tt":0,"seg":[{"id":sid,"frz":False,"fx":fx,**settings}]})
                    await self.wait(deadline-loop.time())
            else:
                index = sent = 0
                while not self.stop_event.is_set() and loop.time()<deadline:
                    tick = loop.time()
                    if production:
                        label, seconds = cycle[index]
                        # Original WLED tokens, including sequential single-color notation.
                        pixels = encode(hebrew.pixels(sent)) if key == hebrew.KEY else production.pixels(label)
                        frame_count = len(cycle)
                    else:
                        pixels = encode(phase_pixels if phase_pixels is not None else lunar_frame(key,index,w,h) if key in ART else frame(key,index,w,h))
                        seconds = display.durations[index]
                        frame_count = len(display.durations)
                    await self.post({"tt":0,"seg":[{"id":sid,"i":pixels}]})
                    sent += 1
                    self.fps = sent/max(.001,loop.time()-start)
                    self.changed()
                    await self.wait(min(deadline-loop.time(),seconds-(loop.time()-tick)))
                    index = (index+1)%frame_count
        except Exception as err:
            self.error = str(err)
            _LOGGER.warning("Matrix diagnostic playback failed: %s",err)
        finally:
            if wrote and snapshot is not None:
                try:
                    # Recheck identity/geometry before restoring; never write to a replacement device.
                    fresh = await self.get()
                    if identity(fresh["info"])["mac"] != self.data["mac"]:
                        raise ValueError("Controller identity changed during playback")
                    await self.post(snapshot)
                except Exception as err:
                    self.error = f"{self.error or 'Playback ended'}; restore failed: {err}"
                    _LOGGER.error("Matrix state restoration failed: %s",err)
            self.state = "error" if self.error else "idle"
            self.current = None
            self.fps = 0.
            self.changed()
