"""Native calendar scheduling policy. No civil holiday or season date calculations."""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from .calendar_sources import event_names

SEASON_OPTION = "season_source"
HOLIDAYS_OPTION = "holiday_mappings"
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
# Default lead-in and lead-out durations are policy, not calendar dates.
HOLIDAY_DEFAULTS = {
    "Christmas": (30, 12), "New Year": (6, 0),
    "Easter": (14, 3), "Halloween": (14, 3),
    "Independence Day": (14, 3), "Memorial Day": (14, 3),
    "St Patrick": (14, 3), "Thanksgiving": (14, 3),
    "Valentine": (14, 3),
}
# These are exact English event-name aliases, not dates or fuzzy matches.
# Observed-day suffixes and unrelated longer titles never match automatically.
HOLIDAY_ALIASES = {
    "Christmas": ("Christmas","Christmas Day"),
    "New Year": ("New Year","New Year's Day","New Years Day"),
    "Easter": ("Easter","Easter Sunday"),
    "Halloween": ("Halloween","All Hallows' Eve"),
    "Independence Day": ("Independence Day",),
    "Memorial Day": ("Memorial Day",),
    "St Patrick": ("St. Patrick's Day","St Patrick's Day","Saint Patrick's Day"),
    "Thanksgiving": ("Thanksgiving","Thanksgiving Day"),
    "Valentine": ("Valentine's Day","Saint Valentine's Day","St. Valentine's Day"),
}
PRIORITIES = {**{name: 10 for name in SEASONS},
              **{name: 70 for name in HOLIDAY_DEFAULTS},
              "Christmas": 90, "New Year": 95, "Hanukkah": 100,
              "Solar": 60, "Zodiac": 30}
# Relative to the mapped Christmas event, not a month/day or holiday algorithm.
CHRISTMAS_PROFILE = {
    **{d: (85, 10, 5) for d in range(-5, -1)},
    -1: (95, 5, 0), 0: (95, 5, 0),
    1: (75, 5, 5), 2: (65, 5, 5), 3: (50, 5, 5),
    4: (35, 5, 5), 5: (20, 5, 5), 6: (5, 5, 0),
    7: (5, 5, 0), **{d: (75, 20, 5) for d in range(8, 13)},
}
NEW_YEAR_PROFILE = {-6:15, -5:25, -4:40, -3:55, -2:70, -1:90, 0:90}


def _entity(value, domain):
    if not isinstance(value, str) or not value.startswith(domain + ".") or not value[len(domain)+1:]:
        raise ValueError("Invalid " + domain + " entity ID")
    if any(ch.isspace() for ch in value):
        raise ValueError("Invalid entity ID")
    return value


@dataclass(frozen=True)
class HolidayMapping:
    calendar: str
    summary: str
    lead_in: int
    lead_out: int

    def __post_init__(self):
        _entity(self.calendar, "calendar")
        if not isinstance(self.summary, str) or not self.summary.strip() or len(self.summary) > 512:
            raise ValueError("Invalid event name")
        for value in (self.lead_in, self.lead_out):
            if type(value) is not int or not 0 <= value <= 366:
                raise ValueError("Lead duration must be a whole number of days between 0 and 366")

    def serialize(self):
        return {"calendar": self.calendar, "summary": self.summary,
                "lead_in": self.lead_in, "lead_out": self.lead_out}


@dataclass(frozen=True)
class CalendarConfig:
    season: str | None
    mappings: dict
    errors: dict

    @property
    def calendars(self):
        return frozenset(m.calendar for m in self.mappings.values())


def load_calendar_options(options):
    """Absent and malformed configuration never substitutes another source."""
    season = None
    errors = {}
    raw_season = options.get(SEASON_OPTION)
    if raw_season is not None:
        try:
            season = _entity(raw_season, "sensor")
        except ValueError as exc:
            errors["season"] = str(exc)
    mappings = {}
    raw = options.get(HOLIDAYS_OPTION, {})
    if not isinstance(raw, Mapping):
        errors["holidays"] = "Invalid holiday mappings"
        raw = {}
    for name, value in raw.items():
        if name not in HOLIDAY_DEFAULTS:
            errors[str(name)] = "Unknown holiday collection"
            continue
        try:
            if not isinstance(value, Mapping):
                raise ValueError("Invalid mapping")
            mappings[name] = HolidayMapping(value.get("calendar"), value.get("summary"),
                                            value.get("lead_in"), value.get("lead_out"))
        except (ValueError, TypeError) as exc:
            errors[name] = str(exc)
    return CalendarConfig(season, mappings, errors)


def update_season(options, season):
    return {**options, SEASON_OPTION: _entity(season, "sensor") if season is not None else None}


def _name_key(value):
    return " ".join(value.replace("’","'").split()).casefold()


def suggest_event(name,summaries):
    """Return the exact provider spelling only if one alias matches."""
    aliases={_name_key(alias) for alias in HOLIDAY_ALIASES.get(name,())}
    matches=sorted({s for s in summaries if isinstance(s,str) and _name_key(s) in aliases})
    return matches[0] if len(matches)==1 else None


def suggest_mappings(options,calendar,summaries):
    """Bulk suggestions never overwrite explicit (even invalid) mappings."""
    raw=options.get(HOLIDAYS_OPTION,{})
    if not isinstance(raw,Mapping):
        return {}
    result={}
    for name,(before,after) in HOLIDAY_DEFAULTS.items():
        if name in raw:
            continue
        summary=suggest_event(name,summaries)
        if summary is not None:
            result[name]=HolidayMapping(calendar,summary,before,after)
    return result


def apply_suggestions(options,suggestions,selected):
    """Commit reviewed suggestions atomically; preserve any mapping added since preview."""
    if not isinstance(selected,(list,tuple)) or any(name not in suggestions for name in selected):
        raise ValueError("Invalid selected holiday suggestions")
    raw=options.get(HOLIDAYS_OPTION,{})
    if not isinstance(raw,Mapping):
        raise ValueError("Repair invalid holiday mappings first")
    updated=dict(options)
    for name in selected:
        if name not in raw:
            updated=update_mapping(updated,name,suggestions[name])
    return updated


def update_mapping(options, name, mapping):
    if name not in HOLIDAY_DEFAULTS or (mapping is not None and not isinstance(mapping, HolidayMapping)):
        raise ValueError("Invalid holiday mapping")
    raw = options.get(HOLIDAYS_OPTION, {})
    mappings = dict(raw) if isinstance(raw, Mapping) else {}
    if mapping is None:
        mappings.pop(name, None)
    else:
        mappings[name] = mapping.serialize()
    return {**options, HOLIDAYS_OPTION: mappings}


@dataclass(frozen=True)
class Event:
    summary: str
    start: date
    end: date  # Exclusive local date.

    def distance(self, day):
        if day < self.start:
            return (self.start - day).days
        if day >= self.end:
            return ((self.end - timedelta(days=1)) - day).days
        return 0


def parse_events(records):
    if records is None:
        return None
    result = []
    for item in records:
        try:
            start, end = date.fromisoformat(item["start"]), date.fromisoformat(item["end"])
            summary = item["summary"]
            if end > start and event_names(summary):
                result.append(Event(summary, start, end))
        except (TypeError, KeyError, ValueError):
            continue
    return tuple(result)


class NativeSchedule:
    """Read-only snapshot for one scheduler evaluation; no provider I/O inside eligibility."""
    def __init__(self, config, season, records):
        self.config = config
        self.season = season if isinstance(season, str) and season.casefold() in {s.casefold() for s in SEASONS} else None
        self.records = {key: parse_events(value) for key, value in records.items()}
        self.events = {}
        self.source_errors = {}
        for name, mapping in config.mappings.items():
            rows = self.records.get(mapping.calendar)
            self.events[name] = (None if rows is None else tuple(
                row for row in rows if mapping.summary in event_names(row.summary)))

    @classmethod
    def snapshot(cls, config, sources, day):
        season = sources.season(config.season) if sources is not None and config.season else None
        records = {eid: sources.records(eid, day) for eid in config.calendars} if sources is not None else {}
        snapshot=cls(config, season, records)
        snapshot.source_errors={eid: sources.errors[eid] for eid in config.calendars
                                if eid in sources.errors} if sources is not None and hasattr(sources,"errors") else {}
        return snapshot

    def match(self, name, day, mode="Hybrid"):
        mapping = self.config.mappings.get(name)
        events = self.events.get(name)
        if not mapping or not events:
            return None
        before, after = mapping.lead_in, mapping.lead_out
        if mode == "Priority" and name != "Christmas":
            # Preserve Alpha 1's exact-holiday Priority policy and New Year eve.
            before, after = (min(before, 1) if name == "New Year" else 0), 0
        choices = [e for e in events if -after <= e.distance(day) <= before]
        return min(choices, key=lambda e: (abs(e.distance(day)), e.start, e.end, e.summary)) if choices else None

    def actual_event(self, name, day):
        """Exact mapped event date, exclusive end; no lead-in or lead-out."""
        return next((e for e in self.events.get(name) or () if e.start <= day < e.end), None)

    def new_year_eve(self, day, mode):
        event = self.match("New Year", day, mode)
        return bool(event and (event.start-day).days == 1)

    def eligible(self, name, day, mode, night=None, zodiac=None, hanukkah_start=None):
        priority = PRIORITIES[name]
        if name == "Solar":
            return None
        if name == "Hanukkah":
            if night not in range(1, 9) or hanukkah_start is None:
                return None
            # The existing native Jewish Calendar supplies the observed date/night.
            distance = (hanukkah_start-day).days
            return priority, 20-abs(distance) if -3 <= distance <= 14 else 1
        christmas = self.match("Christmas", day, mode)
        profile = CHRISTMAS_PROFILE.get((day-christmas.start).days) if christmas and mode != "Priority" else None
        if name in SEASONS:
            if not self.season or name.casefold() != self.season.casefold():
                return None
            weight = profile[1] if profile else (17 if name == "Winter" and mode != "Priority" and not christmas else 1)
            return (priority, weight) if weight else None
        if name == "Zodiac":
            weight = profile[2] if profile else 3
            return (priority, weight) if zodiac and weight else None
        event = self.match(name, day, mode)
        if event is None:
            return None
        if name == "Christmas" and profile:
            return priority, profile[0]
        if name == "New Year" and mode != "Priority":
            weight = NEW_YEAR_PROFILE.get((day-event.start).days)
            if weight is not None:
                return priority, weight
        distance = abs(event.distance(day))
        return priority, max(1, 20-distance)

    def diagnostics(self, day):
        season_status = "unmapped" if not self.config.season else "ready" if self.season else "unavailable"
        holidays = {}
        for name in HOLIDAY_DEFAULTS:
            mapping = self.config.mappings.get(name)
            rows = self.events.get(name)
            if not mapping:
                holidays[name] = {"status": "invalid" if name in self.config.errors else "unmapped"}
                continue
            status = "unavailable" if rows is None else "ready" if rows else "event_not_found"
            active = self.match(name, day)
            future = min((e for e in rows or () if e.end > day), key=lambda e:e.start, default=None)
            holidays[name] = {**mapping.serialize(), "status": status,
                              "eligible_today": active is not None,
                              "next_event": {"summary": future.summary, "start": future.start.isoformat(), "end": future.end.isoformat()} if future else None}
        return {"season": {"entity_id": self.config.season, "state": self.season,
                           "status": "invalid" if "season" in self.config.errors else season_status},
                "holidays": holidays, "errors": self.config.errors, "source_errors": self.source_errors,
                "configured_count": int(bool(self.config.season)) + len(self.config.mappings),
                "ready_count": int(season_status == "ready") + sum(v["status"] == "ready" for v in holidays.values())}
