"""Validated scheduling configuration and local-clock window resolution."""
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from dataclasses import dataclass

DEFAULT_OFFSETS = {"morning_start":-150,"morning_end":90,"evening_start":-90,"evening_end":150}
WINDOW_NAMES = ("morning", "evening")
WINDOW_OPTION = "operating_windows"
NEW_YEAR_OPTION = "new_year_extension"
MODES = ("fixed", "sunrise", "sunset")


@dataclass(frozen=True)
class Endpoint:
    mode: str
    minute: int = 0

    def __post_init__(self):
        if self.mode not in MODES:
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
            # Choose the first occurrence of a repeated local time.
            # A nonexistent spring-forward time advances by the DST gap.
            local = datetime.combine(day,time(self.minute//60,self.minute%60),tzinfo=tz)
            return datetime.fromtimestamp(local.timestamp(),tz)
        anchor = anchors.get(day,(None,None))[0 if self.mode=="sunrise" else 1]
        if anchor is None:
            return None
        # Offsets are elapsed minutes, even across DST changes.
        return datetime.fromtimestamp(anchor.timestamp()+self.minute*60,tz)


@dataclass(frozen=True)
class Window:
    start: Endpoint
    stop: Endpoint
    enabled: bool = True

    def __post_init__(self):
        if self.start == self.stop:
            raise ValueError("Identical start and stop")
        if type(self.enabled) is not bool:
            raise ValueError("Enabled must be boolean")

    def resolve(self, day, anchors, tz):
        if not self.enabled:
            return None
        start=self.start.resolve(day,anchors,tz)
        end=self.stop.resolve(day,anchors,tz)
        if start is None or end is None:
            return None
        if end.timestamp()==start.timestamp():
            return None  # Do not convert an accidental equal time into a full day.
        if end.timestamp()<start.timestamp():
            # A solar offset can move a clock endpoint into the previous or
            # next civil date. Recompute against the next anchor, not +24h.
            for shift in (1,2):
                end=self.stop.resolve(day+timedelta(days=shift),anchors,tz)
                if end is None or end.timestamp()==start.timestamp():
                    return None
                if end.timestamp()>start.timestamp():
                    break
        elapsed=end.timestamp()-start.timestamp()
        # A nominal daily window can last 25h across a fall-back transition.
        # More than 25h is an ambiguous cross-day configuration, not a window.
        if not 0<elapsed<=25*3600:
            return None
        return start,end


def migrate_windows(offsets):
    """Convert existing persisted offsets without changing their values."""
    if not isinstance(offsets, Mapping):
        raise ValueError("Invalid legacy offsets")
    values={**DEFAULT_OFFSETS,**offsets}
    return {name:legacy_window(name,values) for name in WINDOW_NAMES}


def legacy_window(name, offsets):
    if not isinstance(offsets,Mapping):
        raise ValueError("Invalid legacy offsets")
    mode="sunrise" if name=="morning" else "sunset"
    first=offsets.get(name+"_start",DEFAULT_OFFSETS[name+"_start"])
    last=offsets.get(name+"_end",DEFAULT_OFFSETS[name+"_end"])
    start=Endpoint(mode,first)
    stop=Endpoint(mode,last)
    if first>=last:
        raise ValueError("Legacy start must precede stop")
    return Window(start,stop)


def serialize_window(window):
    return {"enabled":window.enabled,
            "start":{"mode":window.start.mode,"minute":window.start.minute},
            "stop":{"mode":window.stop.mode,"minute":window.stop.minute}}


def parse_window(raw):
    if not isinstance(raw,Mapping):
        raise ValueError("Missing or invalid window configuration")
    def endpoint(key):
        value=raw.get(key)
        if not isinstance(value,Mapping):
            raise ValueError("Missing or invalid "+key+" endpoint")
        return Endpoint(value.get("mode"),value.get("minute"))
    return Window(endpoint("start"),endpoint("stop"),raw.get("enabled",True))


def load_window_options(options, offsets):
    """Explicit options are authoritative; malformed windows fail closed independently."""
    windows={}; errors={}
    has_options=WINDOW_OPTION in options
    saved=options.get(WINDOW_OPTION)
    for name in WINDOW_NAMES:
        try:
            windows[name]=(parse_window(saved.get(name) if isinstance(saved,Mapping) else None)
                           if has_options else legacy_window(name,offsets))
        except (ValueError,TypeError) as err:
            errors[name]=str(err)
    extend=options.get(NEW_YEAR_OPTION,True)
    if type(extend) is not bool:
        errors[NEW_YEAR_OPTION]="Invalid New Year extension setting"
        extend=False
    return windows,extend,errors


def migrated_options(options, offsets):
    """Populate only absent options; preserve other settings and malformed explicit data."""
    result=dict(options)
    if WINDOW_OPTION not in result:
        windows,_,_=load_window_options(result,offsets)
        result[WINDOW_OPTION]={name:serialize_window(w) for name,w in windows.items()}
    result.setdefault(NEW_YEAR_OPTION,True)
    return result


def update_window_options(options, offsets, name, window, extend=None):
    """Atomic validated update of one window, preserving other options."""
    if name not in WINDOW_NAMES or not isinstance(window,Window):
        raise ValueError("Invalid window")
    result=migrated_options(options,offsets)
    current=result[WINDOW_OPTION]
    result[WINDOW_OPTION]={**(dict(current) if isinstance(current,Mapping) else {}),
                           name:serialize_window(window)}
    if name=="evening" or extend is not None:
        if name!="evening" or type(extend) is not bool:
            raise ValueError("Invalid New Year extension setting")
        result[NEW_YEAR_OPTION]=extend
    return result


def form_endpoint(values, prefix):
    mode=values.get(prefix+"_mode")
    if mode=="fixed":
        value=values.get(prefix+"_time")
        try:
            t=time.fromisoformat(value)
        except (ValueError,TypeError) as err:
            raise ValueError("Invalid fixed time") from err
        if t.tzinfo is not None or t.second or t.microsecond:
            raise ValueError("Fixed time requires local hours and minutes")
        minute=t.hour*60+t.minute
    else:
        value=values.get(prefix+"_offset")
        if type(value) not in (int,float) or not -720<=value<=720 or int(value)!=value:
            raise ValueError("Solar offset must be a whole minute between -720 and 720")
        minute=int(value)
    return Endpoint(mode,minute)


def window_from_form(values):
    return Window(form_endpoint(values,"start"),form_endpoint(values,"stop"),values.get("enabled"))


def window_form_values(name,window):
    """Provide the active endpoint values and useful defaults for the unused mode."""
    fallback={"morning":("05:00:00","09:00:00"),"evening":("16:00:00","21:00:00")}
    result={"enabled":window.enabled}
    for (prefix,endpoint),fixed in zip((("start",window.start),("stop",window.stop)),fallback[name]):
        result[prefix+"_mode"]=endpoint.mode
        result[prefix+"_time"]=(f"{endpoint.minute//60:02d}:{endpoint.minute%60:02d}:00"
                                 if endpoint.mode=="fixed" else fixed)
        result[prefix+"_offset"]=endpoint.minute if endpoint.mode!="fixed" else 0
    return result


@dataclass(frozen=True)
class Occurrence:
    anchor_day: date
    name: str
    start: datetime
    end: datetime


def resolve_windows(now,anchors,windows):
    """Resolve nearby occurrences independently, including Sun-free fixed windows."""
    result=[]
    for shift in range(-2,3):
        day=now.date()+timedelta(days=shift)
        for name in WINDOW_NAMES:
            window=windows.get(name)
            if window is None:
                continue
            bounds=window.resolve(day,anchors,now.tzinfo)
            if bounds:
                result.append(Occurrence(day,name,*bounds))
    return sorted(result,key=lambda x:(x.start.timestamp(),x.name,x.anchor_day))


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
