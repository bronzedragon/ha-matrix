"""Native playlist and scheduler ownership. All writes use the existing Renderer."""
import asyncio
import json
from pathlib import Path
import random
from .schedule_rules import RULES, DEFAULT_OFFSETS, candidates
from .schedule_config import load_window_options, resolve_windows
from .calendar_policy import load_calendar_options, NativeSchedule
from .programming import make_plan, build_programs, current_index, skip_program, remaining, Program
from .notifications import stages
from .policy_options import load_priorities
from .showcase import load_showcase_options, eligible_showcases, build_showcase, protected_ranges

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
    def __init__(self,renderer,library,now,anchors,providers,save=None,settings=None,window_options=None,calendar_sources=None):
        self.r=renderer; self.library=library
        self.now=now; self.anchors=anchors; self.providers=providers
        self.save=save or (lambda:None)
        settings=settings or {}
        self.r.enabled=settings.get("renderer_enabled") is True
        self.auto=settings.get("auto") is True
        self.persist_controls=None
        self._shutdown_controls=None
        self.mode=settings.get("mode","Hybrid")
        legacy=settings.get("offsets",{})
        # Keep the original offsets in storage for rollback to Alpha 1.
        self.offsets={**DEFAULT_OFFSETS,**legacy} if isinstance(legacy,dict) else legacy
        self.windows,self.new_year_extension,self.window_errors=load_window_options(window_options or {},self.offsets)
        self.window_occurrences=[]
        self.calendar_sources=calendar_sources
        self.calendar_config=load_calendar_options(window_options or {})
        self.calendar_status={}
        self.priorities=load_priorities(window_options or {})
        self.showcase_enabled=settings.get("holiday_showcase_enabled") is True
        self.showcase_policies,self.showcase_errors=load_showcase_options(window_options or {})
        self.showcase_programs=[]; self.showcase_plan=None
        self.showcase_skipped=set()
        self.showcase_day=None
        self.enabled=set(settings.get("enabled",RULES))
        factors=settings.get("airtime_factors",{})
        if not isinstance(factors,dict): factors={}
        self.airtime_factors={n:(factors[n] if type(factors.get(n)) is int and
                                  1<=factors[n]<=1000 else 100)
                              for n in library if n!="Solar"}
        self.selected=None
        self.repeat=True; self.shuffle=False
        self.owner="idle"; self.active=None; self.position=0; self.next_display=None
        self.plan=None; self.items=[]; self.override=False
        self.task=None; self.lock=asyncio.Lock(); self.failed_key=None
        self.advance=False
        self.programs=[]; self.program_catalog={}; self.current_program=None
        self.pending_programming=None; self.airtime_observed={}
        self.schedule_errors={}
        self.programming_changed=lambda:None
        self.notice=lambda plan,displays,solar_enabled:None
        self.reserve_notice=None
        self.finish_notice=lambda:None

    def changed(self):
        self.r.changed()
        self.programming_changed()

    def settings(self):
        renderer_enabled,auto=self._shutdown_controls if self._shutdown_controls is not None else (self.r.enabled,self.auto)
        return {"mode":self.mode,"offsets":self.offsets,"enabled":sorted(self.enabled),"renderer_enabled":renderer_enabled,"auto":auto,
                "airtime_factors":self.airtime_factors.copy(),"holiday_showcase_enabled":self.showcase_enabled}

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
        self.current_program=None; self.pending_programming=None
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
        """Existing manual playlist playback; automatic uses the program guide."""
        try:
            while True:
                order=list(slots)
                if self.shuffle: random.shuffle(order)
                for index,(key,seconds) in enumerate(order):
                    self.position=index+1
                    following=order[index+1] if index+1<len(order) else order[0] if self.repeat else None
                    self.next_display=self.r.displays[following[0]].name if following else None
                    self.advance=False
                    await self.r.play_slot(key,seconds)
                    self.changed()
                    await asyncio.shield(self.r.task)
                    if self.r.error: return
                if not self.repeat: return
        except asyncio.CancelledError:
            raise
        except Exception as err:
            self.r.error=str(err); self.r.state="error"
        finally:
            self.active=None; self.position=0; self.next_display=None
            self.owner="idle"; self.changed()

    def _install_programming(self, plan, catalog, *, previous=None, boundary=None):
        old=self.plan
        same_window=bool(old and plan and old["window"]==plan["window"] and
                         old["start"].timestamp()==plan["start"].timestamp() and old["end"].timestamp()==plan["end"].timestamp())
        if not same_window: self.airtime_observed={}
        self.plan=plan
        self.program_catalog=catalog
        self.pending_programming=None
        if not plan:
            self.programs=[]
        elif plan.get("showcase"):
            self.programs=[p for p in self.showcase_programs if p.start.timestamp() not in self.showcase_skipped]
        elif boundary is not None and same_window:
            # Keep the part of the guide that has elapsed, and recalculate
            # remaining airtime without interrupting the completed program.
            prefix=[p for p in self.programs if p.end.timestamp()<=boundary.timestamp()]
            partial=next((p for p in self.programs if
                          p.start.timestamp()<boundary.timestamp()<p.end.timestamp()),None)
            if partial:
                prefix.append(Program(partial.collection,partial.display,partial.start,boundary))
            self.programs=prefix+build_programs(plan,catalog,start=boundary,
                                               previous=previous,aired=self.airtime_observed)
        else:
            self.programs=build_programs(plan,catalog)

    def _automatic_allowed(self):
        return self.auto and self.r.enabled and not self.override

    async def _play_notice(self,plan):
        if not self._automatic_allowed() or self.advance or plan["protected"] or plan.get("showcase"):
            return
        notice=self.notice(plan,self.r.displays,"Solar" in self.enabled)
        if not notice or not self.reserve_notice: return
        try:
            await self.reserve_notice(notice)
        except Exception:
            return
        try:
            self.current_program=None
            self.changed()
            for display,duration,text in stages(notice,self.now()):
                if not self._automatic_allowed() or self.advance or remaining(plan["end"],self.now())<duration+2:
                    break
                await self.r.play_slot(display,duration,text)
                await asyncio.shield(self.r.task)
                if self.r.error: return
        finally:
            self.finish_notice()

    async def run_programming(self):
        """Follow absolute scheduled slots, resuming at the current clock time."""
        try:
            while self.plan and self._automatic_allowed():
                plan=self.plan
                now=self.now()
                index=current_index(self.programs,now)
                if index is None:
                    if not plan.get("showcase"): return
                    following=next((p for p in self.programs if p.start.timestamp()>now.timestamp()),None)
                    if following is None: return
                    self.active=None; self.position=0; self.current_program=None
                    self.next_display=self.r.displays[following.display].name
                    self.changed()
                    # No renderer calls in the gap; ownership remains cancellable.
                    await asyncio.sleep(max(.01,min(15,remaining(following.start,now))))
                    continue
                program=self.programs[index]
                seconds=int(remaining(program.end,now))-1
                if seconds<=0:
                    await asyncio.sleep(max(.05,remaining(program.end,now)))
                    continue
                self.active=program.collection
                self.position=index+1
                self.current_program=program
                following=self.programs[index+1] if index+1<len(self.programs) else None
                self.next_display=self.r.displays[following.display].name if following else None
                self.advance=False
                started=self.now()
                await self.r.play_slot(program.display,seconds)
                self.changed()
                try:
                    # The renderer restores WLED state before the next slot.
                    # Never cancel the renderer task itself on a deadline.
                    try:
                        await asyncio.wait_for(asyncio.shield(self.r.task),
                                               timeout=max(.01,remaining(program.end,self.now())))
                    except asyncio.TimeoutError:
                        await self.r.stop()
                finally:
                    observed=max(0,min(seconds,int(remaining(self.now(),started))))
                    self.airtime_observed[program.collection]=self.airtime_observed.get(program.collection,0)+observed
                if self.r.error:
                    self.failed_key=plan["key"]; return
                while not self.advance and remaining(program.end,self.now())>0:
                    await asyncio.sleep(max(.01,min(1,remaining(program.end,self.now()))))
                self.current_program=None
                if self.pending_programming:
                    next_plan,catalog=self.pending_programming
                    self._install_programming(next_plan,catalog,previous=program.display,boundary=self.now())
                elif self.advance:
                    if plan.get("showcase"):
                        # Next skips this airing without shifting the clock guide.
                        self.showcase_skipped.add(program.start.timestamp())
                        self.programs=[p for p in self.programs if p.start.timestamp() not in self.showcase_skipped]
                    else:
                        self.programs=skip_program(self.programs,index,self.now(),plan,self.program_catalog)
                else:
                    await self._play_notice(plan)
                    if self.r.error:
                        self.failed_key=plan["key"]; return
                self.advance=False
                self.changed()
        except asyncio.CancelledError:
            raise
        except Exception as err:
            self.r.error=str(err); self.r.state="error"
            if self.plan: self.failed_key=self.plan["key"]
        finally:
            self.current_program=None; self.active=None; self.position=0; self.next_display=None
            self.owner="idle"; self.changed()

    async def next(self):
        async with self.lock:
            if self.task and not self.task.done():
                if self.owner=="automatic" and self.plan and self.plan.get("showcase") and not self.current_program: return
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

    async def set_airtime_factor(self,name,value):
        if name not in self.airtime_factors or type(value) is not int or not 1<=value<=1000:
            raise ValueError("Airtime factor must be an integer between 1 and 1000")
        async with self.lock:
            previous=self.airtime_factors[name]
            self.airtime_factors[name]=value
            try:
                await self._save_controls()
            except Exception:
                self.airtime_factors[name]=previous
                raise
        await self.evaluate()

    async def set_showcase(self,value):
        async with self.lock:
            previous=self.showcase_enabled
            self.showcase_enabled=value
            try:
                await self._save_controls()
            except Exception:
                self.showcase_enabled=previous
                raise
        await self.evaluate()

    async def update_window_options(self,options):
        """Apply a config-entry options update without reloading the renderer."""
        windows,extension,errors=load_window_options(options,self.offsets)
        calendar_config=load_calendar_options(options)
        policies,showcase_errors=load_showcase_options(options)
        priorities=load_priorities(options)
        async with self.lock:
            if (windows,extension,errors,calendar_config,policies,showcase_errors,priorities)==(self.windows,self.new_year_extension,self.window_errors,self.calendar_config,self.showcase_policies,self.showcase_errors,self.priorities):
                return
            self.windows=windows
            self.new_year_extension=extension
            self.window_errors=errors
            self.calendar_config=calendar_config
            self.showcase_policies=policies; self.showcase_errors=showcase_errors
            self.priorities=priorities
        await self.evaluate()

    async def evaluate(self):
        async with self.lock:
            now=self.now()
            night,zodiac,start=self.providers()
            allowed=set(self.enabled)&set(self.library)
            native=NativeSchedule.snapshot(self.calendar_config,self.calendar_sources,now.date())
            self.calendar_status=native.diagnostics(now.date())
            anchors=self.anchors(now)
            self.window_occurrences=resolve_windows(now,anchors,self.windows)
            self.items=candidates(now,anchors,self.offsets,allowed,self.mode,
                                  night,zodiac,start,self.airtime_factors,
                                  windows=self.windows,new_year_extension=self.new_year_extension,
                                  occurrences=self.window_occurrences,native=native,priorities=self.priorities)
            catalog={}
            self.schedule_errors={}
            for item in self.items:
                name=item["name"]
                if name in catalog or name in self.schedule_errors: continue
                try:
                    slots=self.slots(name)
                    if slots: catalog[name]=slots
                except ValueError as err:
                    self.schedule_errors[name]=str(err)
            plan=make_plan(self.items,catalog,self.mode,self.r.data["mac"])
            if self.showcase_day!=now.date():
                self.showcase_day=now.date(); self.showcase_skipped.clear()
            self.showcase_plan=None; self.showcase_programs=[]
            if self.showcase_enabled:
                names=eligible_showcases(native,now.date(),allowed,self.showcase_policies)
                showcase_catalog={}
                weights={}; priorities={}
                for name in names:
                    try:
                        showcase_catalog[name]=self.slots(name)
                    except ValueError as err:
                        self.schedule_errors[name]=str(err); continue
                    rule=native.eligible(name,now.date(),self.mode)
                    if rule:
                        _,weights[name]=rule
                        priorities[name]=self.priorities[name]
                        if self.mode!="Priority": weights[name]*=self.airtime_factors.get(name,100)/100
                if self.mode=="Priority" and priorities:
                    names=[max(priorities,key=lambda n:(priorities[n],n))]
                self.showcase_plan,self.showcase_programs=build_showcase(
                    now,names,self.showcase_policies,showcase_catalog,weights,priorities,
                    self.r.data["mac"],self.window_occurrences,protected_ranges(
                        now,self.window_occurrences,native,self.mode,allowed,anchors,start,self.new_year_extension))
                if self.showcase_plan:
                    # Candle-night and NYE protections trump even a replacement showcase.
                    protected=[i for i in self.items if i["protected"]]
                    protected_plan=make_plan(protected,catalog,"Hybrid",self.r.data["mac"])
                    if protected_plan:
                        plan=protected_plan
                    elif plan is None or self.showcase_plan["behavior"]=="replace":
                        plan=self.showcase_plan
                        catalog=showcase_catalog
            old_key=self.plan["key"] if self.plan else None
            new_key=plan["key"] if plan else None
            running=self.owner=="automatic" and self.task is not None and not self.task.done()
            if self.owner=="manual" and not self.active and self.r.state!="playing": self.owner="idle"
            if old_key!=new_key:
                # Ordinary weight edits take effect at the next program
                # boundary. A removed collection, protected change, or window
                # change takes effect immediately.
                if (running and self._automatic_allowed() and self.current_program and
                    plan and self.plan and not plan.get("showcase") and not self.plan.get("showcase") and self.current_program.collection in plan["weights"] and
                    self.plan["window"]==plan["window"] and self.plan["start"].timestamp()==plan["start"].timestamp() and
                    self.plan["end"].timestamp()==plan["end"].timestamp() and self.plan["protected"]==plan["protected"] and
                    (not plan["protected"] or self.plan["weights"].keys()==plan["weights"].keys())):
                    self.pending_programming=(plan,catalog)
                    self.changed(); return
                if running or self.owner=="automatic": await self._stop()
                self._install_programming(plan,catalog)
            elif self.pending_programming:
                self.pending_programming=None
            if not self._automatic_allowed():
                self.changed(); return
            if self.owner=="automatic" and (self.task is None or self.task.done()):
                await self._stop()
            if plan and self.owner=="idle" and plan["key"]!=self.failed_key:
                if current_index(self.programs,now) is not None or (plan.get("showcase") and any(p.start.timestamp()>now.timestamp() for p in self.programs)):
                    self.owner="automatic"
                    self.task=asyncio.create_task(self.run_programming())
            self.changed()

    async def shutdown(self):
        async with self.lock:
            if self._shutdown_controls is None:
                self._shutdown_controls=(self.r.enabled,self.auto)
            self.auto=False
            await self._stop()
            await self.r.authorize(False)
