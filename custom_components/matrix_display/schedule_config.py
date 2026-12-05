"""Validated v0.11 scheduling configuration primitives; no HA dependencies."""
from datetime import datetime, time, timedelta
from dataclasses import dataclass

@dataclass(frozen=True)
class Endpoint:
    mode: str
    minute: int = 0

    def __post_init__(self):
        if self.mode not in ("fixed", "sunrise", "sunset"):
            raise ValueError("Invalid endpoint mode")
        if type(self.minute) is not int:
            raise ValueError("Minute must be an integer")
        if self.mode == "fixed":
            if not 0 <= self.minute < 1440:
                raise ValueError("Fixed time must be within one day")
        elif not -720 <= self.minute <= 720:
            raise ValueError("Solar offset outside supported range")

    def resolve(self, day, anchors, tz):
        if self.mode == "fixed":
            return datetime.combine(day,time(self.minute//60,self.minute%60),tzinfo=tz)
        anchor = anchors.get(day,(None,None))[0 if self.mode=="sunrise" else 1]
        return anchor + timedelta(minutes=self.minute) if anchor is not None else None

@dataclass(frozen=True)
class Window:
    start: Endpoint
    stop: Endpoint

    def __post_init__(self):
        if self.start == self.stop:
            raise ValueError("Identical start and stop")

    def resolve(self, day, anchors, tz):
        start=self.start.resolve(day,anchors,tz)
        end=self.stop.resolve(day,anchors,tz)
        if start is None or end is None:
            return None
        if end <= start:
            end=self.stop.resolve(day+timedelta(days=1),anchors,tz)
        if end is None or end <= start:
            return None
        return start,end

def migrate_windows(offsets):
    """Convert existing persisted offsets without changing their values."""
    defaults={"morning_start":-150,"morning_end":90,"evening_start":-90,"evening_end":150}
    values={**defaults,**offsets}
    return {name:Window(Endpoint(mode,values[name+"_start"]),Endpoint(mode,values[name+"_end"]))
            for name,mode in (("morning","sunrise"),("evening","sunset"))}

@dataclass(frozen=True)
class SchedulePolicy:
    weight: int
    priority: int
    lead_in: int = 0
    lead_out: int = 0
    protected: bool = False

    def __post_init__(self):
        for value,low,high in ((self.weight,1,10000),(self.priority,0,10000),
                               (self.lead_in,0,366),(self.lead_out,0,366)):
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Invalid schedule policy value")
        if type(self.protected) is not bool:
            raise ValueError("Protected must be boolean")

def holiday_matches(day, records, summary, policy):
    """Exact event-name matching; all-day end is exclusive. No fallback dates."""
    from datetime import date
    for record in records:
        try:
            if record["summary"] != summary:
                continue
            start=date.fromisoformat(record["start"])
            end=date.fromisoformat(record["end"])
            if end<=start:
                continue
            if start-timedelta(days=policy.lead_in)<=day<end+timedelta(days=policy.lead_out):
                return True
        except (ValueError,TypeError,KeyError):
            continue
    return False

def season_matches(playlist, state):
    return playlist in ("Spring","Summer","Autumn","Winter") and isinstance(state,str) and state.casefold()==playlist.casefold()
