"""Holiday showcase calendar, clock guide, and policy regressions."""
import unittest
from datetime import date,datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock
from calendar_fixture import native, OPTIONS, EVENTS, event
from test_programming import p, cp, CATALOG
import test_programming
import importlib

# Reuse the existing pure package fixture, not HA imports.
sh=importlib.import_module(p.__package__+".showcase")
pc=importlib.import_module(p.__package__+".policy_options")
sc=importlib.import_module(p.__package__+".schedule_config")

class ShowcaseTests(unittest.TestCase):
    def test_actual_day_and_defaults(self):
        policies,errors=sh.load_showcase_options({})
        self.assertFalse(errors)
        self.assertTrue(policies["Christmas"].enabled)
        mapping=native(cp)
        for day,expected in [(date(2026,12,23),[]),(date(2026,12,25),["Christmas"]),(date(2026,12,26),[])]:
            self.assertEqual(sh.eligible_showcases(mapping,day,{"Christmas"},policies),expected)
        self.assertEqual(sh.eligible_showcases(native(cp,events=[]),date(2026,12,25),{"Christmas"},policies),[])
        self.assertEqual(sh.eligible_showcases(mapping,date(2026,12,25),set(),policies),[])
    def test_cadence_determinism_and_no_immediate_repeat(self):
        now=datetime(2026,12,25,tzinfo=ZoneInfo("America/New_York"))
        policy={"Christmas":sh.ShowcasePolicy(True)}
        args=(["Christmas"],policy,CATALOG,{"Christmas":95},{"Christmas":90},"fixture",[])
        plan,guide=sh.build_showcase(now,*args)
        self.assertEqual((plan,guide),sh.build_showcase(now.replace(hour=18),*args))
        self.assertEqual(guide[0].start,now)
        self.assertGreater(len(guide),45)
        for a,b in zip(guide,guide[1:]):
            self.assertTrue(15*60<=p.remaining(b.start,a.start)<=30*60)
            self.assertEqual(a.seconds,300)
            self.assertNotEqual(a.display,b.display)
        self.assertEqual(guide[-1].seconds,300)
        self.assertLessEqual(guide[-1].end.timestamp(),plan["end"].timestamp())
    def test_supplement_and_protected(self):
        now=datetime(2026,12,25,tzinfo=timezone.utc)
        first=now.replace(hour=7); last=now.replace(hour=11)
        occ=sc.Occurrence(now.date(),"morning",first,last)
        for mode in ("replace","supplement"):
            _,guide=sh.build_showcase(now,["Christmas"],{"Christmas":sh.ShowcasePolicy(True,mode=mode)},
               CATALOG,{"Christmas":95},{"Christmas":90},"fixture",[occ],[(now.replace(hour=16),now.replace(hour=20))])
            self.assertFalse(any(x.start.hour>=16 and x.start.hour<20 for x in guide))
            self.assertEqual(any(x.start<last and x.end>first for x in guide),mode=="replace")
    def test_dst_elapsed_and_midnight(self):
        for day,hours in [(date(2027,3,14),23),(date(2027,11,7),25)]:
            now=datetime.combine(day,datetime.min.time(),ZoneInfo("America/New_York"))
            plan,guide=sh.build_showcase(now,["Christmas"],{"Christmas":sh.ShowcasePolicy(True,15,15,5)},
                CATALOG,{"Christmas":95},{"Christmas":90},"fixture",[])
            self.assertEqual(p.remaining(plan["end"],plan["start"]),hours*3600)
            self.assertEqual(len(guide),hours*4)
            self.assertTrue(all(x.seconds==300 for x in guide))
    def test_overlapping_policies(self):
        now=datetime(2026,12,25,tzinfo=timezone.utc)
        names=["Christmas","New Year"]; weights={"Christmas":75,"New Year":25}; priorities={"Christmas":90,"New Year":95}
        policies={n:sh.ShowcasePolicy(True) for n in names}
        plan,guide=sh.build_showcase(now,names,policies,CATALOG,weights,priorities,"fixture",[])
        self.assertEqual(set(plan["collections"]),set(names))
        self.assertAlmostEqual(sum(x.collection=="Christmas" for x in guide)/len(guide),.75,delta=.04)
        policies["Christmas"]=sh.ShowcasePolicy(True,20,30,5)
        plan,guide=sh.build_showcase(now,names,policies,CATALOG,weights,priorities,"fixture",[])
        self.assertEqual(plan["collections"],["New Year"])
    def test_options_validation_and_priority(self):
        for kwargs in ({"min_interval":4},{"duration":15,"min_interval":15},{"max_interval":121},{"duration":True}):
            with self.assertRaises(ValueError): sh.ShowcasePolicy(**kwargs)
        policies,errors=sh.load_showcase_options({sh.OPTION:{"Christmas":{"duration":0}}})
        self.assertIn("Christmas",errors)
        self.assertFalse(policies["Christmas"].enabled)
        options=sh.update_showcase(OPTIONS,"Christmas",sh.ShowcasePolicy(True,20,25,5,"supplement"))
        self.assertEqual(options["holiday_mappings"],OPTIONS["holiday_mappings"])
        self.assertEqual(sh.load_showcase_options(options)[0]["Christmas"].mode,"supplement")
        self.assertEqual(pc.load_priorities(pc.update_priority(options,"Christmas",120))["Christmas"],120)

class ShowcaseRuntimeTests(unittest.IsolatedAsyncioTestCase):
    setup_playback=test_programming.ProgrammingRuntimeTests.setup_playback
    wait_for=test_programming.ProgrammingRuntimeTests.wait_for

    async def test_enable_skip_gap_and_manual_override(self):
        pb=self.setup_playback()
        self.now=datetime(2026,12,25,tzinfo=timezone.utc)
        await pb.set_showcase(True)
        await self.wait_for(lambda:pb.current_program is not None)
        self.assertTrue(pb.plan["showcase"])
        self.assertEqual(len(self.r.calls),1)
        self.assertEqual(self.r.calls[0][1],299)
        first=pb.current_program
        next_start=pb.programs[1].start
        self.now+=timedelta(minutes=1)
        await pb.next()
        await self.wait_for(lambda:pb.current_program is None and first.start.timestamp() in pb.showcase_skipped)
        self.assertEqual(pb.programs[0].start,next_start)
        await pb.next()
        self.assertEqual(len(self.r.calls),1)
        await pb.stop()
        await pb.evaluate()
        self.assertTrue(pb.override)
        self.assertEqual(len(self.r.calls),1)
        self.now=next_start
        await pb.resume()
        await self.wait_for(lambda:pb.current_program is not None)
        self.assertEqual(pb.current_program.start,next_start)

    async def test_disabled_renderer_and_nonholiday(self):
        pb=self.setup_playback(enabled=False)
        self.now=datetime(2026,12,25,tzinfo=timezone.utc)
        await pb.set_showcase(True)
        self.assertTrue(pb.showcase_plan)
        self.assertFalse(self.r.calls)
        self.now+=timedelta(days=1)
        await pb.evaluate()
        self.assertIsNone(pb.showcase_plan)
        self.assertFalse(self.r.calls)

    async def test_persist_failure_and_restart(self):
        pb=self.setup_playback()
        self.now=datetime(2026,12,25,1,tzinfo=timezone.utc)
        pb.persist_controls=AsyncMock(side_effect=RuntimeError("failed"))
        with self.assertRaises(RuntimeError): await pb.set_showcase(True)
        self.assertFalse(pb.showcase_enabled)
        pb.persist_controls=AsyncMock()
        await pb.set_showcase(True)
        self.assertTrue(pb.settings()["holiday_showcase_enabled"])
        guide=list(pb.showcase_programs)
        await pb.evaluate()
        self.assertEqual(pb.showcase_programs,guide)

    async def test_protection_and_source_failure(self):
        pb=self.setup_playback()
        self.now=datetime(2026,12,25,17,tzinfo=timezone.utc)
        pb.providers=lambda:(1,"Capricorn",self.now.date())
        await pb.set_showcase(True)
        self.assertTrue(pb.showcase_plan)
        self.assertTrue(pb.plan["protected"])
        self.assertFalse(pb.plan.get("showcase",False))
        await self.wait_for(lambda:pb.current_program is not None)
        self.assertEqual(pb.current_program.collection,"Hanukkah")
        self.assertFalse(any(p.start.hour>=17 and p.start.hour<19 for p in pb.showcase_programs))
        pb.calendar_sources.records_value=None
        await pb.evaluate()
        self.assertIsNone(pb.showcase_plan)
        self.assertTrue(pb.plan["protected"])

    async def test_supplement_respects_window_during_day(self):
        pb=self.setup_playback()
        self.now=datetime(2026,12,25,17,tzinfo=timezone.utc)
        options=sh.update_showcase(OPTIONS,"Christmas",sh.ShowcasePolicy(True,mode="supplement"))
        await pb.update_window_options(options)
        await pb.set_showcase(True)
        self.assertTrue(pb.showcase_plan)
        self.assertFalse(pb.plan.get("showcase",False))
        self.assertTrue(all(not (p.start.timestamp()<o.end.timestamp() and p.end.timestamp()>o.start.timestamp())
                            for p in pb.showcase_programs for o in pb.window_occurrences))
