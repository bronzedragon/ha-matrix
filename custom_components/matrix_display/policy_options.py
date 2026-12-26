"""Per-controller scheduling and notice policy; defaults preserve Alpha 3."""
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from .calendar_policy import PRIORITIES

PRIORITY_OPTION="collection_priorities"
NOTICE_OPTION="notification_policy"


def load_priorities(options):
    raw=options.get(PRIORITY_OPTION,{})
    raw=raw if isinstance(raw,Mapping) else {}
    return {name:raw[name] if type(raw.get(name)) is int and 0<=raw[name]<=10000 else default
            for name,default in PRIORITIES.items()}


def update_priority(options,name,value):
    if name not in PRIORITIES or type(value) is not int or not 0<=value<=10000:
        raise ValueError("Invalid collection priority")
    raw=options.get(PRIORITY_OPTION,{})
    return {**options,PRIORITY_OPTION:{**(dict(raw) if isinstance(raw,Mapping) else {}),name:value}}


@dataclass(frozen=True)
class NoticePolicy:
    lookahead: int=14
    lookback: int=3
    cooldown: int=15
    solar_weight: int=100
    lunar_weight: int=100
    no_notice_weight: int=20

    def __post_init__(self):
        for value,minimum,maximum in ((self.lookahead,0,14),(self.lookback,0,3),
                (self.cooldown,0,1440),(self.solar_weight,0,1000),(self.lunar_weight,0,1000),
                (self.no_notice_weight,1,10000)):
            if type(value) is not int or not minimum<=value<=maximum:
                raise ValueError("Invalid astronomical notice policy")


def load_notice_policy(options):
    try: return NoticePolicy(**options.get(NOTICE_OPTION,{}))
    except (TypeError,ValueError): return NoticePolicy()


def update_notice_policy(options,policy):
    if not isinstance(policy,NoticePolicy): raise ValueError("Invalid notice policy")
    return {**options,NOTICE_OPTION:asdict(policy)}
