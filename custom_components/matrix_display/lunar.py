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
    ("lunar_phase","Lunar Phase",1,1.),
    ("lunar_named","Lunar Named Full Moon",12,1.),
    ("lunar_blue","Lunar Blue Moon",12,1.),
    ("lunar_super","Lunar Supermoon",12,1.),
    ("lunar_harvest","Lunar Harvest Moon",20,.75),
    ("lunar_hunters","Lunar Hunter's Moon",12,1.),
    ("lunar_partial","Lunar Partial Eclipse",24,1.),
    ("lunar_total","Lunar Total Eclipse",24,1.),
)}
# Original stylized near-side terrain; not a scientific albedo map.
TERRAIN = (
    "00000000000000000000",
    "00000056665555000000",
    "00004556643355550000",
    "00045544322234555000",
    "00444332222234455500",
    "04433223322334454550",
    "04322233344334434550",
    "43222345554333223455",
    "43223356654332223455",
    "43322345654332223345",
    "54332233344343322345",
    "55443322234454433445",
    "56554332234554334445",
    "05555433345554433350",
    "05545544555444444550",
    "05544555554435445550",
    "00556656555445555500",
    "00056676665545555000",
    "00005566656555550000",
    "00000055566555000000",
)
PALETTES = {
    "lunar_named": ("000000","36383B","525459","727477","969895","BCBCB5","DEDED2","FFF7DF"),
    "lunar_blue": ("000000","172139","263957","3D577E","6285AA","8CAFD1","B6D3ED","DCECFF"),
    "lunar_super": ("000000","36383B","525459","727477","969895","BCBCB5","DEDED2","FFF7DF"),
    "lunar_harvest": ("000000","3B2518","684024","955B2C","BF803B","DFA04F","F4C578","FFE1A4"),
    "lunar_hunters": ("000000","382019","623021","8F4930","BB663C","DA8A50","EDAF72","FFD19A"),
}
UMBRA = ("000000","100D10","1A1518","251D20","34282A","453436","594345","705657")
BLOOD = ("000000","210908","46150C","702310","9D3919","C45225","E97B3B","FFB063")

def _terrain(dx,dy,radius):
    x=max(0,min(19,round(9.5+dx/radius*9.5)))
    y=max(0,min(19,round(9.5+dy/radius*9.5)))
    return int(TERRAIN[y][x]) or 5

def _blend(a,b,t):
    return "".join(f"{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02X}" for i in (0,2,4))

def lunar_frame(key,index,width,height):
    """Shared lunar terrain and illustrative curved eclipse progression."""
    if key == "lunar_phase":
        raise ValueError("Lunar Phase requires the native Moon provider")
    index %= len(ART[key].durations)
    scale=min(width,height)/20
    radius=(9.35 if key=="lunar_super" else 8.25)*scale
    cx=(width-1)/2
    cy=(height-1)/2
    if key=="lunar_harvest":
        cy+=max(0,12-index)*1.45*scale
    palette=PALETTES.get(key,PALETTES["lunar_named"])
    eclipse=key in ("lunar_partial","lunar_total")
    total=key=="lunar_total"
    shadow_x=radius*(3.2-6.4*index/23)
    shadow_y=radius*(0.0 if total else 1.40)
    shadow_radius=radius*1.35
    result=[]
    for y in range(height):
        for x in range(width):
            dx=x-cx; dy=y-cy
            if math.hypot(dx,dy)>radius:
                result.append("000000")
                continue
            level=_terrain(dx,dy,radius)
            color=palette[level]
            if eclipse:
                distance=math.hypot(dx-shadow_x,dy-shadow_y)
                strength=max(0.,min(1.,(shadow_radius+radius*.18-distance)/(radius*.18)))
                shadow=(BLOOD if total else UMBRA)[level]
                color=_blend(color,shadow,strength)
            result.append(color)
    return result

# Eight categorical phases, supplied by Home Assistant's native Moon integration.
PHASE_ORDER = ("new_moon", "waxing_crescent", "first_quarter", "waxing_gibbous",
               "full_moon", "waning_gibbous", "last_quarter", "waning_crescent")

def phase_frame(phase, width, height, southern=False):
    """Render a representative phase, not a precise ephemeris illumination."""
    if phase not in PHASE_ORDER:
        raise ValueError("Moon phase unavailable; enable the native Moon integration")
    angle = PHASE_ORDER.index(phase) * math.pi / 4
    sx = math.sin(angle) * (-1 if southern else 1)
    sz = -math.cos(angle)
    radius = 8.25 * min(width,height)/20
    result = []
    for y in range(height):
        for x in range(width):
            dx = x-(width-1)/2
            dy = y-(height-1)/2
            u,v = dx/radius,dy/radius
            if u*u+v*v > 1:
                result.append("000000")
                continue
            z = math.sqrt(max(0,1-u*u-v*v))
            lit = u*sx+z*sz > 1e-9
            level = _terrain(-dx if southern else dx,-dy if southern else dy,radius)
            result.append(PALETTES["lunar_named"][level] if lit else "000000")
    return result
