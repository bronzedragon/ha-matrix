"""Explicit native provider fixtures; dates belong to the test data, not the code."""
from datetime import date, timedelta

OPTIONS = {
    "season_source": "sensor.fixture_season",
    "holiday_mappings": {
        "Christmas": {"calendar": "calendar.fixture", "summary": "Christmas Day", "lead_in": 30, "lead_out": 12},
        "New Year": {"calendar": "calendar.fixture", "summary": "New Year's Day", "lead_in": 6, "lead_out": 0},
        "Halloween": {"calendar": "calendar.fixture", "summary": "Halloween", "lead_in": 14, "lead_out": 3},
        "Easter": {"calendar": "calendar.fixture", "summary": "Easter Sunday", "lead_in": 14, "lead_out": 3},
        "Memorial Day": {"calendar": "calendar.fixture", "summary": "Memorial Day", "lead_in": 14, "lead_out": 3},
        "Thanksgiving": {"calendar": "calendar.fixture", "summary": "Thanksgiving", "lead_in": 14, "lead_out": 3},
    },
}

def event(summary, first, days=1):
    return {"summary": summary, "start": first.isoformat(), "end": (first+timedelta(days=days)).isoformat()}

EVENTS = [event("Christmas Day", date(2026,12,25)), event("New Year's Day", date(2027,1,1)),
          event("Halloween",date(2027,10,31)), event("Easter Sunday",date(2027,3,28)),
          event("Memorial Day",date(2027,5,31)), event("Thanksgiving",date(2027,11,25))]

class Sources:
    season_value="winter"
    records_value=EVENTS
    def season(self, entity):
        return self.season_value if entity=="sensor.fixture_season" else None
    def records(self, entity, day=None):
        return self.records_value if entity=="calendar.fixture" else None

def native(module, season="winter", options=OPTIONS, events=EVENTS):
    config=module.load_calendar_options(options)
    return module.NativeSchedule(config, season if config.season else None,
                                 {"calendar.fixture":events})
