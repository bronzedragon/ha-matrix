import unittest
import importlib
import sys
import types
from pathlib import Path
from datetime import date,datetime,timezone
package=types.ModuleType("matrix_schedule_rules_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/matrix_display")]
sys.modules[package.__name__]=package
s=importlib.import_module(package.__name__+".schedule_rules")

class ScheduleTests(unittest.TestCase):
    def test_counts(self): self.assertEqual(len(s.RULES),16)
    def test_seasons(self):
        for d,n in [(date(2028,2,29),"Winter"),(date(2028,3,1),"Spring"),(date(2028,6,1),"Summer"),(date(2028,9,1),"Autumn")]:
            self.assertEqual([k for k in ("Winter","Spring","Summer","Autumn") if s.eligible(k,d,"Priority")],[n])
    def test_holiday(self):
        self.assertEqual(s.easter(2027),date(2027,3,28))
        self.assertEqual(s.holiday(2027,"memorial",0),date(2027,5,31))
        self.assertEqual(s.holiday(2027,"thanksgiving",0),date(2027,11,25))
    def test_weights(self):
        self.assertEqual(s.eligible("Halloween",date(2027,10,17),"Weighted"),(70,6))
        self.assertIsNone(s.eligible("Halloween",date(2027,10,17),"Priority"))
        self.assertIsNone(s.eligible("Halloween",date(2027,11,4),"Weighted"))
    def test_solar(self):
        self.assertIsNone(s.eligible("Solar",date(2027,1,1),"Hybrid"))
    def test_missing_provider(self):
        self.assertIsNone(s.eligible("Hanukkah",date(2026,12,4),"Hybrid"))
        self.assertIsNone(s.eligible("Zodiac",date(2026,12,4),"Hybrid"))
    def test_protected(self):
        d=date(2026,12,31); rise=datetime(2026,12,31,7,tzinfo=timezone.utc); setting=rise.replace(hour=17)
        now=datetime(2027,1,1,0,30,tzinfo=timezone.utc)
        items=s.candidates(now,{d:(rise,setting)},s.DEFAULT_OFFSETS,{"New Year","Christmas"},"Hybrid")
        self.assertEqual(s.choose(items,"Hybrid")["name"],"New Year")
    def test_stable(self):
        a=[{"key":"x","priority":90,"weight":20,"protected":False},{"key":"y","priority":10,"weight":1,"protected":False}]
        self.assertEqual(s.choose(a,"Weighted","y")["key"],"y")
        self.assertEqual(s.choose(a,"Priority")["key"],"x")

    def test_fixed_overnight_uses_start_date(self):
        c=importlib.import_module(package.__name__+".schedule_config")
        now=datetime(2026,12,26,0,30,tzinfo=timezone.utc)
        windows={"evening":c.Window(c.Endpoint("fixed",22*60),c.Endpoint("fixed",2*60))}
        items=s.candidates(now,{},s.DEFAULT_OFFSETS,{"New Year","Christmas","Winter"},"Hybrid",windows=windows)
        self.assertEqual({i["name"] for i in items},{"Christmas","Winter"})
        self.assertTrue(all(i["key"].startswith("2026-12-25:evening") for i in items))
        self.assertEqual(items[0]["end"],datetime(2026,12,26,2,tzinfo=timezone.utc))

    def test_missing_sun_only_affects_dependent_window(self):
        c=importlib.import_module(package.__name__+".schedule_config")
        now=datetime(2026,12,25,6,tzinfo=timezone.utc)
        windows={"morning":c.Window(c.Endpoint("fixed",300),c.Endpoint("fixed",480)),
                 "evening":c.Window(c.Endpoint("sunset",-90),c.Endpoint("sunset",150))}
        items=s.candidates(now,{},s.DEFAULT_OFFSETS,{"Christmas"},"Hybrid",windows=windows)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["window"],"morning")

    def test_new_year_extension_optional_and_never_shortens(self):
        c=importlib.import_module(package.__name__+".schedule_config")
        now=datetime(2027,1,1,0,30,tzinfo=timezone.utc)
        windows={"evening":c.Window(c.Endpoint("fixed",17*60),c.Endpoint("fixed",23*60))}
        items=s.candidates(now,{},s.DEFAULT_OFFSETS,{"New Year","Christmas"},"Hybrid",windows=windows)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["name"],"New Year")
        self.assertTrue(items[0]["protected"])
        self.assertEqual(items[0]["end"],datetime(2027,1,1,1,tzinfo=timezone.utc))
        self.assertEqual(s.candidates(now,{},s.DEFAULT_OFFSETS,{"New Year","Christmas"},"Hybrid",
                                      windows=windows,new_year_extension=False),[])
        longer={"evening":c.Window(c.Endpoint("fixed",17*60),c.Endpoint("fixed",2*60))}
        items=s.candidates(now,{},s.DEFAULT_OFFSETS,{"New Year"},"Hybrid",windows=longer)
        self.assertEqual(items[0]["end"],datetime(2027,1,1,2,tzinfo=timezone.utc))

    def test_hanukkah_night_overnight_and_no_sun(self):
        c=importlib.import_module(package.__name__+".schedule_config")
        day=date(2026,12,4); now=datetime(2026,12,5,0,30,tzinfo=timezone.utc)
        windows={"evening":c.Window(c.Endpoint("fixed",17*60),c.Endpoint("fixed",2*60))}
        anchors={day:(None,datetime(2026,12,4,16,30,tzinfo=timezone.utc))}
        items=s.candidates(now,anchors,s.DEFAULT_OFFSETS,{"Hanukkah","Christmas"},"Hybrid",night=1,
                           hanukkah_start=day,windows=windows)
        self.assertTrue(any(i["name"]=="Hanukkah" and i["protected"] for i in items))
        for a,n in (({},1),(anchors,2)):
            items=s.candidates(now,a,s.DEFAULT_OFFSETS,{"Hanukkah"},"Hybrid",night=n,
                               hanukkah_start=day,windows=windows)
            self.assertEqual(items,[])

    def test_overlapping_windows_are_not_combined(self):
        c=importlib.import_module(package.__name__+".schedule_config")
        programming=importlib.import_module(package.__name__+".programming")
        now=datetime(2026,12,25,18,tzinfo=timezone.utc)
        windows={"morning":c.Window(c.Endpoint("fixed",16*60),c.Endpoint("fixed",20*60)),
                 "evening":c.Window(c.Endpoint("fixed",17*60),c.Endpoint("fixed",23*60))}
        items=s.candidates(now,{},s.DEFAULT_OFFSETS,{"Christmas","Winter"},"Weighted",windows=windows)
        self.assertEqual(len(items),4)
        plan=programming.make_plan(items,{"Christmas":[("Christmas",90)],"Winter":[("Winter",90)]},"Weighted")
        self.assertEqual(plan["window"],"evening")
        self.assertEqual(plan["start"].hour,17)
        self.assertEqual(plan["end"].hour,23)
