"""Pure unified solar/lunar notification policy."""
from dataclasses import dataclass
from datetime import timedelta
import random
from .lunar import timestamp
from .policy_options import NoticePolicy

SOLAR = {
    "March Equinox": ("march_equinox", "Spring Equinox"),
    "June Solstice": ("june_solstice", "Summer Solstice"),
    "September Equinox": ("september_equinox", "Autumn Equinox"),
    "December Solstice": ("december_solstice", "Winter Solstice"),
    "Perihelion": ("perihelion", None),
    "Aphelion": ("aphelion", None),
    "Local solar eclipse (partial)": ("partial_solar_eclipse", "Partial Solar Eclipse"),
    "Local solar eclipse (annular)": ("annular_solar_eclipse", "Annular Solar Eclipse"),
    "Local solar eclipse (total)": ("total_solar_eclipse", "Total Solar Eclipse"),
}
SOLAR_FILTERS = tuple(v[0] for v in SOLAR.values())
LUNAR_TITLES = {"lunar_blue":"Blue Moon","lunar_super":"Supermoon","lunar_harvest":"Harvest Moon","lunar_hunters":"Hunter's Moon","lunar_partial":"Partial Lunar Eclipse","lunar_total":"Blood Moon"}
COOLDOWN = timedelta(minutes=15)
HISTORY = timedelta(days=20)
MIN_REMAINING = 150

@dataclass(frozen=True)
class Notification:
    event_id: str
    display: str | None
    instant: object
    title: str
    source: str

    @property
    def key(self):
        return self.source+"|"+self.event_id+"|"+(self.display or "text")

def solar_events(records, displays, filters):
    names={d.name:k for k,d in displays.items()}
    result=[]
    for r in records:
        try:
            label=r["summary"]
            kind,art=SOLAR[label]
            if kind not in filters: continue
            t=timestamp(r["start"])
            display=names.get(art) if art else None
            if art and display is None: continue
            result.append(Notification(kind+":"+t.isoformat(),display,t,art if label.startswith("Local solar eclipse") else label,"solar"))
        except (KeyError,ValueError,TypeError,AttributeError): continue
    return result

def lunar_events(records):
    return [Notification(n.event_id,n.display,n.instant,n.title or LUNAR_TITLES.get(n.display,"Full Moon"),"lunar") for n in records]

def day_delta(event,now):
    return (event.instant.astimezone(now.tzinfo).date()-now.date()).days

def clean_history(raw,now):
    result={}
    if not isinstance(raw,dict): return result
    for key,value in raw.items():
        try:
            t=timestamp(value)
            if isinstance(key,str) and now-HISTORY<=t<=now: result[key]=t.isoformat()
        except (TypeError,ValueError,AttributeError): continue
    return result

def pending(events,now,history,displays,policy=NoticePolicy()):
    unique={}
    for event in events:
        if -policy.lookback<=day_delta(event,now)<=policy.lookahead and getattr(policy,event.source+"_weight",0)>0 and event.key not in history and (event.display is None or event.display in displays):
            unique[event.key]=event
    return sorted(unique.values(),key=lambda x:(x.instant,x.key))

def choose(events,now,history,plan,displays,chooser=random.choices,policy=NoticePolicy()):
    if not plan or plan["protected"] or plan.get("showcase") or (plan["end"].timestamp()-now.timestamp())<MIN_REMAINING: return None
    history=clean_history(history,now)
    if history and now-max(timestamp(v) for v in history.values())<timedelta(minutes=policy.cooldown): return None
    options=pending(events,now,history,displays,policy)
    if not options: return None
    return chooser([None,*options],weights=[policy.no_notice_weight,*[(20-abs(day_delta(e,now)))*getattr(policy,e.source+"_weight")/100 for e in options]],k=1)[0]

def stages(event,now):
    delta=day_delta(event,now)
    countdown="TODAY" if delta==0 else (f"IN {delta} DAY"+("S" if delta!=1 else "") if delta>0 else f"{-delta} DAY"+("S" if delta!=-1 else "")+" AGO")
    result=[("text",20,event.title.upper()+" - "+countdown)]
    if event.display: result.append((event.display,52,None))
    result.append(("text",20,event.instant.astimezone(now.tzinfo).strftime("%b %d %H:%M").upper()))
    if event.display: result.append((event.display,26,None))
    return result
