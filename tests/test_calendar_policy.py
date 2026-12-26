"""Native calendar authority, exact matches, policy defaults and isolation."""
import importlib
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from calendar_fixture import OPTIONS, EVENTS, event, native, Sources

package=types.ModuleType("matrix_native_policy_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/matrix_display")]
sys.modules[package.__name__]=package
p=importlib.import_module(package.__name__+".calendar_policy")

class NativePolicyTests(unittest.TestCase):
    def test_unconfigured_no_implicit_calendar_or_season(self):
        config=p.load_calendar_options({})
        snapshot=p.NativeSchedule.snapshot(config,Sources(),date(2026,12,25))
        self.assertEqual(snapshot.diagnostics(date(2026,12,25))["configured_count"],0)
        for name in (*p.HOLIDAY_DEFAULTS,*p.SEASONS):
            self.assertIsNone(snapshot.eligible(name,date(2026,12,25),"Hybrid"))
        self.assertTrue(snapshot.eligible("Zodiac",date(2026,12,25),"Hybrid",zodiac="Capricorn"))

    def test_explicit_source_and_isolated_failure(self):
        options={**OPTIONS,"season_source":"sensor.not_selected"}
        snapshot=p.NativeSchedule.snapshot(p.load_calendar_options(options),Sources(),date(2026,12,25))
        self.assertIsNone(snapshot.eligible("Winter",date(2026,12,25),"Hybrid"))
        self.assertEqual(snapshot.eligible("Christmas",date(2026,12,25),"Hybrid"),(90,95))
        values=Sources()
        values.records_value=None
        snapshot=p.NativeSchedule.snapshot(p.load_calendar_options(OPTIONS),values,date(2026,12,25))
        self.assertIsNone(snapshot.eligible("Christmas",date(2026,12,25),"Hybrid"))
        self.assertTrue(snapshot.eligible("Winter",date(2026,12,25),"Hybrid"))

    def test_calendar_dates_are_authoritative_not_fixed(self):
        shifted=[event("Christmas Day",date(2027,7,10)),event("New Year's Day",date(2027,7,17))]
        snapshot=native(p,season="summer",events=shifted)
        self.assertEqual(snapshot.eligible("Christmas",date(2027,7,8),"Hybrid"),(90,85))
        self.assertEqual(snapshot.eligible("Summer",date(2027,7,8),"Hybrid"),(10,10))
        self.assertIsNone(snapshot.eligible("New Year",date(2027,7,10),"Hybrid"))
        self.assertEqual(snapshot.eligible("New Year",date(2027,7,11),"Hybrid"),(95,15))
        self.assertTrue(snapshot.new_year_eve(date(2027,7,16),"Hybrid"))
        self.assertIsNone(snapshot.eligible("Christmas",date(2027,12,25),"Hybrid"))
        self.assertIsNone(snapshot.eligible("Winter",date(2027,7,8),"Hybrid"))

    def test_exact_combined_and_observed_names(self):
        records=[event("Christmas Day; Another holiday",date(2026,12,25)),
                 event("Christmas Day (observed)",date(2026,12,26)),
                 event("Christmas Day extra",date(2026,12,27))]
        mapping=p.HolidayMapping("calendar.fixture","Christmas Day",0,0)
        options=p.update_mapping(OPTIONS,"Christmas",mapping)
        snapshot=native(p,options=options,events=records)
        self.assertTrue(snapshot.eligible("Christmas",date(2026,12,25),"Hybrid"))
        self.assertIsNone(snapshot.eligible("Christmas",date(2026,12,26),"Hybrid"))
        self.assertIsNone(snapshot.eligible("Christmas",date(2026,12,27),"Hybrid"))
        self.assertEqual(p.event_names("One; Two"),("One; Two","One","Two"))

    def test_lead_multiday_end_exclusive_and_priority(self):
        options=p.update_mapping(OPTIONS,"Halloween",p.HolidayMapping("calendar.fixture","Halloween",2,1))
        snapshot=native(p,options=options,events=[event("Halloween",date(2027,8,10),3)])
        for day in (8,9,10,11,12,13):
            self.assertTrue(snapshot.eligible("Halloween",date(2027,8,day),"Weighted"))
        for day in (7,14):
            self.assertIsNone(snapshot.eligible("Halloween",date(2027,8,day),"Weighted"))
        for day in (10,11,12):
            self.assertTrue(snapshot.eligible("Halloween",date(2027,8,day),"Priority"))
        for day in (8,9,13,14):
            self.assertIsNone(snapshot.eligible("Halloween",date(2027,8,day),"Priority"))

    def test_validation_atomic_mapping_removal_and_other_options(self):
        settings={**OPTIONS,"operating_windows":{"morning":"existing"}}
        for before,after in ((True,0),(0,367),(-1,0),(1.5,0)):
            with self.assertRaises(ValueError):
                p.HolidayMapping("calendar.fixture","Christmas Day",before,after)
        updated=p.update_mapping(settings,"Christmas",None)
        self.assertIn("Christmas",settings["holiday_mappings"])
        self.assertNotIn("Christmas",updated["holiday_mappings"])
        self.assertEqual(updated["operating_windows"],settings["operating_windows"])
        self.assertEqual(updated["season_source"],settings["season_source"])
        malformed={**settings,"holiday_mappings":{**settings["holiday_mappings"],"Halloween":{"calendar":"sensor.fake"}}, "season_source":"calendar.fake"}
        config=p.load_calendar_options(malformed)
        self.assertIn("Halloween",config.errors)
        self.assertIn("season",config.errors)
        self.assertIn("Christmas",config.mappings)
        self.assertIsNone(config.season)

    def test_source_diagnostics_distinguish_missing_empty_unmapped(self):
        day=date(2026,12,25)
        empty=native(p,events=[]).diagnostics(day)
        self.assertEqual(empty["holidays"]["Christmas"]["status"],"event_not_found")
        self.assertEqual(empty["holidays"]["Valentine"]["status"],"unmapped")
        missing=native(p,events=None).diagnostics(day)
        self.assertEqual(missing["holidays"]["Christmas"]["status"],"unavailable")
        ready=native(p).diagnostics(day)
        self.assertEqual(ready["holidays"]["Christmas"]["next_event"]["start"],"2026-12-25")
        self.assertTrue(ready["holidays"]["Christmas"]["eligible_today"])

    def test_user_controls_independent_calendar_selection(self):
        options=p.update_mapping(OPTIONS,"Christmas",p.HolidayMapping("calendar.other","Christmas Day",30,12))
        values=Sources()
        snapshot=p.NativeSchedule.snapshot(p.load_calendar_options(options),values,date(2026,12,25))
        self.assertIsNone(snapshot.eligible("Christmas",date(2026,12,25),"Hybrid"))
        self.assertEqual(snapshot.eligible("New Year",date(2026,12,26),"Hybrid"),(95,15))

    def test_exact_auto_mapping_aliases_and_observed_names(self):
        names=("Christmas Day","Christmas Day (observed)","New Year’s Day",
               "St. Patrick's Day","Halloween party","Thanksgiving Day",
               "Easter Monday","Valentine's Day")
        proposed=p.suggest_mappings({},"calendar.us",names)
        self.assertEqual(set(proposed),{"Christmas","New Year","St Patrick","Thanksgiving","Valentine"})
        self.assertEqual(proposed["New Year"].summary,"New Year’s Day")
        self.assertEqual(proposed["Christmas"].lead_in,30)
        self.assertEqual(proposed["Christmas"].lead_out,12)
        self.assertIsNone(p.suggest_event("Christmas",["Christmas","Christmas Day"]))
        self.assertIsNone(p.suggest_event("Christmas",["Christmas Day (observed)"]))

    def test_bulk_review_preserves_existing_and_unrelated_settings(self):
        opts={"holiday_mappings":{"Christmas":{"calendar":"calendar.custom","summary":"Family holiday","lead_in":4,"lead_out":2}},
              "season_source":"sensor.season","holiday_showcases":{"Christmas":{"enabled":True}}}
        proposals=p.suggest_mappings(opts,"calendar.us",["Christmas Day","New Year's Day","Halloween"])
        self.assertEqual(set(proposals),{"New Year","Halloween"})
        revised=p.apply_suggestions(opts,proposals,["New Year"])
        self.assertEqual(revised["holiday_mappings"]["Christmas"],opts["holiday_mappings"]["Christmas"])
        self.assertEqual(revised["holiday_mappings"]["New Year"]["calendar"],"calendar.us")
        self.assertNotIn("Halloween",revised["holiday_mappings"])
        self.assertEqual(revised["holiday_showcases"],opts["holiday_showcases"])
        # Mapping added after preview wins.
        existing=p.update_mapping(opts,"New Year",p.HolidayMapping("calendar.other","New Year",0,0))
        self.assertEqual(p.apply_suggestions(existing,proposals,["New Year"]),existing)
        with self.assertRaises(ValueError):
            p.apply_suggestions(opts,proposals,["Christmas"])

    def test_ambiguous_and_invalid_saved_options_are_not_overwritten(self):
        opts={"holiday_mappings":{"Christmas":{"bad":True}}}
        self.assertEqual(p.suggest_mappings(opts,"calendar.us",["Christmas Day","Easter","Easter Sunday"]),{})
        self.assertEqual(p.suggest_mappings({"holiday_mappings":"bad"},"calendar.us",["Christmas Day"]),{})
