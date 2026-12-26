"""Optional integration adapters; never write to the renderer."""
import asyncio
from datetime import datetime,timedelta
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util
from .calendar_sources import CalendarSources
from .policy_options import NoticePolicy
from .lunar import FILTERS,parse_event,eligible
from .notifications import SOLAR_FILTERS,solar_events,lunar_events,choose,clean_history

DOMAINS=("sun","zodiac","jewish_calendar","solar_astronomy","moon","lunar_astronomy","season","holiday")
SIGNS=set("aries taurus gemini cancer leo virgo libra scorpio sagittarius capricorn aquarius pisces".split())
PHASES=set("new_moon waxing_crescent first_quarter waxing_gibbous full_moon waning_gibbous last_quarter waning_crescent".split())

async def get_calendar_events(hass,eid,start,end):
    response=await hass.services.async_call("calendar","get_events",{"entity_id":eid,"start_date_time":start.isoformat(),"end_date_time":end.isoformat()},blocking=True,return_response=True)
    records=response[eid]["events"]
    if not isinstance(records,list): raise ValueError("Invalid calendar result")
    return records

class Providers:
    def __init__(self,hass,changed,settings):
        self.hass=hass; self.changed=changed
        self.enabled=set(settings.get("lunar_filters",FILTERS))
        self.lunar_on=settings.get("lunar_on",True)
        self.lunar=[]; self.solar=[]; self.holidays=[]
        self.fresh={}; self.errors={}; self.lock=asyncio.Lock()
        self.save=lambda:None
        self.persist=None
        self.solar_on=settings.get('solar_on',True)
        self.solar_filters=set(settings.get('solar_filters',SOLAR_FILTERS))
        self.last_notice=clean_history(settings.get('notification_history',{}),dt_util.utcnow())
        self.active_notice=None
        self.closed=False
        self.native_status=lambda:{}
        self.notice_policy=NoticePolicy()
        self.calendar_sources=CalendarSources(lambda:er.async_get(hass).entities.values(),
            hass.states.get,self.events,dt_util.now)

    def states(self,platform,domain):
        for e in sorted(er.async_get(self.hass).entities.values(),key=lambda e:e.entity_id):
            if e.platform==platform and e.domain==domain and not e.disabled_by:
                s=self.hass.states.get(e.entity_id)
                if s and s.state not in ("unknown","unavailable"): yield s

    def state(self,platform,allowed):
        return next((s.state.lower() for s in self.states(platform,"sensor") if s.state.lower() in allowed),None)

    @property
    def zodiac(self): return self.state("zodiac",SIGNS)
    @property
    def moon(self): return self.state("moon",PHASES)

    def fresh_for(self,key):
        return key in self.fresh and dt_util.utcnow()-self.fresh[key]<timedelta(hours=7) and any(self.states(key,"calendar"))

    def start_date(self):
        if not self.fresh_for("jewish_calendar"): return None
        today=dt_util.now().date()
        dates=set(self.holidays)
        starts=sorted(d-timedelta(days=1) for d in dates if d-timedelta(days=1) not in dates and all(d+timedelta(days=i) in dates for i in range(8)))
        return next((d for d in starts if d<=today<=d+timedelta(days=8)),next((d for d in starts if d>=today),None))

    def night(self):
        start=self.start_date()
        if start is None: return None
        now=dt_util.now()
        try:
            sunset=get_astral_event_date(self.hass,"sunset",now.date())
        except ValueError:
            return None
        if sunset is None: return None
        n=(now.date()-start).days+int(now>=dt_util.as_local(sunset))
        return n if 1<=n<=8 else None

    def scheduler(self):
        zodiac=self.zodiac
        return self.night(),zodiac.title() if zodiac else None,self.start_date()

    async def events(self,eid,start,end):
        return await get_calendar_events(self.hass,eid,start,end)

    async def refresh(self):
        async with self.lock:
            if self.closed: return
            now=dt_util.now()
            midnight=now.replace(hour=0,minute=0,second=0,microsecond=0)
            for key in ("jewish_calendar","solar_astronomy","lunar_astronomy"):
                try:
                    ids=[s.entity_id for s in self.states(key,"calendar")]
                    if key=="solar_astronomy":
                        ids=[i for i in ids if "global" not in i and ("local" in i or "events" in i)]
                    if not ids: raise ValueError("Provider calendar unavailable")
                    start=midnight-timedelta(days=12 if key=="jewish_calendar" else 4)
                    end=midnight+timedelta(days=380 if key=="jewish_calendar" else 15)
                    records=[]
                    for eid in ids:
                        async with asyncio.timeout(60):
                            records.extend(await self.events(eid,start,end))
                    if key=="jewish_calendar":
                        days=[]
                        for r in records:
                            label=r.get("summary","").casefold()
                            if not any(x in label for x in ("chanukah","hanukkah","chanukkah","hanukah")): continue
                            if len(r["start"])!=10: continue
                            first=datetime.fromisoformat(r["start"]).date()
                            last=datetime.fromisoformat(r["end"]).date()
                            days.extend(first+timedelta(days=i) for i in range(min(8,max(0,(last-first).days))))
                        self.holidays=days
                    elif key=="lunar_astronomy":
                        notices=[]
                        for r in records:
                            try: notices.extend(parse_event(r))
                            except (ValueError,KeyError,TypeError,AttributeError,OverflowError): continue
                        self.lunar=notices
                    else:
                        self.solar=[r for r in records if r.get("summary") in ("March Equinox","June Solstice","September Equinox","December Solstice","Perihelion","Aphelion","Local solar eclipse (partial)","Local solar eclipse (annular)","Local solar eclipse (total)")]
                    self.fresh[key]=dt_util.utcnow(); self.errors.pop(key,None)
                except Exception as err:
                    self.errors[key]=str(err); self.fresh.pop(key,None)
            if not self.closed: self.changed()

    async def refresh_calendar_sources(self,selected=None):
        if not self.closed:
            await self.calendar_sources.refresh(selected)
            if not self.closed: self.changed()

    def lunar_candidates(self):
        if not self.lunar_on or not self.fresh_for("lunar_astronomy"): return []
        return eligible(self.lunar,dt_util.now(),self.enabled)

    def settings(self):
        return {"lunar_on":self.lunar_on,"lunar_filters":sorted(self.enabled),
                "solar_on":self.solar_on,"solar_filters":sorted(self.solar_filters),
                "notification_history":clean_history(self.last_notice,dt_util.utcnow())}

    def events_pending(self,displays,solar_enabled=True):
        events=lunar_events(self.lunar_candidates())
        if solar_enabled and self.solar_on and self.fresh_for("solar_astronomy"):
            events.extend(solar_events(self.solar,displays,self.solar_filters))
        return events

    def notice(self,plan,displays,solar_enabled=True):
        return choose(self.events_pending(displays,solar_enabled),dt_util.now(),self.last_notice,plan,displays,policy=self.notice_policy)

    async def reserve(self,event):
        now=dt_util.utcnow()
        self.last_notice=clean_history(self.last_notice,now)
        self.last_notice[event.key]=now.isoformat()
        try:
            if self.persist is None: raise RuntimeError("Notification storage unavailable")
            await self.persist()
        except Exception:
            self.last_notice.pop(event.key,None)
            raise
        self.active_notice=event.title
        self.changed()

    def finish_notice(self):
        self.active_notice=None
        self.changed()

    def diagnostics(self):
        sun=self.hass.states.get("sun.sun")
        available={"sun":bool(sun and sun.state not in ("unknown","unavailable")),"zodiac":bool(self.zodiac),"moon":bool(self.moon)}
        available.update({k:self.fresh_for(k) for k in DOMAINS if k in ("jewish_calendar","solar_astronomy","lunar_astronomy")})
        native=self.native_status()
        available["season"]=native.get("season",{}).get("status")=="ready"
        available["holiday"]=any(v.get("status")=="ready" for v in native.get("holidays",{}).values())
        start=self.start_date(); night=self.night()
        return {"registered_providers":len(DOMAINS),"available_providers":sum(available.values()),"current_zodiac":self.zodiac,"moon_phase":self.moon,"hanukkah_start_date":start.isoformat() if start else None,"hanukkah_night":night or 0,"hanukkah_candle_count":night+1 if night else 0,"hanukkah_days_until":max(0,(start-dt_util.now().date()).days) if start else None,"upcoming_solar_events":len(self.solar) if self.fresh_for("solar_astronomy") else 0,"upcoming_lunar_events":len(self.lunar_candidates()),"available":available}
