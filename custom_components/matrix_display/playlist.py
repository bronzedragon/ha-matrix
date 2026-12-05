"""Native playlist and scheduler ownership. All writes use the existing Renderer."""
import asyncio
import json
from pathlib import Path
import random
from datetime import timedelta
from .schedule_rules import RULES, DEFAULT_OFFSETS, candidates, choose
from .notifications import stages

def load_playlists(production):
    if not production: return {}
    raw=json.loads(Path(__file__).with_name("playlists.json").read_text())
    names={d.name for d in production.values()}
    if raw["schema"]!=1 or set(raw["playlists"])!=set(RULES): raise ValueError("Invalid playlist catalog")
    for definition in raw["playlists"].values():
        for name,seconds in definition["slots"]:
            if (name not in names and name!="$zodiac") or not isinstance(seconds,int) or not 1<=seconds<=900:
                raise ValueError(f"Invalid playlist slot: {name}")
    return raw["playlists"]

class Playback:
    def __init__(self,renderer,library,now,anchors,providers,save=None,settings=None):
        self.r=renderer; self.library=library
        self.now=now; self.anchors=anchors; self.providers=providers
        self.save=save or (lambda:None)
        settings=settings or {}
        self.r.enabled=settings.get("renderer_enabled") is True
        self.auto=settings.get("auto") is True
        self.persist_controls=None
        self._shutdown_controls=None
        self.mode=settings.get("mode","Hybrid")
        self.offsets={**DEFAULT_OFFSETS,**settings.get("offsets",{})}
        self.enabled=set(settings.get("enabled",RULES))
        self.selected=None
        self.repeat=True; self.shuffle=False
        self.owner="idle"; self.active=None; self.position=0; self.next_display=None
        self.plan=None; self.items=[]; self.override=False
        self.task=None; self.lock=asyncio.Lock(); self.failed_key=None
        self.advance=False
        self.notice=lambda plan,displays,solar_enabled:None
        self.reserve_notice=None
        self.finish_notice=lambda:None

    def changed(self): self.r.changed()

    def settings(self):
        renderer_enabled,auto=self._shutdown_controls if self._shutdown_controls is not None else (self.r.enabled,self.auto)
        return {"mode":self.mode,"offsets":self.offsets,"enabled":sorted(self.enabled),"renderer_enabled":renderer_enabled,"auto":auto}

    async def _save_controls(self):
        if self.persist_controls is not None:
            await self.persist_controls()
        else:
            self.save()

    def slots(self,name):
        if name not in self.library: raise ValueError("Playlist unavailable")
        night,zodiac,_=self.providers()
        names={d.name:k for k,d in self.r.production.items()}
        out=[]
        for label,seconds in self.library[name]["slots"]:
            if label=="$zodiac":
                if not zodiac: raise ValueError("Current zodiac unavailable")
                label="Zodiac "+zodiac
            if label=="Hanukkah Menorah" and self.r.night=="Auto" and night not in range(1,9):
                raise ValueError("Select a valid Hanukkah night")
            if label not in names: raise ValueError(f"Display unavailable: {label}")
            out.append((names[label],seconds))
        return out

    async def _stop(self):
        task=self.task
        self.task=None
        if task:
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass
        await self.r.stop()
        self.active=None; self.position=0; self.next_display=None
        self.owner="idle"; self.changed()

    async def authorize(self,value):
        async with self.lock:
            if not value:
                self.auto=False; self.override=True
                await self._stop()
            await self.r.authorize(value)
            await self._save_controls()
            self.changed()

    async def stop(self):
        async with self.lock:
            self.override=True
            await self._stop()

    async def manual_display(self):
        async with self.lock:
            if self.r.display is None:
                self.override=True
                await self._stop()
                return
            if not self.r.enabled: raise ValueError("Enable renderer first")
            self.override=True
            await self._stop()
            await self.r.play()
            self.owner="manual"; self.changed()

    async def manual_playlist(self):
        async with self.lock:
            if self.selected is None:
                self.override=True
                await self._stop()
                return
            if not self.r.enabled: raise ValueError("Enable renderer first")
            slots=self.slots(self.selected)
            self.override=True
            await self._stop()
            self.start(self.selected,slots,"manual",None)

    def start(self,name,slots,owner,plan):
        self.owner=owner; self.active=name; self.position=0
        self.task=asyncio.create_task(self.run(name,slots,owner,plan))
        self.changed()

    async def run(self,name,slots,owner,plan):
        try:
            while True:
                order=list(slots)
                repeat=self.library[name]["repeat"] if owner=="automatic" else self.repeat
                shuffle=self.library[name]["shuffle"] if owner=="automatic" else self.shuffle
                if shuffle: random.shuffle(order)
                for index,(key,seconds) in enumerate(order):
                    if plan:
                        remaining=(plan["end"]-self.now()).total_seconds()
                        if remaining<=2: return
                        seconds=min(seconds,max(1,int(remaining)-1))
                    self.position=index+1
                    following=order[index+1] if index+1<len(order) else order[0] if repeat else None
                    self.next_display=self.r.displays[following[0]].name if following else None
                    self.advance=False
                    await self.r.play_slot(key,seconds)
                    self.changed()
                    await asyncio.shield(self.r.task)
                    if self.r.error:
                        if plan: self.failed_key=plan["key"]
                        return
                    if owner=="automatic" and self.auto and self.r.enabled and not self.override and not self.advance:
                        notice=self.notice(plan,self.r.displays,"Solar" in self.enabled)
                        if notice and self.reserve_notice:
                            try:
                                await self.reserve_notice(notice)
                            except Exception:
                                notice=None
                            if notice:
                                try:
                                    for display,duration,text in stages(notice,self.now()):
                                        if self.override or not self.auto or not self.r.enabled or self.advance or (plan["end"]-self.now()).total_seconds()<duration+2: break
                                        await self.r.play_slot(display,duration,text)
                                        await asyncio.shield(self.r.task)
                                        if self.r.error:
                                            self.failed_key=plan["key"]; return
                                finally:
                                    self.finish_notice()
                if not repeat: return
        except asyncio.CancelledError:
            raise
        except Exception as err:
            self.r.error=str(err); self.r.state="error"
            if plan: self.failed_key=plan["key"]
        finally:
            self.active=None; self.position=0; self.next_display=None
            self.owner="idle"; self.changed()

    async def next(self):
        async with self.lock:
            if self.task and not self.task.done():
                self.advance=True
                await self.r.stop()

    async def set_auto(self,value):
        async with self.lock:
            self.auto=value
            if value:
                self.override=False; self.failed_key=None
            elif self.owner=="automatic":
                await self._stop()
            await self._save_controls()
            self.changed()
        await self.evaluate()

    async def resume(self):
        async with self.lock:
            await self._stop()
            self.override=False; self.failed_key=None
        await self.evaluate()

    async def evaluate(self):
        async with self.lock:
            now=self.now()
            night,zodiac,start=self.providers()
            allowed=set(self.enabled)&set(self.library)
            self.items=candidates(now,self.anchors(now),self.offsets,allowed,self.mode,night,zodiac,start)
            previous=self.plan["key"] if self.plan else None
            plan=choose(self.items,self.mode,previous,self.r.data["mac"])
            self.plan=plan
            if self.owner=="manual" and not self.active and self.r.state!="playing": self.owner="idle"
            if not self.auto or not self.r.enabled or self.override:
                self.changed(); return
            if self.owner=="automatic" and (not plan or previous!=plan["key"] or self.task is None or self.task.done()):
                await self._stop()
            if plan and self.owner=="idle" and plan["key"]!=self.failed_key:
                try:
                    slots=self.slots(plan["name"])
                    self.start(plan["name"],slots,"automatic",plan)
                except ValueError as err:
                    self.r.error=str(err); self.failed_key=plan["key"]
            self.changed()

    async def shutdown(self):
        async with self.lock:
            if self._shutdown_controls is None:
                self._shutdown_controls=(self.r.enabled,self.auto)
            self.auto=False
            await self._stop()
            await self.r.authorize(False)
