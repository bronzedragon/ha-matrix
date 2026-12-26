"""Discover and configure WLED matrices without writing controller state."""
import asyncio
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector, entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN
from .wled import normalize_host, probe, geometry
from .schedule_config import (
    NEW_YEAR_OPTION, legacy_window, load_window_options, window_form_values,
    window_from_form, update_window_options,
)

from .calendar_sources import CalendarSources, discover
from .calendar_policy import (
    HOLIDAY_DEFAULTS, HolidayMapping, load_calendar_options, update_season, update_mapping,
    suggest_event, suggest_mappings, apply_suggestions,
)
from .providers import get_calendar_events
from .showcase import ShowcasePolicy, load_showcase_options, update_showcase
from .policy_options import (load_priorities, update_priority, NoticePolicy, load_notice_policy, update_notice_policy)
from dataclasses import asdict

PROBE_ERRORS = (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError)

class MatrixConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MatrixOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Allow existing native WLED entries or a manually supplied host."""
        choices = {'manual': 'Enter hostname manually'}
        for entry in self.hass.config_entries.async_entries('wled'):
            if entry.data.get('host'):
                choices[entry.entry_id] = entry.title
        if user_input is not None:
            selected = user_input['controller']
            if selected != 'manual':
                entry = self.hass.config_entries.async_get_entry(selected)
                if entry and entry.domain == 'wled' and entry.data.get('host'):
                    return await self.async_step_connect({'host': entry.data['host']})
                return self.async_abort(reason='cannot_connect')
            return await self.async_step_connect()
        return self.async_show_form(step_id='user', data_schema=vol.Schema({vol.Required('controller', default='manual'): vol.In(choices)}))

    async def async_step_zeroconf(self, discovery_info):
        host = discovery_info.host
        if ':' in host and not host.startswith('['):
            host = f'[{host}]'
        if discovery_info.port != 80:
            host = f'{host}:{discovery_info.port}'
        try:
            self._host = normalize_host(host)
            self._info = await probe(async_get_clientsession(self.hass), self._host)
        except PROBE_ERRORS:
            return self.async_abort(reason='cannot_connect')
        await self.async_set_unique_id(self._info['mac'])
        self._abort_if_unique_id_configured()
        if not self._info['matrix_width']:
            return self.async_abort(reason='not_matrix')
        self.context['title_placeholders'] = {'name': self._info['name']}
        return await self.async_step_geometry()

    async def async_step_connect(self, user_input=None):
        errors = {}
        old = self._get_reconfigure_entry() if self.source == 'reconfigure' else None
        if user_input is not None:
            try:
                self._host = normalize_host(user_input['host'])
                self._info = await probe(async_get_clientsession(self.hass), self._host)
            except PROBE_ERRORS:
                errors['base'] = 'cannot_connect'
            else:
                await self.async_set_unique_id(self._info['mac'])
                if old:
                    self._abort_if_unique_id_mismatch(reason='unique_id_mismatch')
                else:
                    self._abort_if_unique_id_configured()
                return await self.async_step_geometry()
        return self.async_show_form(step_id='connect', data_schema=vol.Schema({vol.Required('host', default=(user_input or {}).get('host', old.data['host'] if old else '')): str}), errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        return await self.async_step_connect(user_input)

    async def async_step_geometry(self, user_input=None):
        old = self._get_reconfigure_entry() if self.source == 'reconfigure' else None
        info = self._info
        choices = {'full': 'Full matrix'}
        choices.update({key: f"{s['name']} ({s['width']} × {s['height']})" for key,s in info['segments'].items()})
        errors = {}
        if user_input is not None:
            try:
                w,h = geometry(info, user_input['segment'], user_input.get('width',0), user_input.get('height',0))
            except ValueError:
                errors['base'] = 'dimensions'
            else:
                data = {'host':self._host, 'mac':info['mac'], 'width':w,'height':h,'segment':user_input['segment'],'name':user_input['name']}
                if old:
                    # Loaded entries have an update listener that owns reloads.
                    # Do not combine that listener with update_reload_and_abort.
                    self.hass.config_entries.async_update_entry(old,title=user_input['name'],data={**old.data,**data})
                    return self.async_abort(reason="reconfigure_successful")
                return self.async_create_entry(title=user_input['name'], data=data)
        previous = user_input or (old.data if old else {})
        selected = str(previous.get('segment','full'))
        fields = {vol.Required('name',default=previous.get('name',old.title if old else info['name'])):str,vol.Required('segment',default=selected if selected in choices else 'full'):vol.In(choices)}
        if not info['matrix_width']:
            fields.update({vol.Required('width',default=previous.get('width',20)):vol.All(vol.Coerce(int),vol.Range(min=1,max=256)),vol.Required('height',default=previous.get('height',20)):vol.All(vol.Coerce(int),vol.Range(min=1,max=256))})
        return self.async_show_form(step_id='geometry',data_schema=vol.Schema(fields),errors=errors,description_placeholders={'dimensions':f"{info['matrix_width']} × {info['matrix_height']}" if info['matrix_width'] else 'Manual'})

class MatrixOptionsFlow(config_entries.OptionsFlow):
    """Edit native calendar mappings and complete operating windows atomically."""

    async def async_step_init(self,user_input=None):
        return self.async_show_menu(step_id="init",menu_options=["morning","evening","season","holiday","holiday_auto","showcase","priority","notices"])

    async def async_step_morning(self,user_input=None):
        return await self._window("morning",user_input)

    async def async_step_evening(self,user_input=None):
        return await self._window("evening",user_input)

    async def _legacy_offsets(self):
        coordinator=getattr(self.config_entry,"runtime_data",None)
        playback=getattr(coordinator,"playback",None)
        if playback is not None:
            return playback.offsets
        # The options flow can also be opened while the entry is unloaded.
        store=Store(self.hass,1,f"{DOMAIN}.{self.config_entry.entry_id}.scheduler")
        settings=await store.async_load() or {}
        return settings.get("offsets",{})

    async def _window(self,name,user_input):
        offsets=await self._legacy_offsets()
        options=self.config_entry.options
        windows,extension,configuration_errors=load_window_options(options,offsets)
        existing=windows.get(name,legacy_window(name,{}))
        values=window_form_values(name,existing)
        values[NEW_YEAR_OPTION]=extension
        errors={}
        if user_input is not None:
            values.update(user_input)
            try:
                window=window_from_form(user_input)
                updated=update_window_options(options,offsets,name,window,
                    user_input[NEW_YEAR_OPTION] if name=="evening" else None)
            except (ValueError,TypeError,KeyError):
                errors["base"]="invalid_window"
            else:
                return self.async_create_entry(title="",data=updated)
        mode_choices={"fixed":"Fixed time","sunrise":"Sunrise","sunset":"Sunset"}
        fields={vol.Required("enabled",default=values["enabled"]):bool}
        for prefix in ("start","stop"):
            fields[vol.Required(prefix+"_mode",default=values[prefix+"_mode"])]=self._select(mode_choices)
            fields[vol.Required(prefix+"_time",default=values[prefix+"_time"])]=selector.TimeSelector()
            fields[vol.Required(prefix+"_offset",default=values[prefix+"_offset"])]=selector.NumberSelector(
                selector.NumberSelectorConfig(min=-720,max=720,step=1,mode=selector.NumberSelectorMode.BOX,
                                              unit_of_measurement="min"))
        if name=="evening":
            fields[vol.Required(NEW_YEAR_OPTION,default=values[NEW_YEAR_OPTION])]=bool
        return self.async_show_form(step_id=name,data_schema=vol.Schema(fields),errors=errors,
                                    description_placeholders={"status":("Saved window needs repair; review all values before saving."
                                        if name in configuration_errors else "")})

    @staticmethod
    def _select(choices, *, multiple=False):
        # Real HA selector: explicit label/value pairs avoid ambiguities in
        # dynamic Voluptuous In(dict) serialization by different frontends.
        return selector.SelectSelector(selector.SelectSelectorConfig(
            options=[{"value":value,"label":label} for value,label in choices.items()],
            multiple=multiple,mode=selector.SelectSelectorMode.DROPDOWN))

    def _source_choices(self,platform):
        domain="sensor" if platform=="season" else "calendar"
        entries=tuple(er.async_get(self.hass).entities.values())
        ids=discover(entries,platform if platform=="season" else None,domain)
        by_id={e.entity_id:e for e in entries}
        result={"none":"Not configured"}
        for eid in ids:
            state=self.hass.states.get(eid)
            label=state.name if state is not None else eid
            caption=f"{label} ({eid})" if label!=eid else eid
            if domain=="calendar":
                provider=by_id[eid].platform
                caption+=f" — {'Holiday' if provider=='holiday' else provider}"
            if state is None or state.state in ("unknown","unavailable"):
                caption+=" (unavailable)"
            result[eid]=caption
        return result

    def _default_calendar(self,choices):
        native=[e for e in discover(er.async_get(self.hass).entities.values(),"holiday","calendar")
                if e in choices]
        if len(native)==1:
            return native[0]
        actual=[e for e in choices if e!="none"]
        return actual[0] if len(actual)==1 else None

    async def async_step_season(self,user_input=None):
        config=load_calendar_options(self.config_entry.options)
        choices=self._source_choices("season")
        current=config.season or "none"
        if current not in choices:
            choices[current]=f"{current} (missing)"
        errors={}
        if user_input is not None:
            chosen=user_input.get("source")
            if chosen not in choices:
                errors["base"]="invalid_source"
            else:
                return self.async_create_entry(title="",data=update_season(
                    self.config_entry.options,None if chosen=="none" else chosen))
        return self.async_show_form(step_id="season",data_schema=vol.Schema({
            vol.Required("source",default=current):self._select(choices)}),errors=errors)

    async def async_step_holiday(self,user_input=None):
        config=load_calendar_options(self.config_entry.options)
        choices={name:f"{name} — {'mapped to '+config.mappings[name].summary if name in config.mappings else 'not mapped'}"
                 for name in HOLIDAY_DEFAULTS}
        errors={}
        if user_input is not None:
            name=user_input.get("collection")
            if name in choices:
                self._holiday_name=name
                return await self.async_step_holiday_calendar()
            errors["base"]="invalid_mapping"
        return self.async_show_form(step_id="holiday",data_schema=vol.Schema({
            vol.Required("collection",default="Christmas"):self._select(choices)}),errors=errors)

    async def _event_choices(self,eid):
        coordinator=getattr(self.config_entry,"runtime_data",None)
        provider=getattr(coordinator,"providers",None)
        sources=getattr(provider,"calendar_sources",None)
        temporary=sources is None or sources.closed
        if temporary:
            sources=CalendarSources(lambda:er.async_get(self.hass).entities.values(),
                self.hass.states.get,lambda entity,first,last:get_calendar_events(self.hass,entity,first,last),dt_util.now)
        try:
            if sources.calendar(eid) is None or not sources.summaries(eid):
                await sources.refresh([eid])
            if sources.calendar(eid) is None:
                return (), "calendar_unavailable"
            names=sources.summaries(eid)
            return names, None if names else "no_events"
        finally:
            if temporary: sources.close()

    async def async_step_holiday_calendar(self,user_input=None):
        name=self._holiday_name
        config=load_calendar_options(self.config_entry.options)
        existing=config.mappings.get(name)
        choices=self._source_choices("holiday")
        current=existing.calendar if existing else self._default_calendar(choices)
        if current is not None and current not in choices:
            choices[current]=f"{current} (missing)"
        errors={}
        if user_input is not None:
            current=user_input.get("calendar")
            if current=="none":
                return self.async_create_entry(title="",data=update_mapping(self.config_entry.options,name,None))
            if current not in self._source_choices("holiday"):
                errors["base"]="invalid_source"
            else:
                names,error=await self._event_choices(current)
                if error:
                    errors["base"]=error
                else:
                    self._holiday_calendar=current
                    self._holiday_summaries=names
                    return await self.async_step_holiday_event()
        has_calendars=any(value!="none" for value in self._source_choices("holiday"))
        if not has_calendars:
            errors.setdefault("base","no_calendars")
        field=vol.Required("calendar",default=current) if current in choices else vol.Required("calendar")
        return self.async_show_form(step_id="holiday_calendar",data_schema=vol.Schema({
            field:self._select(choices)}),
            errors=errors,description_placeholders={"collection":name})

    async def async_step_holiday_event(self,user_input=None):
        name=self._holiday_name
        eid=self._holiday_calendar
        existing=load_calendar_options(self.config_entry.options).mappings.get(name)
        before,after=HOLIDAY_DEFAULTS[name]
        first=existing.lead_in if existing else before
        last=existing.lead_out if existing else after
        choices={value:value for value in self._holiday_summaries}
        default=existing.summary if existing and existing.calendar==eid and existing.summary in choices else suggest_event(name,choices)
        errors={}
        if user_input is not None:
            default=user_input.get("summary")
            first=user_input.get("lead_in",first)
            last=user_input.get("lead_out",last)
            try:
                if eid not in self._source_choices("holiday") or default not in choices:
                    raise ValueError("Invalid event source")
                if any(type(v) not in (int,float) or not 0<=v<=366 or int(v)!=v for v in (first,last)):
                    raise ValueError("Invalid lead duration")
                mapping=HolidayMapping(eid,default,int(first),int(last))
            except (TypeError,ValueError,OverflowError):
                errors["base"]="invalid_mapping"
            else:
                return self.async_create_entry(title="",data=update_mapping(self.config_entry.options,name,mapping))
        # Preselect only an unambiguous exact alias; the user can choose any all-day event.
        summary_field=vol.Required("summary",default=default) if default in choices else vol.Required("summary")
        fields={summary_field:self._select(choices)}
        for key,value in (("lead_in",first),("lead_out",last)):
            fields[vol.Required(key,default=value)]=selector.NumberSelector(
                selector.NumberSelectorConfig(min=0,max=366,step=1,mode=selector.NumberSelectorMode.BOX,unit_of_measurement="d"))
        return self.async_show_form(step_id="holiday_event",data_schema=vol.Schema(fields),
            errors=errors,description_placeholders={"collection":name,"calendar":eid})

    async def async_step_holiday_auto(self,user_input=None):
        """Choose one calendar to scan, then review the proposed exact mappings."""
        choices=self._source_choices("holiday")
        choices.pop("none",None)
        errors={}
        current=self._default_calendar(choices)
        if not choices:
            return self.async_show_form(step_id="holiday_auto",data_schema=vol.Schema({}),
                errors={"base":"no_calendars"})
        if user_input is not None:
            current=user_input.get("calendar")
            if current not in choices:
                errors["base"]="invalid_source"
            else:
                names,error=await self._event_choices(current)
                if error:
                    errors["base"]=error
                else:
                    suggestions=suggest_mappings(self.config_entry.options,current,names)
                    if suggestions:
                        self._auto_calendar=current
                        self._auto_suggestions=suggestions
                        return await self.async_step_holiday_auto_review()
                    errors["base"]="no_suggestions"
        field=vol.Required("calendar",default=current) if current in choices else vol.Required("calendar")
        return self.async_show_form(step_id="holiday_auto",data_schema=vol.Schema({
            field:self._select(choices)}),errors=errors)

    async def async_step_holiday_auto_review(self,user_input=None):
        choices={name:f"{name} → {mapping.summary} ({mapping.lead_in} days before / {mapping.lead_out} after)"
                 for name,mapping in self._auto_suggestions.items()}
        selected=list(choices)
        errors={}
        if user_input is not None:
            selected=user_input.get("collections",[])
            try:
                if self._auto_calendar not in self._source_choices("holiday"):
                    raise ValueError("Calendar removed")
                names,error=await self._event_choices(self._auto_calendar)
                if error:
                    raise ValueError("Calendar unavailable")
                if any(name not in self._auto_suggestions or self._auto_suggestions[name].summary not in names
                       for name in selected):
                    raise ValueError("Calendar events changed")
                updated=apply_suggestions(self.config_entry.options,self._auto_suggestions,selected)
            except (ValueError,TypeError):
                errors["base"]="invalid_mapping"
            else:
                return self.async_create_entry(title="",data=updated)
        return self.async_show_form(step_id="holiday_auto_review",data_schema=vol.Schema({
            vol.Required("collections",default=selected):self._select(choices,multiple=True)}),
            errors=errors,description_placeholders={"calendar":self._auto_calendar,
                "unmatched":", ".join(name for name in HOLIDAY_DEFAULTS if name not in choices
                    and name not in load_calendar_options(self.config_entry.options).mappings) or "None"})

    @staticmethod
    def _whole_minutes(key,default,low,high,unit="min"):
        return (vol.Required(key,default=default),selector.NumberSelector(
            selector.NumberSelectorConfig(min=low,max=high,step=1,
                mode=selector.NumberSelectorMode.BOX,unit_of_measurement=unit)))

    @staticmethod
    def _integer(value):
        if type(value) not in (int,float) or int(value)!=value:
            raise ValueError("Whole number required")
        return int(value)

    async def async_step_showcase(self,user_input=None):
        choices={name:name for name in HOLIDAY_DEFAULTS}
        if user_input is not None and user_input.get("collection") in choices:
            self._showcase_name=user_input["collection"]
            return await self.async_step_showcase_policy()
        return self.async_show_form(step_id="showcase",data_schema=vol.Schema({
            vol.Required("collection",default="Christmas"):self._select(choices)}))

    async def async_step_showcase_policy(self,user_input=None):
        name=self._showcase_name
        policies,_=load_showcase_options(self.config_entry.options)
        values=asdict(policies[name])
        errors={}
        if user_input is not None:
            values.update(user_input)
            try:
                policy=ShowcasePolicy(enabled=values["enabled"],mode=values["mode"],
                    **{k:self._integer(values[k]) for k in ("min_interval","max_interval","duration")})
            except (ValueError,TypeError,OverflowError):
                errors["base"]="invalid_showcase"
            else:
                return self.async_create_entry(title="",data=update_showcase(self.config_entry.options,name,policy))
        fields={vol.Required("enabled",default=values["enabled"]):bool,
                vol.Required("mode",default=values["mode"]):self._select({"replace":"Replace normal windows","supplement":"Outside normal windows"})}
        for key,low,high in (("min_interval",2,120),("max_interval",2,120),("duration",1,15)):
            field,adapter=self._whole_minutes(key,values[key],low,high)
            fields[field]=adapter
        return self.async_show_form(step_id="showcase_policy",data_schema=vol.Schema(fields),
            errors=errors,description_placeholders={"collection":name})

    async def async_step_priority(self,user_input=None):
        choices={name:name for name in load_priorities(self.config_entry.options) if name!="Solar"}
        if user_input is not None and user_input.get("collection") in choices:
            self._priority_name=user_input["collection"]
            return await self.async_step_priority_value()
        return self.async_show_form(step_id="priority",data_schema=vol.Schema({
            vol.Required("collection",default="Christmas"):self._select(choices)}))

    async def async_step_priority_value(self,user_input=None):
        name=self._priority_name
        current=load_priorities(self.config_entry.options)[name]
        errors={}
        if user_input is not None:
            try:
                updated=update_priority(self.config_entry.options,name,self._integer(user_input["priority"]))
            except (ValueError,TypeError,OverflowError,KeyError):
                errors["base"]="invalid_policy"
            else:
                return self.async_create_entry(title="",data=updated)
        return self.async_show_form(step_id="priority_value",data_schema=vol.Schema({
            vol.Required("priority",default=current):selector.NumberSelector(
                selector.NumberSelectorConfig(min=0,max=10000,step=1,mode=selector.NumberSelectorMode.BOX))}),
            errors=errors,description_placeholders={"collection":name})

    async def async_step_notices(self,user_input=None):
        values=asdict(load_notice_policy(self.config_entry.options))
        errors={}
        if user_input is not None:
            values.update(user_input)
            try:
                policy=NoticePolicy(**{k:self._integer(v) for k,v in values.items()})
            except (ValueError,TypeError,OverflowError):
                errors["base"]="invalid_policy"
            else:
                return self.async_create_entry(title="",data=update_notice_policy(self.config_entry.options,policy))
        fields={}
        for key,low,high,unit in (("lookahead",0,14,"d"),("lookback",0,3,"d"),("cooldown",0,1440,"min"),
                ("solar_weight",0,1000,"%"),("lunar_weight",0,1000,"%")):
            field,adapter=self._whole_minutes(key,values[key],low,high,unit)
            fields[field]=adapter
        fields[vol.Required("no_notice_weight",default=values["no_notice_weight"])]=selector.NumberSelector(
            selector.NumberSelectorConfig(min=1,max=10000,step=1,mode=selector.NumberSelectorMode.BOX))
        return self.async_show_form(step_id="notices",data_schema=vol.Schema(fields),errors=errors)
