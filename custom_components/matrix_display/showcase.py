"""Deterministic holiday-day programming with intentional idle gaps."""
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, time, timedelta
from hashlib import sha256
import json
import random

from .calendar_policy import HOLIDAY_DEFAULTS
from .programming import Program, at

OPTION = "holiday_showcases"
MODES = ("replace", "supplement")


@dataclass(frozen=True)
class ShowcasePolicy:
    enabled: bool = False
    min_interval: int = 15
    max_interval: int = 30
    duration: int = 5
    mode: str = "replace"

    def __post_init__(self):
        if type(self.enabled) is not bool or self.mode not in MODES:
            raise ValueError("Invalid showcase setting")
        if any(type(n) is not int for n in (self.min_interval,self.max_interval,self.duration)):
            raise ValueError("Minutes must be integers")
        if not (1 <= self.duration <= 15 and self.duration < self.min_interval <= self.max_interval <= 120):
            raise ValueError("Require 1–15 minute duration, a longer minimum interval, and a maximum of 120 minutes")


def load_showcase_options(options):
    raw=options.get(OPTION,{})
    policies={}
    errors={}
    for name in HOLIDAY_DEFAULTS:
        try:
            if not isinstance(raw,Mapping):
                raise ValueError("Invalid showcase configuration")
            default=ShowcasePolicy(enabled=name=="Christmas")
            policies[name]=ShowcasePolicy(**raw[name]) if name in raw else default
        except (ValueError,TypeError) as err:
            errors[name]=str(err)
            policies[name]=ShowcasePolicy()
    return policies,errors


def update_showcase(options,name,policy):
    if name not in HOLIDAY_DEFAULTS or not isinstance(policy,ShowcasePolicy):
        raise ValueError("Invalid showcase policy")
    raw=options.get(OPTION,{})
    return {**options,OPTION:{**(dict(raw) if isinstance(raw,Mapping) else {}),name:asdict(policy)}}


def eligible_showcases(native,day,enabled,policies):
    """Use actual source dates only, never seasonal lead-in/out eligibility."""
    return [name for name in sorted(enabled & set(policies))
            if policies[name].enabled and native.actual_event(name,day) is not None]


def protected_ranges(now,occurrences,native,mode,enabled,anchors,hanukkah_start,extension):
    """Remove full showcase slots intersecting protected native-calendar blocks."""
    ranges=[]
    for o in occurrences:
        day=o.start.date()
        if o.name!="evening": continue
        if "Hanukkah" in enabled and hanukkah_start is not None and 0<=(day-hanukkah_start).days<8:
            setting=anchors.get(day,(None,None))[1]
            if setting is not None:
                first=max(o.start,setting,key=datetime.timestamp)
                if first.timestamp()<o.end.timestamp(): ranges.append((first,o.end))
        if "New Year" in enabled and native.new_year_eve(day,mode):
            end=max(o.end,datetime.combine(day+timedelta(days=1),time(1),tzinfo=now.tzinfo),
                    key=datetime.timestamp) if extension else o.end
            ranges.append((o.start,end))
    return ranges


def build_showcase(now, names, policies, catalog, weights, priorities, seed, occurrences, protected=()):
    """Build a single controller's guide. Highest priority chooses cadence.

    Compatible policies share slots in weight-proportional order. Incompatible
    policies do not compete for the same LEDs. Start cadence is independent
    of the animation catalog and never drifts when a slot is skipped.
    """
    names=sorted(n for n in names if catalog.get(n) and weights.get(n,0)>0)
    if not names: return None,[]
    winner=max(names,key=lambda n:(priorities[n],n))
    policy=policies[winner]
    pool=[n for n in names if policies[n]==policy]
    start=datetime.combine(now.date(),time.min,tzinfo=now.tzinfo)
    end=datetime.combine(now.date()+timedelta(days=1),time.min,tzinfo=now.tzinfo)
    rng=random.Random(f"{seed}|{start.isoformat()}|{policy.min_interval}|{policy.max_interval}")
    scenes=random.Random(f"{seed}|{start.isoformat()}|scene")
    displays={n:sorted({key for key,_ in catalog[n]}) for n in pool}
    guide=[]
    spent={n:0 for n in pool}
    previous=None
    cursor=start
    while at(cursor,policy.duration*60).timestamp()<=end.timestamp():
        stop=at(cursor,policy.duration*60)
        blocked=any(cursor.timestamp()<last.timestamp() and first.timestamp()<stop.timestamp()
                    for first,last in protected) or (policy.mode=="supplement" and any(
            cursor.timestamp()<o.end.timestamp() and o.start.timestamp()<stop.timestamp() for o in occurrences))
        if not blocked:
            alternatives=[n for n in pool if any(d!=previous for d in displays[n])]
            choices=alternatives or pool
            # Equal-length slots: weighted virtual midpoints spread airtime.
            name=min(choices,key=lambda n:((spent[n]+.5)/weights[n],n))
            choices=[d for d in displays[name] if d!=previous] or displays[name]
            display=scenes.choice(choices)
            guide.append(Program(name,display,cursor,stop))
            spent[name]+=1
            previous=display
        cursor=at(cursor,rng.randint(policy.min_interval,policy.max_interval)*60)
    data=[seed,start.isoformat(),end.isoformat(),asdict(policy),pool,[(n,weights[n]) for n in pool],
          [(p.collection,p.display,p.start.isoformat(),p.end.isoformat()) for p in guide]]
    key=sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    return {"key":key,"name":"Holiday showcase","window":"showcase","start":start,"end":end,
            "protected":False,"weights":{n:weights[n] for n in pool},"showcase":True,
            "behavior":policy.mode,"policy":asdict(policy),"collections":pool,
            "excluded_collections":[n for n in names if n not in pool]},guide
