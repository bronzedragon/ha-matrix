import unittest
import importlib.util
import sys
import json
from datetime import datetime,timezone
from pathlib import Path
spec=importlib.util.spec_from_file_location("lunar",Path(__file__).resolve().parents[1]/"custom_components/matrix_display/lunar.py")
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)

class LunarTests(unittest.TestCase):
    def record(self,**kw):
        a={"event_id":"test","tags":["named_moon","blue_moon","supermoon"],"name_key":"wolf",**kw}
        return {"start":"2027-01-15T12:00:00+00:00","description":json.dumps(a)}
    def test_tags(self):
        self.assertEqual({n.display for n in m.parse_event(self.record())},{"lunar_named","lunar_blue","lunar_super"})
    def test_window(self):
        n=m.parse_event(self.record())
        for d,count in [(datetime(2027,1,1,tzinfo=timezone.utc),3),(datetime(2026,12,31,tzinfo=timezone.utc),0),(datetime(2027,1,18,tzinfo=timezone.utc),3),(datetime(2027,1,19,tzinfo=timezone.utc),0)]:
            self.assertEqual(len(m.eligible(n,d,set(m.FILTERS))),count)
    def test_filter(self):
        self.assertEqual(len(m.eligible(m.parse_event(self.record()),datetime(2027,1,15,tzinfo=timezone.utc),{"blue_moon"})),1)
    def eclipse(self,**kw):
        t="2027-01-15T12:00:00+00:00"; end="2027-01-15T13:00:00+00:00"
        return self.record(tags=["lunar_eclipse","total_lunar_eclipse"],local_visibility_start=t,visible_intervals=[[t,end]],**kw)
    def test_partial_only(self):
        self.assertEqual(m.parse_event(self.eclipse(eclipse_type="total",local_eclipse_type="partial",totality_visible=False))[0].display,"lunar_partial")
    def test_total(self):
        self.assertEqual(m.parse_event(self.eclipse(local_eclipse_type="total",totality_visible=True,visible_totality_seconds=3600,totality_intervals=[["2027-01-15T12:00:00+00:00","2027-01-15T13:00:00+00:00"]]))[0].display,"lunar_total")
    def test_dedup(self):
        n=m.parse_event(self.record(name_key="hunters",tags=["named_moon","hunters_moon"]))
        self.assertEqual(len(m.eligible(n+n,datetime(2027,1,15,tzinfo=timezone.utc),set(m.FILTERS))),1)
    def test_frames(self):
        for k,d in m.ART.items():
            for i in range(len(d.durations)):
                pixels=m.phase_frame("full_moon",20,20) if k=="lunar_phase" else m.lunar_frame(k,i,20,20)
                self.assertEqual(len(pixels),400)
                self.assertTrue(all(len(c)==6 and int(c,16)>=0 for c in pixels))
    def test_terrain_and_palette(self):
        self.assertEqual(len(m.TERRAIN),20)
        self.assertTrue(all(len(row)==20 and set(row)<=set("01234567") for row in m.TERRAIN))
        neutral=m.lunar_frame("lunar_named",0,20,20)
        blue=m.lunar_frame("lunar_blue",0,20,20)
        self.assertEqual([c!="000000" for c in neutral],[c!="000000" for c in blue])
        self.assertGreaterEqual(len(set(neutral)),5)
        self.assertEqual(neutral,m.lunar_frame("lunar_named",11,20,20))
        self.assertGreater(sum(c!="000000" for c in m.lunar_frame("lunar_super",0,20,20)),sum(c!="000000" for c in neutral))
    def test_eclipse_progression(self):
        full=m.lunar_frame("lunar_named",0,20,20)
        for key in ("lunar_partial","lunar_total"):
            self.assertEqual(m.lunar_frame(key,0,20,20),full)
            self.assertEqual(m.lunar_frame(key,23,20,20),full)
            self.assertNotEqual(m.lunar_frame(key,11,20,20),full)
        total=m.lunar_frame("lunar_total",11,20,20)
        self.assertTrue(all(c in m.BLOOD for c in total))
        partial=m.lunar_frame("lunar_partial",11,20,20)
        self.assertTrue(any(c in m.PALETTES["lunar_named"][1:] for c in partial))
    def test_harvest_rise(self):
        early=m.lunar_frame("lunar_harvest",0,20,20)
        late=m.lunar_frame("lunar_harvest",19,20,20)
        self.assertLess(sum(c!="000000" for c in early),sum(c!="000000" for c in late))
        self.assertEqual(late,m.lunar_frame("lunar_harvest",12,20,20))

    def test_phase_geometry(self):
        phases=[m.phase_frame(phase,20,20) for phase in m.PHASE_ORDER]
        counts=[sum(c!="000000" for c in pixels) for pixels in phases]
        self.assertEqual(counts[0],0)
        self.assertTrue(counts[0]<counts[1]<counts[2]<counts[3]<counts[4])
        self.assertEqual(counts[1:4],list(reversed(counts[5:])))
        self.assertEqual(phases[4],m.lunar_frame("lunar_named",0,20,20))
        self.assertTrue(all(c=="000000" for i,c in enumerate(phases[2]) if i%20<10))
        self.assertTrue(all(c=="000000" for i,c in enumerate(phases[6]) if i%20>=10))
        south=m.phase_frame("first_quarter",20,20,True)
        self.assertEqual(south,list(reversed(phases[2])))
        with self.assertRaises(ValueError): m.phase_frame(None,20,20)
