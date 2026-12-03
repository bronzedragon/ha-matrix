import unittest
import importlib.util
from pathlib import Path
from datetime import date,datetime,timezone
spec=importlib.util.spec_from_file_location("schedule_rules",Path(__file__).resolve().parents[1]/"custom_components/matrix_display/schedule_rules.py")
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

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
