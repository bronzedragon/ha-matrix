import importlib.util
import sys
import unittest
from pathlib import Path
from datetime import date, datetime, timezone
path=Path(__file__).resolve().parents[1]/"custom_components/matrix_display/schedule_config.py"
spec=importlib.util.spec_from_file_location("schedule_config_fixture",path)
m=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=m
spec.loader.exec_module(m)

class ScheduleConfigTests(unittest.TestCase):
    def test_migrate(self):
        w=m.migrate_windows({"morning_start":-30})
        self.assertEqual(w["morning"].start,m.Endpoint("sunrise",-30))
        self.assertEqual(w["evening"].stop,m.Endpoint("sunset",150))
    def test_overnight_and_missing_anchor(self):
        day=date(2026,12,5); following=date(2026,12,6); tz=timezone.utc
        w=m.Window(m.Endpoint("fixed",1380),m.Endpoint("sunrise",30))
        anchors={day:(datetime(2026,12,5,7,tzinfo=tz),None),following:(datetime(2026,12,6,8,tzinfo=tz),None)}
        self.assertEqual(w.resolve(day,anchors,tz),(datetime(2026,12,5,23,tzinfo=tz),datetime(2026,12,6,8,30,tzinfo=tz)))
        self.assertIsNone(w.resolve(day,{day:anchors[day]},tz))
    def test_holiday_exclusive_end_and_no_fallback(self):
        p=m.SchedulePolicy(5,10,1,1)
        events=[{"summary":"Christmas Day","start":"2026-12-25","end":"2026-12-26"}]
        self.assertTrue(m.holiday_matches(date(2026,12,24),events,"Christmas Day",p))
        self.assertTrue(m.holiday_matches(date(2026,12,26),events,"Christmas Day",p))
        self.assertFalse(m.holiday_matches(date(2026,12,27),events,"Christmas Day",p))
        self.assertFalse(m.holiday_matches(date(2026,12,25),[],"Christmas Day",p))
    def test_validation_and_seasons(self):
        with self.assertRaises(ValueError): m.Endpoint("fixed",1440)
        with self.assertRaises(ValueError): m.SchedulePolicy(0,10)
        with self.assertRaises(ValueError): m.Window(m.Endpoint("sunset"),m.Endpoint("sunset"))
        self.assertTrue(m.season_matches("Winter","winter"))
        self.assertFalse(m.season_matches("Winter","unavailable"))
