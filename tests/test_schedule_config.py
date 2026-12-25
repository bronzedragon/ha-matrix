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

    def test_migration_roundtrip_and_isolation(self):
        original={"morning_start":-30,"morning_end":45,"evening_start":-105,"evening_end":180}
        opts=m.migrated_options({"unrelated":"keep"},original)
        self.assertEqual(opts["unrelated"],"keep")
        windows,extend,errors=m.load_window_options(opts,original)
        self.assertEqual(windows,m.migrate_windows(original))
        self.assertTrue(extend)
        self.assertFalse(errors)
        # An explicit configuration is authoritative, even if legacy storage differs.
        self.assertEqual(m.load_window_options(opts,{})[0],windows)
        broken={**opts,m.WINDOW_OPTION:{**opts[m.WINDOW_OPTION],"morning":{"enabled":True}}}
        windows,extend,errors=m.load_window_options(broken,original)
        self.assertEqual(set(windows),{"evening"})
        self.assertIn("morning",errors)
        self.assertEqual(m.migrated_options(broken,original),broken)
        fixed=m.Window(m.Endpoint("fixed",360),m.Endpoint("fixed",480))
        saved=m.update_window_options(broken,original,"morning",fixed)
        self.assertEqual(saved[m.WINDOW_OPTION]["evening"],opts[m.WINDOW_OPTION]["evening"])
        self.assertEqual(m.load_window_options(saved,original)[0]["morning"],fixed)
        self.assertFalse(m.load_window_options(saved,original)[2])
        self.assertEqual(original,{"morning_start":-30,"morning_end":45,"evening_start":-105,"evening_end":180})

    def test_invalid_legacy_and_extension(self):
        windows,extend,errors=m.load_window_options({"new_year_extension":"false"},{"morning_start":100,"morning_end":20})
        self.assertEqual(set(windows),{"evening"})
        self.assertIn("morning",errors)
        self.assertIn("new_year_extension",errors)
        self.assertFalse(extend)
        both,_,errors=m.load_window_options({"operating_windows":None},{})
        self.assertEqual(both,{})
        self.assertEqual(set(errors),{"morning","evening"})

    def test_form_values_and_validation(self):
        vals={"enabled":True,"start_mode":"fixed","start_time":"17:30:00","start_offset":0,
              "stop_mode":"sunrise","stop_time":"07:00:00","stop_offset":30.0}
        window=m.window_from_form(vals)
        self.assertEqual(window,m.Window(m.Endpoint("fixed",1050),m.Endpoint("sunrise",30)))
        self.assertEqual(m.window_from_form(m.window_form_values("evening",window)),window)
        for patch in ({"start_time":"25:00:00"},{"start_time":"17:30:01"},{"start_time":"17:30:00+00:00"},
                      {"stop_offset":30.5},{"stop_offset":True},{"stop_offset":float("nan")},
                      {"stop_offset":721},{"enabled":"true"},{"stop_mode":"other"},
                      {"stop_mode":"fixed","stop_time":"17:30:00"}):
            with self.subTest(patch=patch):
                with self.assertRaises(ValueError): m.window_from_form({**vals,**patch})

    def test_fixed_without_solar_and_disabled(self):
        now=datetime(2026,12,25,23,tzinfo=timezone.utc)
        w=m.Window(m.Endpoint("fixed",22*60),m.Endpoint("fixed",2*60))
        disabled=m.Window(m.Endpoint("fixed",360),m.Endpoint("fixed",480),False)
        occurrences=m.resolve_windows(now,{},{"morning":disabled,"evening":w})
        active=[x for x in occurrences if x.start.timestamp()<=now.timestamp()<x.end.timestamp()]
        self.assertEqual(len(active),1)
        self.assertEqual(active[0].end,datetime(2026,12,26,2,tzinfo=timezone.utc))
        self.assertTrue(all(x.name=="evening" for x in occurrences))

    def test_mixed_solar_anchor_spill(self):
        day=date(2026,12,25)
        anchors={
            day:(datetime(2026,12,25,7,tzinfo=timezone.utc),datetime(2026,12,25,17,tzinfo=timezone.utc)),
            date(2026,12,26):(datetime(2026,12,26,8,tzinfo=timezone.utc),None),
            date(2026,12,27):(datetime(2026,12,27,9,tzinfo=timezone.utc),None)}
        # Sunset +12h is tomorrow 05:00. The first following
        # sunrise -12h is still before it; the next anchor is needed.
        w=m.Window(m.Endpoint("sunset",720),m.Endpoint("sunrise",-720))
        self.assertEqual(w.resolve(day,anchors,timezone.utc),
                         (datetime(2026,12,26,5,tzinfo=timezone.utc),datetime(2026,12,26,21,tzinfo=timezone.utc)))
        self.assertIsNone(w.resolve(day,{k:v for k,v in anchors.items() if k!=date(2026,12,27)},timezone.utc))
        equal=m.Window(m.Endpoint("fixed",420),m.Endpoint("sunrise",0))
        self.assertIsNone(equal.resolve(day,anchors,timezone.utc))

    def test_dst_elapsed_and_fixed_resolution(self):
        from zoneinfo import ZoneInfo
        tz=ZoneInfo("America/New_York")
        spring=date(2026,3,8)
        fall=date(2026,11,1)
        missing=m.Endpoint("fixed",150).resolve(spring,{},tz)
        self.assertEqual((missing.hour,missing.minute),(3,30))
        repeated=m.Endpoint("fixed",90).resolve(fall,{},tz)
        self.assertEqual(repeated.fold,0)
        anchor=datetime(2026,3,8,3,30,tzinfo=tz)
        earlier=m.Endpoint("sunrise",-60).resolve(spring,{spring:(anchor,None)},tz)
        self.assertEqual((earlier.hour,earlier.minute),(1,30))
        window=m.Window(m.Endpoint("fixed",0),m.Endpoint("fixed",180))
        start,stop=window.resolve(fall,{},tz)
        self.assertEqual(stop.timestamp()-start.timestamp(),4*3600)
