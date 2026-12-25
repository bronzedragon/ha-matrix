import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
path=Path(__file__).resolve().parents[1]/"custom_components/matrix_display/calendar_sources.py"
spec=importlib.util.spec_from_file_location("calendar_sources_fixture",path)
m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)

class CalendarSourceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now=datetime(2026,12,6,12,tzinfo=timezone.utc)
        self.entries=[NS(entity_id="sensor.astro",platform="season",domain="sensor",disabled_by=None),
                      NS(entity_id="sensor.meteo",platform="season",domain="sensor",disabled_by=None),
                      NS(entity_id="sensor.disabled",platform="season",domain="sensor",disabled_by="user"),
                      NS(entity_id="calendar.us",platform="holiday",domain="calendar",disabled_by=None),
                      NS(entity_id="calendar.uk",platform="holiday",domain="calendar",disabled_by=None),
                      NS(entity_id="calendar.fake",platform="local_calendar",domain="calendar",disabled_by=None)]
        self.states={e.entity_id:NS(state="off") for e in self.entries}
        self.states["sensor.astro"]=NS(state="autumn")
        self.states["sensor.meteo"]=NS(state="winter")
        self.events=AsyncMock(return_value=[{"summary":"Christmas Day","start":"2026-12-25","end":"2026-12-26"}])
        self.sources=m.CalendarSources(lambda:self.entries,self.states.get,self.events,lambda:self.now)
    async def test_discovery_and_explicit_season(self):
        self.assertEqual(self.sources.choices("season"),("sensor.astro","sensor.meteo"))
        self.assertEqual(self.sources.choices("holiday"),("calendar.uk","calendar.us"))
        self.assertEqual(self.sources.season("sensor.astro"),"autumn")
        self.assertEqual(self.sources.season("sensor.meteo"),"winter")
        self.assertIsNone(self.sources.season(None))
        self.states["sensor.astro"]=NS(state="unavailable")
        self.assertIsNone(self.sources.season("sensor.astro"))
        self.assertIn("sensor.astro",self.sources.choices("season"))
    async def test_selected_cache_and_staleness(self):
        await self.sources.refresh(["calendar.us","calendar.fake"])
        self.events.assert_awaited_once()
        eid,start,end=self.events.call_args.args
        self.assertEqual(eid,"calendar.us")
        self.assertGreaterEqual((end-start).days,732)
        self.assertEqual(self.sources.summaries(eid),("Christmas Day",))
        self.assertIsNone(self.sources.records("calendar.uk"))
        self.assertIsNone(self.sources.records(eid,date(2030,1,1)))
        self.now+=m.TTL
        self.assertIsNone(self.sources.records(eid))
    async def test_failure_isolated_and_no_fallback(self):
        await self.sources.refresh()
        self.events.side_effect=[RuntimeError("offline"),[]]
        await self.sources.refresh()
        self.assertIsNone(self.sources.records("calendar.uk"))
        self.assertEqual(self.sources.records("calendar.us"),[])
        self.assertIn("calendar.uk",self.sources.errors)
        self.states["calendar.us"]=NS(state="unavailable")
        self.assertIsNone(self.sources.records("calendar.us"))
        self.sources.close()
        self.assertFalse(self.sources.cache)
    async def test_normalization(self):
        good={"summary":"New Year","start":"2027-01-01","end":"2027-01-02"}
        records=m.normalize([good,good,{},{"summary":"bad","start":"2027-01-02","end":"2027-01-01"}])
        self.assertEqual(records,(("New Year","2027-01-01","2027-01-02"),))

    async def test_combined_titles_and_explicit_cache_invalidation(self):
        self.events.return_value=[{"summary":"Christmas Day; Another holiday","start":"2026-12-25","end":"2026-12-26"}]
        await self.sources.refresh(["calendar.us"])
        self.assertEqual(self.sources.summaries("calendar.us"),("Another holiday","Christmas Day","Christmas Day; Another holiday"))
        self.states["calendar.us"]=NS(state="unavailable")
        self.assertIsNone(self.sources.records("calendar.us"))
        self.states["calendar.us"]=NS(state="off")
        self.assertIsNone(self.sources.records("calendar.us"))
        self.assertTrue(self.sources.due("calendar.us"))
        await self.sources.refresh(["calendar.us"])
        self.assertFalse(self.sources.due("calendar.us"))

    async def test_retry_at_six_hours_before_expiry(self):
        await self.sources.refresh(["calendar.us"])
        self.now+=timedelta(hours=5,minutes=59)
        self.assertFalse(self.sources.due("calendar.us"))
        self.now+=timedelta(minutes=1)
        self.assertTrue(self.sources.due("calendar.us"))
        self.assertIsNotNone(self.sources.records("calendar.us"))
        self.now+=timedelta(hours=1)
        self.assertIsNone(self.sources.records("calendar.us"))
