"""Pure scheduling policy. Dates and anchors supplied in local HA timezone."""
from datetime import date, datetime, time, timedelta
import random
from .schedule_config import DEFAULT_OFFSETS, migrate_windows, resolve_windows

# priority, date mode, first/last MMDD, holiday MMDD, expand, weight
RULES = {
    "Autumn": (10,"fixed",901,1130,0,False,1),
    "Christmas": (90,"fixed",1125,106,1225,False,1),
    "Easter": (70,"easter",101,1231,0,True,1),
    "Halloween": (70,"fixed",1031,1031,1031,True,1),
    "Hanukkah": (100,"hanukkah",101,1231,0,False,1),
    "Independence Day": (70,"fixed",704,704,704,True,1),
    "Memorial Day": (70,"memorial",101,1231,0,True,1),
    "New Year": (95,"fixed",1231,101,101,True,1),
    "Solar": (60,"notification",101,1231,0,False,10),
    "Spring": (10,"fixed",301,531,0,False,1),
    "St Patrick": (70,"fixed",317,317,317,True,1),
    "Summer": (10,"fixed",601,831,0,False,1),
    "Thanksgiving": (70,"thanksgiving",101,1231,0,True,1),
    "Valentine": (70,"fixed",214,214,214,True,1),
    "Winter": (10,"fixed",1201,229,0,False,1),
    "Zodiac": (30,"zodiac",101,1231,0,False,3),
}
# Migration defaults for the Christmas/New Year overlap. Values are
# airtime weights, normalized against the eligible collections at runtime.
HOLIDAY_TRANSITION = {
    1220: (85, 0, 10, 5), 1221: (85, 0, 10, 5),
    1222: (85, 0, 10, 5), 1223: (85, 0, 10, 5),
    1224: (95, 0, 5, 0), 1225: (95, 0, 5, 0),
    1226: (75, 15, 5, 5), 1227: (65, 25, 5, 5),
    1228: (50, 40, 5, 5), 1229: (35, 55, 5, 5),
    1230: (20, 70, 5, 5), 1231: (5, 90, 5, 0),
    101: (5, 90, 5, 0),
    **{day: (75, 0, 20, 5) for day in range(102, 107)},
}
TRANSITION_COLLECTIONS = ("Christmas", "New Year", "Winter", "Zodiac")

def easter(y):
    a=y%19; b,c=divmod(y,100); d,e=divmod(b,4)
    f=(b+8)//25; g=(b-f+1)//3
    h=(19*a+b-d-g+15)%30; i,k=divmod(c,4)
    l=(32+2*e+2*i-h-k)%7; m=(a+11*h+22*l)//451
    month,day=divmod(h+l-7*m+114,31)
    return date(y,month,day+1)

def holiday(y,kind,md):
    if kind=="easter": return easter(y)
    if kind=="memorial":
        d=date(y,5,31)
        return d-timedelta(days=d.weekday())
    if kind=="thanksgiving":
        d=date(y,11,1)
        return d+timedelta(days=(3-d.weekday())%7+21)
    return date(y,md//100,md%100) if md else None

def eligible(name, day, mode, night=None, zodiac=None, hanukkah_start=None):
    priority,kind,first,last,md,expand,base=RULES[name]
    if kind=="notification": return None
    if kind=="hanukkah":
        if night not in range(1,9): return None
        distance=(hanukkah_start-day).days if hanukkah_start else 999
        return (priority,20-abs(distance) if -3<=distance<=14 else base)
    mmdd=day.month*100+day.day
    # New Year anticipatory programming begins after Christmas Day, and
    # ends on January 1. Priority mode still uses its exact holiday dates.
    if name=="New Year" and not (1226<=mmdd<=1231 or mmdd==101):
        return None
    if mode!="Priority" and mmdd in HOLIDAY_TRANSITION and name in TRANSITION_COLLECTIONS:
        weight=HOLIDAY_TRANSITION[mmdd][TRANSITION_COLLECTIONS.index(name)]
        return (priority,weight) if weight and (name!="Zodiac" or zodiac) else None
    if kind=="zodiac":
        return (priority,base) if zodiac else None
    active=first<=mmdd<=last if first<=last else mmdd>=first or mmdd<=last
    dates=[holiday(y,kind,md) for y in (day.year-1,day.year,day.year+1)]
    distances=[(d-day).days for d in dates if d]
    distance=min(distances,key=abs) if distances else 999
    if kind in ("easter","memorial","thanksgiving"): active=distance==0
    near=-3<=distance<=14
    if not (active or mode!="Priority" and expand and near): return None
    if name=="Winter" and 107<=mmdd<=229 and mode!="Priority":
        return priority,17
    return priority,20-abs(distance) if near else base

def candidates(now, anchors, offsets, enabled, mode, night=None,zodiac=None,hanukkah_start=None,
               airtime_factors=None, *, windows=None, new_year_extension=True, occurrences=None):
    """Apply the existing collection policy to independently resolved windows."""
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
            rule=eligible(name,day,mode,night,zodiac,hanukkah_start)
            if not rule: continue
            priority,weight=rule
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
            if name=="New Year" and day.month==12 and day.day==31 and window=="evening":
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
