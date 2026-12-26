"""Read-only native Season/Holiday discovery and isolated calendar cache."""
import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta

SEASONS = frozenset(("spring","summer","autumn","winter"))
TTL = timedelta(hours=7)
QUERY_DAYS = 368  # Covers the maximum 366-day schedule expansion plus overnight windows.

def event_names(summary):
    """Holiday combines names with semicolons; match complete names only."""
    if not isinstance(summary, str) or not summary.strip():
        return ()
    return tuple(dict.fromkeys((summary, *(s.strip() for s in summary.split(";") if s.strip()))))


def discover(entries, platform, domain):
    """Return enabled registry entities, including temporarily unavailable sources."""
    return tuple(sorted(e.entity_id for e in entries if (platform is None or e.platform==platform)
                        and e.domain==domain and not e.disabled_by))

def year_intervals(start,end):
    """HA Holiday loads only the start/end calendar years of each request.

    Split at local January 1 so every intervening year is actually queried.
    Some calendars include the end boundary; normalized records are deduped.
    """
    cursor=start
    while cursor<end:
        boundary=cursor.replace(year=cursor.year+1,month=1,day=1)
        stop=min(boundary,end)
        yield cursor,stop
        cursor=stop


def available(state):
    return state is not None and state.state not in ("unknown","unavailable")

def normalize(records):
    """Holiday calendar events are all-day; preserve exact summaries and exclusive ends."""
    if not isinstance(records,list):
        raise ValueError("Invalid calendar result")
    result=set()
    for record in records:
        try:
            summary=record["summary"]
            start=date.fromisoformat(record["start"])
            end=date.fromisoformat(record["end"])
            if isinstance(summary,str) and summary.strip() and start<end:
                result.add((summary,start.isoformat(),end.isoformat()))
        except (KeyError,TypeError,ValueError):
            continue
    return tuple(sorted(result,key=lambda row:(row[1],row[0],row[2])))

@dataclass(frozen=True)
class CachedCalendar:
    records: tuple
    fetched: datetime
    start: date
    end: date

class CalendarSources:
    def __init__(self, entries, state, events, now):
        self.entries=entries; self.state=state; self.events=events; self.now=now
        self.cache={}; self.errors={}; self.lock=asyncio.Lock(); self.closed=False

    def choices(self, platform):
        if platform not in ("season","holiday","calendar"):
            raise ValueError("Invalid provider")
        return discover(self.entries(),None if platform=="calendar" else platform,"sensor" if platform=="season" else "calendar")

    def season(self, entity_id):
        if entity_id not in self.choices("season"): return None
        state=self.state(entity_id)
        if not available(state): return None
        value=state.state.casefold()
        return value if value in SEASONS else None

    def calendar(self, entity_id, day=None):
        if entity_id not in self.choices("calendar") or not available(self.state(entity_id)):
            self.cache.pop(entity_id,None)
            return None
        cached=self.cache.get(entity_id)
        now=self.now()
        if not cached or not timedelta(0)<=now-cached.fetched<TTL:
            return None
        if day is not None and not (cached.start<=day<cached.end):
            return None
        return cached

    def records(self, entity_id, day=None):
        cached=self.calendar(entity_id,day)
        if cached is None: return None
        return [{"summary":s,"start":a,"end":b} for s,a,b in cached.records]

    def summaries(self, entity_id):
        cached=self.calendar(entity_id)
        return tuple(sorted({name for row in cached.records for name in event_names(row[0])},key=str.casefold)) if cached else ()

    def due(self, entity_id):
        cached=self.calendar(entity_id)
        return cached is None or self.now()-cached.fetched>=timedelta(hours=6)

    async def refresh(self, selected=None):
        async with self.lock:
            if self.closed: return
            registered=set(self.choices("calendar"))
            # Discovery never reads unrelated calendars. Explicitly selected
            # non-Holiday sources are permitted for manual/bulk mappings.
            ids=set(self.choices("holiday")) if selected is None else registered & set(selected)
            for key in set(self.cache)|set(self.errors):
                if key not in registered:
                    self.cache.pop(key,None); self.errors.pop(key,None)
            midnight=self.now().replace(hour=0,minute=0,second=0,microsecond=0)
            start=midnight-timedelta(days=QUERY_DAYS)
            end=midnight+timedelta(days=QUERY_DAYS+1)
            async def fetch(eid):
                if self.closed: return
                try:
                    if not available(self.state(eid)): raise ValueError("Calendar unavailable")
                    async with asyncio.timeout(60):
                        records=set()
                        for first,last in year_intervals(start,end):
                            records.update(normalize(await self.events(eid,first,last)))
                        records=tuple(sorted(records,key=lambda row:(row[1],row[0],row[2])))
                    if self.closed: return
                    self.cache[eid]=CachedCalendar(records,self.now(),start.date(),end.date())
                    self.errors.pop(eid,None)
                except Exception as err:
                    if not self.closed:
                        self.cache.pop(eid,None); self.errors[eid]=str(err)
            # Individual timeouts and failed calendars do not delay unaffected calendars.
            await asyncio.gather(*(fetch(eid) for eid in sorted(ids)))

    def close(self):
        self.closed=True; self.cache.clear(); self.errors.clear()
