import importlib
import sys
import types
import unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
package=types.ModuleType("notification_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"matrix_display")]
sys.modules[package.__name__]=package
n=importlib.import_module(package.__name__+".notifications")

class Notifications(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,3,12,tzinfo=timezone.utc)
        self.plan={"protected":False,"end":self.now+timedelta(hours=1)}
        self.event=n.Notification("id","lunar_blue",self.now+timedelta(days=14),"Blue Moon","lunar")
        self.displays={"lunar_blue":None}
        self.select=lambda options,weights,k:[options[-1]]
    def test_window(self):
        self.assertEqual(n.pending([self.event,self.event],self.now,{},self.displays),[self.event])
        self.assertEqual(n.pending([self.event],self.now-timedelta(days=1),{},self.displays),[])
        self.assertEqual(n.pending([self.event],self.event.instant+timedelta(days=3),{},self.displays),[self.event])
        self.assertEqual(n.pending([self.event],self.event.instant+timedelta(days=4),{},self.displays),[])
    def test_protection(self):
        for plan in [None,{"protected":True,"end":self.plan["end"]},{"protected":False,"end":self.now+timedelta(seconds=149)}]:
            self.assertIsNone(n.choose([self.event],self.now,{},plan,self.displays,self.select))
    def test_dedup_and_cooldown(self):
        self.assertIsNone(n.choose([self.event],self.now,{self.event.key:self.now.isoformat()},self.plan,self.displays,self.select))
        self.assertIsNone(n.choose([self.event],self.now,{"another":self.now.isoformat()},self.plan,self.displays,self.select))
        self.assertEqual(n.choose([self.event],self.now,{},self.plan,self.displays,self.select),self.event)
    def test_sequence(self):
        steps=n.stages(self.event,self.now)
        self.assertEqual(sum(x[1] for x in steps),118)
        self.assertIn("IN 14 DAYS",steps[0][2])
        self.assertEqual(steps[1][0],"lunar_blue")
    def test_solar_local_only(self):
        records=[{"summary":"Solar eclipse (total)","start":self.now.isoformat()},{"summary":"Local solar eclipse (total)","start":self.now.isoformat()},{"summary":"Perihelion","start":self.now.isoformat()}]
        displays={"total":types.SimpleNamespace(name="Total Solar Eclipse")}
        events=n.solar_events(records,displays,set(n.SOLAR_FILTERS))
        self.assertEqual([e.display for e in events],["total",None])
        self.assertEqual(len(n.solar_events(records,displays,{"perihelion"})),1)
    def test_neutral(self):
        self.assertIsNone(n.choose([self.event],self.now,{},self.plan,self.displays,lambda options,weights,k:[options[0]]))
    def test_history_expiry(self):
        self.assertEqual(n.clean_history({"old":(self.now-timedelta(days=21)).isoformat(),"bad":"no"},self.now),{})
    def test_configurable_policy_and_showcase_guard(self):
        policy=n.NoticePolicy(lookahead=2,lookback=0,cooldown=0)
        self.assertEqual(n.pending([self.event],self.now,{},self.displays,policy),[])
        near=n.Notification("near","lunar_blue",self.now+timedelta(days=1),"Blue Moon","lunar")
        self.assertEqual(n.choose([near],self.now,{"another":self.now.isoformat()},self.plan,self.displays,self.select,policy),near)
        self.assertIsNone(n.choose([near],self.now,{},dict(self.plan,showcase=True),self.displays,self.select,policy))
        self.assertEqual(n.pending([near],self.now,{},self.displays,n.NoticePolicy(lunar_weight=0)),[])
        weights=[]
        def chooser(options,weights_arg=None,k=1,**kwargs):
            weights.extend(kwargs["weights"]); return [options[-1]]
        n.choose([near],self.now,{},self.plan,self.displays,chooser,n.NoticePolicy(lunar_weight=200,no_notice_weight=30))
        self.assertEqual(weights,[30,38])
