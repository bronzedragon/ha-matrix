"""Pure scheduling policy. Dates and anchors supplied in local HA timezone."""
from datetime import date, datetime, time, timedelta
import random
from .schedule_config import DEFAULT_OFFSETS, migrate_windows, resolve_windows

from .calendar_policy import PRIORITIES as RULES, NativeSchedule, load_calendar_options

def candidates(now, anchors, offsets, enabled, mode, night=None,zodiac=None,hanukkah_start=None,
               airtime_factors=None, *, windows=None, new_year_extension=True, occurrences=None, native=None, priorities=None):
    """Apply explicitly mapped native calendar policy to resolved windows."""
    if native is None:
        native=NativeSchedule(load_calendar_options({}),None,{})
    result=[]
    if occurrences is None:
        occurrences=resolve_windows(now,anchors,migrate_windows(offsets) if windows is None else windows)
    instant=now.timestamp()
    for occurrence in occurrences:
        # Holiday selection belongs to the civil date on which the block
        # actually starts, even if a solar offset crosses midnight.
        day=occurrence.start.date()
        window=occurrence.name
        for name in sorted(enabled):
            rule=native.eligible(name,day,mode,night,zodiac,hanukkah_start)
            if not rule: continue
            priority,weight=rule
            if priorities: priority=priorities.get(name,priority)
            if airtime_factors and mode!="Priority":
                weight=weight*airtime_factors.get(name,100)/100
            start,end=occurrence.start,occurrence.end
            protected=False
            if name=="Hanukkah":
                setting=anchors.get(day,(None,None))[1]
                if window!="evening" or setting is None: continue
                # An overnight window keeps the correct candle count after
                # midnight, but cannot borrow a different night's artwork.
                if hanukkah_start is not None:
                    if (day-hanukkah_start).days+1!=night: continue
                elif day!=now.date(): continue
                start=max(start,setting,key=datetime.timestamp); protected=True
            if name=="New Year" and native.new_year_eve(day,mode) and window=="evening":
                if new_year_extension:
                    extension=datetime.combine(day+timedelta(days=1),time(1),tzinfo=now.tzinfo)
                    end=max(end,extension,key=datetime.timestamp)
                protected=True
            if start.timestamp()<=instant<end.timestamp():
                result.append({"name":name,"window":window,"start":start,"end":end,
                               "priority":priority,"weight":weight,"protected":protected,
                               "key":f"{occurrence.anchor_day}:{window}:{name}"+(f":{night}" if name=="Hanukkah" else f":{zodiac}" if name=="Zodiac" else "")})
    return result

def choose(items,mode,previous=None,seed=""):
    protected=[x for x in items if x["protected"]]
    pool=protected if mode=="Hybrid" and protected else items
    if not pool: return None
    if mode=="Priority" or mode=="Hybrid" and protected:
        return max(pool,key=lambda x:(x["priority"],x["key"]))
    for item in pool:
        if item["key"]==previous: return item
    pool=sorted(pool,key=lambda x:x["key"])
    # Stable across reloads with the same candidate pool.
    rng=random.Random(seed+"|"+min(x["key"].rsplit(":",1)[0] for x in pool))
    return rng.choices(pool,weights=[x["weight"] for x in pool],k=1)[0]
