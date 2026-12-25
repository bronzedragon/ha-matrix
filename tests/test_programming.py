import asyncio
import importlib
import json
import sys
import types
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo
from calendar_fixture import native, Sources, OPTIONS

ROOT=Path(__file__).resolve().parents[1]/"custom_components/matrix_display"
package=types.ModuleType("matrix_programming_fixture")
package.__path__=[str(ROOT)]
sys.modules[package.__name__]=package
p=importlib.import_module(package.__name__+".programming")
s=importlib.import_module(package.__name__+".schedule_rules")
cp=importlib.import_module(package.__name__+".calendar_policy")
Playback=importlib.import_module(package.__name__+".playlist").Playback
LIBRARY=json.loads((ROOT/"playlists.json").read_text())["playlists"]
CATALOG={n:[(name,sec) for name,sec in v["slots"]] for n,v in LIBRARY.items()}


def candidates(day,mode="Hybrid",night=None,zodiac="Capricorn",hour=17,factors=None):
    now=datetime.combine(day,datetime.min.time(),timezone.utc).replace(hour=hour)
    anchors={day:(now.replace(hour=7),now.replace(hour=17))}
    return s.candidates(now,anchors,s.DEFAULT_OFFSETS,set(CATALOG),mode,night,zodiac,
                        day-timedelta(days=night-1) if night else None,factors,native=native(cp))


class ProgrammingTests(unittest.TestCase):
    def test_december_23_full_airtime(self):
        items=candidates(date(2026,12,23))
        plan=p.make_plan(items,CATALOG,"Hybrid","test")
        self.assertEqual(plan["weights"],{"Christmas":85,"Winter":10,"Zodiac":5})
        guide=p.build_programs(plan,CATALOG)
        self.assertEqual(p.airtime(guide),{"Christmas":12180,"Winter":1500,"Zodiac":720})
        self.assertEqual(guide[0].start,plan["start"])
        self.assertEqual(guide[-1].end,plan["end"])
        self.assertTrue(all(a.end==b.start for a,b in zip(guide,guide[1:])))
        self.assertTrue(all(a.display!=b.display for a,b in zip(guide,guide[1:])))
        self.assertEqual(sum(x.seconds for x in guide),14400)
        self.assertEqual(guide,p.build_programs(p.make_plan(list(reversed(items)),CATALOG,"Hybrid","test"),CATALOG))
        self.assertEqual(p.current_index(guide,guide[24].start+timedelta(seconds=12)),24)
        self.assertIsNone(p.current_index(guide,plan["end"]))

    def test_holiday_transition(self):
        for day,expected in [(date(2026,12,23),None),(date(2026,12,25),None),
                             (date(2026,12,26),(95,15)),(date(2026,12,30),(95,70)),
                             (date(2027,1,1),(95,90)),(date(2027,1,2),None)]:
            self.assertEqual(native(cp).eligible("New Year",day,"Hybrid"),expected)
        self.assertIsNone(native(cp).eligible("New Year",date(2026,12,26),"Priority"))
        self.assertEqual(native(cp).eligible("Christmas",date(2026,12,25),"Hybrid"),(90,95))
        self.assertIsNone(native(cp).eligible("Zodiac",date(2026,12,24),"Hybrid",zodiac="Capricorn"))
        self.assertIsNone(native(cp).eligible("Zodiac",date(2026,12,23),"Hybrid"))

    def test_priority_and_protection(self):
        day=date(2026,12,23)
        priority=p.make_plan(candidates(day,"Priority"),CATALOG,"Priority")
        self.assertEqual(list(priority["weights"]),["Christmas"])
        hanukkah=p.make_plan(candidates(day,night=2),CATALOG,"Hybrid")
        self.assertEqual(list(hanukkah["weights"]),["Hanukkah"])
        self.assertTrue(hanukkah["protected"])
        nye=p.make_plan(candidates(date(2026,12,31)),CATALOG,"Hybrid")
        self.assertEqual(list(nye["weights"]),["New Year"])
        self.assertEqual(nye["end"],datetime(2027,1,1,1,tzinfo=timezone.utc))
        mixed=p.make_plan(candidates(date(2026,12,31),"Weighted"),CATALOG,"Weighted")
        self.assertGreater(len(mixed["weights"]),1)
        self.assertTrue(mixed["protected"]) # no notifications in protected window

    def test_missing_and_disabled_collections(self):
        items=candidates(date(2026,12,23),zodiac=None)
        plan=p.make_plan(items,{"Christmas":CATALOG["Christmas"]},"Hybrid")
        self.assertEqual(plan["weights"],{"Christmas":85})
        self.assertIsNone(p.make_plan(items,{},"Hybrid"))

    def test_factors(self):
        plan=p.make_plan(candidates(date(2026,12,23),factors={"Christmas":50,"Winter":200}),CATALOG,"Hybrid")
        self.assertEqual(plan["weights"],{"Christmas":42.5,"Winter":20,"Zodiac":5})
        guide=p.build_programs(plan,CATALOG)
        for name,weight in plan["weights"].items():
            self.assertLessEqual(abs(p.airtime(guide)[name]-14400*weight/67.5),300)

    def test_different_durations_allocate_time_not_slots(self):
        start=datetime(2026,12,23,17,tzinfo=timezone.utc)
        plan={"key":"equal","start":start,"end":start+timedelta(minutes=60),"weights":{"long":1,"short":1}}
        guide=p.build_programs(plan,{"long":[("a",300)],"short":[("b",60)]})
        self.assertEqual(p.airtime(guide),{"long":1800,"short":1800})
        self.assertEqual(sum(x.collection=="short" for x in guide),30)
        self.assertEqual(sum(x.collection=="long" for x in guide),6)

    def test_tail_and_dst(self):
        zone=ZoneInfo("America/New_York")
        start=datetime(2026,11,1,0,tzinfo=zone)
        end=datetime(2026,11,1,3,tzinfo=zone)
        guide=p.build_programs({"key":"dst","start":start,"end":end,"weights":{"a":1}},
                               {"a":[("a",900)]})
        self.assertEqual(sum(x.seconds for x in guide),14400)
        self.assertEqual(guide[-1].end,end)
        short=p.build_programs({"key":"short","start":start,"end":p.at(start,125),"weights":{"a":1}},
                               {"a":[("a",120)]})
        self.assertEqual([x.seconds for x in short],[120,5])

    def test_skip_preserves_next_and_window(self):
        plan=p.make_plan(candidates(date(2026,12,23)),CATALOG,"Hybrid")
        guide=p.build_programs(plan,CATALOG)
        now=p.at(guide[0].start,20)
        shifted=p.skip_program(guide,0,now,plan,CATALOG)
        self.assertEqual(shifted[0].end,now)
        self.assertEqual(shifted[1].start,now)
        self.assertEqual(shifted[1].display,guide[1].display)
        self.assertEqual(shifted[-1].end,plan["end"])
        self.assertEqual(sum(x.seconds for x in shifted),14400)


class FakeRenderer:
    def __init__(self):
        self.enabled=False
        self.data={"mac":"fixture"}
        self.changed=lambda:None
        self.night="Auto"
        self.production={name:types.SimpleNamespace(name=name) for slots in CATALOG.values()
                         for name,_ in slots if name!="$zodiac"}
        self.production["Zodiac Capricorn"]=types.SimpleNamespace(name="Zodiac Capricorn")
        self.displays=self.production
        self.task=None
        self.gate=None
        self.state="idle"
        self.error=None
        self.calls=[]
        self.stops=0

    async def authorize(self,value):
        self.enabled=value

    async def play_slot(self,key,seconds,text=None):
        if not self.enabled: raise ValueError("unauthorized")
        self.calls.append((key,seconds))
        self.state="playing"
        self.gate=asyncio.Event()
        async def wait():
            await self.gate.wait()
            self.state="idle"
        self.task=asyncio.create_task(wait())

    async def stop(self):
        self.stops+=1
        if self.task and not self.task.done():
            self.gate.set()
            await self.task
        self.state="idle"


class ProgrammingRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def setup_playback(self,enabled=True,auto=True):
        self.now=datetime(2026,12,23,15,30,tzinfo=timezone.utc)
        def anchors(now):
            return {now.date():(now.replace(hour=7,minute=0,second=0,microsecond=0),
                               now.replace(hour=17,minute=0,second=0,microsecond=0))}
        self.r=FakeRenderer()
        self.pb=Playback(self.r,LIBRARY,lambda:self.now,anchors,lambda:(None,"Capricorn",None),
                         settings={"renderer_enabled":enabled,"auto":auto},window_options=OPTIONS,calendar_sources=Sources())
        self.addAsyncCleanup(self.pb.shutdown)
        return self.pb

    async def wait_for(self,predicate):
        for _ in range(100):
            if predicate(): return
            await asyncio.sleep(0)
        self.fail("playback did not reach expected state")

    async def complete_current(self):
        self.now=self.pb.current_program.end
        self.r.gate.set()
        await self.wait_for(lambda:self.pb.current_program is not None and
                           self.pb.current_program.start==self.now)

    async def test_absolute_resume_and_controls(self):
        pb=self.setup_playback()
        self.now+=timedelta(minutes=26)
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        idx=p.current_index(pb.programs,self.now)
        self.assertEqual(pb.current_program,pb.programs[idx])
        self.assertEqual(self.r.calls[0][0],pb.programs[idx].display)
        self.assertLess(self.r.calls[0][1],pb.programs[idx].seconds)
        original=pb.task
        await pb.evaluate()
        self.assertIs(pb.task,original)
        await pb.stop()
        self.assertTrue(pb.override)
        await pb.evaluate()
        self.assertEqual(len(self.r.calls),1)
        await pb.resume()
        await self.wait_for(lambda:len(self.r.calls)==2)
        await pb.authorize(False)
        self.assertFalse(pb.auto)
        self.assertEqual(pb.owner,"idle")

    async def test_disabled_renderer_does_not_write(self):
        pb=self.setup_playback(enabled=False)
        await pb.evaluate()
        self.assertGreater(len(pb.programs),0)
        self.assertEqual(self.r.calls,[])

    async def test_skip_and_replan_at_boundary(self):
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        upcoming=pb.programs[1].display
        self.now+=timedelta(seconds=20)
        await pb.next()
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.assertEqual(self.r.calls[1][0],upcoming)
        self.assertEqual(pb.current_program.start,self.now)
        pb.persist_controls=AsyncMock()
        old_key=pb.plan["key"]
        await pb.set_airtime_factor("Winter",300)
        self.assertEqual(pb.plan["key"],old_key)
        self.assertIsNotNone(pb.pending_programming)
        self.assertEqual(pb.settings()["airtime_factors"]["Winter"],300)
        pb.persist_controls.assert_awaited_once()
        await self.complete_current()
        self.assertEqual(pb.plan["weights"]["Winter"],30)
        self.assertIsNone(pb.pending_programming)

    async def test_removed_collection_immediate(self):
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        current=pb.current_program.collection
        pb.enabled.remove(current)
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.assertNotEqual(pb.current_program.collection,current)

    async def test_manual_play_and_resume(self):
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        pb.selected="Winter"
        pb.repeat=False
        await pb.manual_playlist()
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.assertTrue(pb.override)
        self.assertEqual(pb.owner,"manual")
        self.assertEqual(self.r.calls[-1][0],"Snowfall")
        await pb.resume()
        await self.wait_for(lambda:len(self.r.calls)==3)
        self.assertFalse(pb.override)
        self.assertEqual(pb.owner,"automatic")

    async def test_window_end_stops_and_clears_guide(self):
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        self.now=pb.plan["end"]
        await pb.evaluate()
        self.assertEqual(pb.owner,"idle")
        self.assertIsNone(pb.plan)
        self.assertEqual(pb.programs,[])
        self.assertEqual(len(self.r.calls),1)

    async def test_weight_storage_failure_rolls_back(self):
        pb=self.setup_playback()
        pb.persist_controls=AsyncMock(side_effect=OSError("disk full"))
        with self.assertRaises(OSError):
            await pb.set_airtime_factor("Christmas",200)
        self.assertEqual(pb.airtime_factors["Christmas"],100)
        with self.assertRaises(ValueError):
            await pb.set_airtime_factor("Christmas",0)

    async def test_protected_notification_guard(self):
        pb=self.setup_playback()
        pb.notice=AsyncMock()
        pb.reserve_notice=AsyncMock()
        await pb._play_notice({"protected":True})
        pb.notice.assert_not_called()
        pb.reserve_notice.assert_not_awaited()

    async def test_boundary_notification_reservation(self):
        pb=self.setup_playback()
        notices=importlib.import_module(package.__name__+".notifications")
        event=notices.Notification("fixture",None,self.now,"Equinox","solar")
        pb.notice=lambda *args:event
        pb.reserve_notice=AsyncMock()
        pb.finish_notice=AsyncMock()
        # finish_notice is synchronous (matching the provider)
        finished=[]
        pb.finish_notice=lambda:finished.append(True)
        plan={"protected":False,"end":self.now+timedelta(minutes=30)}
        task=asyncio.create_task(pb._play_notice(plan))
        await self.wait_for(lambda:len(self.r.calls)==1)
        self.r.gate.set()
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.r.gate.set()
        await task
        pb.reserve_notice.assert_awaited_once_with(event)
        self.assertEqual(finished,[True])

    async def test_window_options_replan_and_preserve_legacy(self):
        cfg=importlib.import_module(package.__name__+".schedule_config")
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        old_key=pb.plan["key"]
        fixed=cfg.Window(cfg.Endpoint("fixed",15*60),cfg.Endpoint("fixed",18*60))
        options=cfg.update_window_options(OPTIONS,pb.offsets,"evening",fixed,False)
        await pb.update_window_options(options)
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.assertNotEqual(pb.plan["key"],old_key)
        self.assertEqual((pb.plan["start"].hour,pb.plan["end"].hour),(15,18))
        self.assertEqual(pb.settings()["offsets"],s.DEFAULT_OFFSETS)
        self.assertFalse(pb.new_year_extension)
        self.assertTrue(pb.auto and self.r.enabled)
        self.assertEqual(pb.owner,"automatic")
        # Changing an inactive window doesn't stop the current slot.
        task=pb.task
        options=cfg.update_window_options(options,pb.offsets,"morning",cfg.Window(cfg.Endpoint("fixed",360),cfg.Endpoint("fixed",480),False))
        await pb.update_window_options(options)
        self.assertIs(pb.task,task)
        # Changing an active window to disabled stops automatic writes.
        options=cfg.update_window_options(options,pb.offsets,"evening",cfg.Window(fixed.start,fixed.stop,False),False)
        await pb.update_window_options(options)
        self.assertIsNone(pb.plan)
        self.assertEqual(pb.owner,"idle")
        self.assertTrue(pb.auto and self.r.enabled)

    async def test_window_update_preserves_manual_override(self):
        cfg=importlib.import_module(package.__name__+".schedule_config")
        pb=self.setup_playback()
        pb.selected="Christmas"
        await pb.manual_playlist()
        await self.wait_for(lambda:len(self.r.calls)==1)
        task=pb.task
        options=cfg.update_window_options(OPTIONS,pb.offsets,"evening",
            cfg.Window(cfg.Endpoint("fixed",900),cfg.Endpoint("fixed",1080)),False)
        await pb.update_window_options(options)
        self.assertIs(pb.task,task)
        self.assertEqual(pb.owner,"manual")
        self.assertTrue(pb.override)
        self.assertEqual(len(self.r.calls),1)
        await pb.resume()
        await self.wait_for(lambda:len(self.r.calls)==2)
        self.assertEqual(pb.owner,"automatic")

    async def test_native_calendar_loss_and_recovery(self):
        pb=self.setup_playback()
        await pb.evaluate()
        await self.wait_for(lambda:len(self.r.calls)==1)
        self.assertIn("Christmas",pb.plan["weights"])
        pb.calendar_sources.records_value=None
        await pb.evaluate()
        self.assertNotIn("Christmas",pb.plan["weights"])
        self.assertIn("Winter",pb.plan["weights"])
        self.assertEqual(pb.calendar_status["holidays"]["Christmas"]["status"],"unavailable")
        from calendar_fixture import EVENTS
        pb.calendar_sources.records_value=EVENTS
        await pb.evaluate()
        plan=pb.pending_programming[0] if pb.pending_programming else pb.plan
        self.assertIn("Christmas",plan["weights"])
        self.assertEqual(pb.calendar_status["holidays"]["Christmas"]["status"],"ready")

    async def test_clear_mapping_preserves_manual_playback_and_windows(self):
        pb=self.setup_playback()
        pb.selected="Christmas"
        await pb.manual_playlist()
        await self.wait_for(lambda:len(self.r.calls)==1)
        task=pb.task
        options=cp.update_mapping(OPTIONS,"Christmas",None)
        await pb.update_window_options(options)
        self.assertIs(pb.task,task)
        self.assertTrue(pb.override)
        self.assertNotIn("Christmas",pb.plan["weights"])
        self.assertEqual(pb.calendar_status["holidays"]["Christmas"]["status"],"unmapped")
        self.assertEqual(pb.offsets,s.DEFAULT_OFFSETS)
