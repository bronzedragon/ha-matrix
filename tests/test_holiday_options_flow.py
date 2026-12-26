"""Exercise options-flow transitions with lightweight HA API doubles.

Real HA selector rendering and the installed user's calendars still require
physical acceptance. This tests the integration's actual flow methods.
"""
import importlib
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch

ROOT=Path(__file__).resolve().parents[1]/"custom_components/matrix_display"
PACKAGE="matrix_holiday_flow_fixture"

class Flow:
    def __init_subclass__(cls,**kwargs):
        super().__init_subclass__()
    def async_show_form(self,**kwargs): return {"type":"form",**kwargs}
    def async_show_menu(self,**kwargs): return {"type":"menu",**kwargs}
    def async_create_entry(self,**kwargs): return {"type":"create_entry",**kwargs}

class Field:
    def __init__(self,key,**kwargs):
        self.key=key
        self.default=kwargs.get("default")

class Selector:
    def __init__(self,config): self.config=config

def load_flow():
    package=types.ModuleType(PACKAGE)
    package.__path__=[str(ROOT)]
    ha=types.ModuleType("homeassistant")
    ha.config_entries=NS(ConfigFlow=Flow,OptionsFlow=Flow)
    helpers=types.ModuleType("homeassistant.helpers")
    helpers.entity_registry=NS(async_get=lambda hass:NS(entities=hass.entries))
    helpers.selector=NS(SelectSelector=Selector,SelectSelectorConfig=lambda **kw:kw,
        SelectSelectorMode=NS(DROPDOWN="dropdown"), NumberSelector=Selector,
        NumberSelectorConfig=lambda **kw:kw, NumberSelectorMode=NS(BOX="box"))
    modules={
      PACKAGE:package,
      "homeassistant":ha,
      "homeassistant.core":NS(callback=lambda f:f),
      "homeassistant.helpers":helpers,
      "homeassistant.util":NS(dt=NS()),
      "homeassistant.helpers.storage":NS(Store=object),
      "homeassistant.helpers.aiohttp_client":NS(async_get_clientsession=lambda hass:None),
      "voluptuous":NS(Schema=lambda value:value,Required=Field,In=lambda x:x),
      "aiohttp":NS(ClientError=type("ClientError",(Exception,),{})),
      PACKAGE+".providers":NS(get_calendar_events=AsyncMock()),
    }
    with patch.dict(sys.modules,modules):
        return importlib.import_module(PACKAGE+".config_flow")

m=load_flow()

def field(result,key):
    return next((f,v) for f,v in result["data_schema"].items() if f.key==key)

class HolidayFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.flow=m.MatrixOptionsFlow()
        self.flow.config_entry=NS(options={})
        entries={eid:NS(entity_id=eid,platform=platform,domain="calendar",disabled_by=disabled)
                 for eid,platform,disabled in [
                     ("calendar.us","holiday",None),("calendar.family","local_calendar",None),
                     ("calendar.disabled","holiday","user")]}
        states={eid:NS(name=eid,state="off") for eid in entries}
        self.flow.hass=NS(entries=entries,states=states)
        self.flow._event_choices=AsyncMock(return_value=(("Christmas Day","New Year's Day","Christmas Day (observed)"),None))

    async def test_manual_picker_and_exact_preselection(self):
        result=await self.flow.async_step_holiday()
        f,sel=field(result,"collection")
        self.assertEqual(f.default,"Christmas")
        self.assertEqual(sel.config["mode"],"dropdown")
        self.assertIn({"value":"Christmas","label":"Christmas — not mapped"},sel.config["options"])
        result=await self.flow.async_step_holiday({"collection":"Christmas"})
        f,sel=field(result,"calendar")
        self.assertEqual(result["step_id"],"holiday_calendar")
        self.assertEqual(f.default,"calendar.us")
        self.assertEqual({x["value"] for x in sel.config["options"]},{"none","calendar.us","calendar.family"})
        result=await self.flow.async_step_holiday_calendar({"calendar":"calendar.family"})
        self.assertEqual(result["step_id"],"holiday_event")
        self.assertEqual(field(result,"summary")[0].default,"Christmas Day")
        result=await self.flow.async_step_holiday_event({"summary":"Christmas Day","lead_in":30,"lead_out":12})
        self.assertEqual(result["type"],"create_entry")
        self.assertEqual(result["data"]["holiday_mappings"]["Christmas"]["calendar"],"calendar.family")

    async def test_bulk_preview_review_and_preserve(self):
        self.flow.config_entry.options={"holiday_showcases":{"Christmas":{"enabled":True}}}
        result=await self.flow.async_step_holiday_auto()
        self.assertEqual(field(result,"calendar")[0].default,"calendar.us")
        result=await self.flow.async_step_holiday_auto({"calendar":"calendar.us"})
        self.assertEqual(result["step_id"],"holiday_auto_review")
        f,sel=field(result,"collections")
        self.assertTrue(sel.config["multiple"])
        self.assertEqual(set(f.default),{"Christmas","New Year"})
        self.assertNotIn("holiday_mappings",self.flow.config_entry.options)
        result=await self.flow.async_step_holiday_auto_review({"collections":["Christmas"]})
        self.assertEqual(result["type"],"create_entry")
        self.assertEqual(set(result["data"]["holiday_mappings"]),{"Christmas"})
        self.assertEqual(result["data"]["holiday_showcases"],self.flow.config_entry.options["holiday_showcases"])

    async def test_no_calendars_and_no_unintentional_removal(self):
        self.flow.hass.entries={}
        result=await self.flow.async_step_holiday({"collection":"Christmas"})
        self.assertEqual(result["errors"]["base"],"no_calendars")
        result=await self.flow.async_step_holiday_calendar({})
        self.assertEqual(result["type"],"form")
        result=await self.flow.async_step_holiday_auto()
        self.assertEqual(result["errors"]["base"],"no_calendars")

    async def test_multiple_native_calendars_require_explicit_selection(self):
        self.flow.hass.entries["calendar.uk"]=NS(entity_id="calendar.uk",platform="holiday",domain="calendar",disabled_by=None)
        result=await self.flow.async_step_holiday({"collection":"Christmas"})
        self.assertIsNone(field(result,"calendar")[0].default)
        result=await self.flow.async_step_holiday_auto()
        self.assertIsNone(field(result,"calendar")[0].default)

    async def test_bulk_no_match_and_unavailable(self):
        self.flow._event_choices.return_value=(("Christmas Day (observed)",),None)
        result=await self.flow.async_step_holiday_auto({"calendar":"calendar.us"})
        self.assertEqual(result["errors"]["base"],"no_suggestions")
        self.flow._event_choices.return_value=((),"calendar_unavailable")
        result=await self.flow.async_step_holiday_auto({"calendar":"calendar.us"})
        self.assertEqual(result["errors"]["base"],"calendar_unavailable")

    async def test_preview_becomes_stale(self):
        await self.flow.async_step_holiday_auto({"calendar":"calendar.us"})
        self.flow._event_choices.return_value=(("Christmas Day",),None)
        result=await self.flow.async_step_holiday_auto_review({"collections":["New Year"]})
        self.assertEqual(result["errors"]["base"],"invalid_mapping")
        self.assertEqual(self.flow.config_entry.options,{})
