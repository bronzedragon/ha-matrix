"""Read-only Lunar Astronomy event normalization and pixel artwork."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math

NAMES="wolf snow worm pink flower strawberry buck sturgeon corn hunters beaver cold".split()
SPECIAL=("blue_moon","supermoon","harvest_moon","hunters_moon","lunar_eclipse","total_lunar_eclipse")
FILTERS=("named_moon",)+tuple("named_"+n for n in NAMES)+SPECIAL

@dataclass(frozen=True)
class Notice:
    event_id: str
    display: str
    instant: datetime
    filters: tuple
    title: str | None=None

def timestamp(value):
    d=datetime.fromisoformat(value.replace("Z","+00:00"))
    if d.utcoffset() is None: raise ValueError("Naive timestamp")
    return d.astimezone(timezone.utc)

def parse_event(record):
    a=json.loads(record["description"])
    eid=a["event_id"]
    if not isinstance(eid,str) or not eid: raise ValueError("Missing event ID")
    tags=set(a["tags"])
    if "lunar_eclipse" in tags:
        t=timestamp(a["local_visibility_start"])
        intervals=a.get("visible_intervals",[])
        if not any(timestamp(b)>timestamp(x) for x,b in intervals): return []
        total=(a.get("totality_visible") is True and a.get("local_eclipse_type")=="total" and "total_lunar_eclipse" in tags and float(a.get("visible_totality_seconds",0))>0 and any(timestamp(b)>timestamp(x) for x,b in a.get("totality_intervals",[])))
        return [Notice(eid,"lunar_total" if total else "lunar_partial",t,("total_lunar_eclipse" if total else "lunar_eclipse",))]
    if "named_moon" not in tags: return []
    t=timestamp(record["start"])
    name=a["name_key"]
    if name not in NAMES: raise ValueError("Invalid moon name")
    result=[Notice(eid,"lunar_hunters" if name=="hunters" else "lunar_named",t,("named_moon","named_"+name),("Hunter's" if name=="hunters" else name.title())+" Moon")]
    for tag,key in (("blue_moon","lunar_blue"),("supermoon","lunar_super"),("harvest_moon","lunar_harvest"),("hunters_moon","lunar_hunters")):
        if tag in tags: result.append(Notice(eid,key,t,(tag,)))
    return result

def eligible(records,now,enabled):
    result={}
    for n in records:
        days=(n.instant.astimezone(now.tzinfo).date()-now.date()).days
        if -3<=days<=14 and all(k in enabled for k in n.filters):
            result[(n.event_id,n.display)]=n
    return sorted(result.values(),key=lambda n:(n.instant,n.event_id,n.display))

@dataclass(frozen=True)
class LunarDisplay:
    name: str
    durations: tuple
    native: bool=False

ART={key:LunarDisplay(name,(seconds,)*count) for key,name,count,seconds in (
    ("lunar_named","Lunar Named Full Moon",12,1.),
    ("lunar_blue","Lunar Blue Moon",12,1.),
    ("lunar_super","Lunar Supermoon",12,1.),
    ("lunar_harvest","Lunar Harvest Moon",20,.75),
    ("lunar_hunters","Lunar Hunter's Moon",12,1.),
    ("lunar_partial","Lunar Partial Eclipse",24,1.),
    ("lunar_total","Lunar Total Eclipse",24,1.),
)}
def lunar_frame(key,index,width,height):
    scale=min(width,height)/20
    radius=(8.5 if key=="lunar_super" else 7.)*scale
    cx=(width-1)/2; cy=(height-1)/2
    if key=="lunar_harvest": cy+=(19-index)*.55*scale
    result=[]
    for y in range(height):
        for x in range(width):
            dx=x-cx; dy=y-cy; distance=math.hypot(dx,dy)
            if distance>radius: result.append("000000"); continue
            shade=.78+.22*math.sqrt(max(0,1-(distance/radius)**2))
            rgb=(210,219,230)
            if key=="lunar_blue": rgb=(65,135,255)
            if key in ("lunar_harvest","lunar_hunters"): rgb=(255,175,63)
            if key in ("lunar_partial","lunar_total"):
                phase=1-abs(index-11.5)/11.5
                offset=radius*(2.3-phase*(2.3 if key=="lunar_total" else 1.4))
                if math.hypot(dx-offset,dy)<radius*1.1:
                    rgb=(155,48,23) if key=="lunar_total" and phase>.84 else (24,25,30)
            if (int(x/scale)*7+int(y/scale)*11)%19==0: shade*=.76
            result.append("".join(f"{int(c*shade):02X}" for c in rgb))
    return result
