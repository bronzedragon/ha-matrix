"""Read-only diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .migration import MATRIX_DIAGNOSTICS
from .entity import RenderEntity, ProgramEntity
from .programming import airtime, current_index
from .schedule_config import WINDOW_NAMES, serialize_window

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MatrixInfo(entry, key, label) for key,label in MATRIX_DIAGNOSTICS])
    async_add_entities([RenderSensor(entry,k,n) for k,n in [('playback_state','Playback state'),('registered_displays','Registered displays'),('fps','Rendering FPS'),('current_display','Current display')]])

    async_add_entities([ProviderSensor(entry,k,k.replace("_"," ").capitalize()) for k in ("registered_providers","available_providers","current_zodiac","moon_phase","hanukkah_start_date","hanukkah_night","hanukkah_candle_count","hanukkah_days_until","upcoming_solar_events","upcoming_lunar_events")])
    async_add_entities([NoticeSensor(entry,k,n) for k,n in [("notification_queue","Notification queue"),("active_notification","Active notification"),("notification_history_count","Notification history count")]])
    if entry.runtime_data.playback.library:
        async_add_entities([PlaylistSensor(entry,k,n) for k,n in [("registered_playlists","Registered playlists"),("registered_schedules","Registered schedules"),("active_playlist","Active playlist"),("playlist_position","Playlist position"),("next_display","Next display"),("schedule_candidate","Schedule candidate"),("active_window","Active operating window"),("playback_owner","Playback owner")]])

        async_add_entities([ProgrammingSensor(entry,k,n) for k,n in [
            ("programming_schedule","Programming schedule"),
            ("current_program","Current program"),("next_program","Next program"),
            ("program_start","Program start"),("program_end","Program end"),
            ("programming_weights","Programming weights"),("airtime_allocation","Airtime allocation")]])
        async_add_entities([OperatingWindowsSensor(entry,"operating_windows","Operating windows"),
                            ScheduleSourcesSensor(entry,"schedule_sources","Schedule sources"),
                            ShowcaseSensor(entry,"holiday_showcase","Holiday showcase")])

class MatrixInfo(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry, key, label):
        super().__init__(entry.runtime_data)
        self.entry = entry
        self.key = key
        self._attr_name = label
        self._attr_unique_id = f"{entry.data['mac']}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.data['mac'])}, name=entry.title, manufacturer='WLED', model='Matrix', configuration_url=f"http://{entry.data['host']}")

    @property
    def native_value(self):
        data = self.coordinator.data
        if self.key == 'dimensions':
            return f"{self.entry.data['width']} × {self.entry.data['height']}"
        if self.key == 'matrix_mode':
            return 'native_2d' if data['matrix_width'] else 'manual'
        if self.key == 'segment':
            return str(self.entry.data.get('segment','full'))
        if self.key == 'segment_count':
            return len(data['segments'])
        return data[self.key]

class RenderSensor(RenderEntity, SensorEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name)
        self.key = key

    @property
    def native_value(self):
        r = self.renderer
        if self.key == "playback_state":
            return r.state
        if self.key == "registered_displays":
            return len(r.displays)
        if self.key == "fps":
            return round(r.fps,2)
        return r.displays[r.current].name if r.current else "None"

    @property
    def extra_state_attributes(self):
        r = self.renderer
        if self.key == "playback_state":
            return {"last_error":r.error}
        if self.key == "registered_displays":
            return {
                "production_loaded":r.library_count,
                "production_compatible":len(r.production),
                "diagnostic_count":6,
                "lunar_display_count":len(r.displays)-len(r.production)-6,
                "collections":sorted({d.category for d in r.production.values()}),
                "library_error":r.library_error,
            }
        return None

class PlaylistSensor(RenderEntity,SensorEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
    @property
    def native_value(self):
        p=self.entry.runtime_data.playback
        return {"registered_playlists":len(p.library),"registered_schedules":len(p.library),"active_playlist":p.active or "None","playlist_position":p.position,"next_display":p.next_display or "None","schedule_candidate":p.plan["name"] if p.plan else "None","active_window":p.plan["window"] if p.plan else "None","playback_owner":p.owner}[self.key]
    @property
    def extra_state_attributes(self):
        p=self.entry.runtime_data.playback
        if self.key=="schedule_candidate":
            def serial(item): return {k:v.isoformat() if hasattr(v,"isoformat") else v for k,v in item.items()}
            return {"plan":serial(p.plan) if p.plan else None,"candidates":[serial(i) for i in p.items],"manual_override":p.override,"failed_key":p.failed_key,"schedule_errors":p.schedule_errors}
        return None

class ProgrammingSensor(ProgramEntity,SensorEntity):
    # The complete guide can exceed Recorder's attribute size limit.
    _unrecorded_attributes=frozenset({"programs","allocations","weights"})

    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
        if key in ("program_start","program_end"):
            from homeassistant.components.sensor import SensorDeviceClass
            self._attr_device_class=SensorDeviceClass.TIMESTAMP
        if key=="airtime_allocation":
            self._attr_native_unit_of_measurement="min"

    def _serialize(self,p):
        return {"collection":p.collection,"display":self.renderer.displays[p.display].name,
                "start":p.start.isoformat(),"end":p.end.isoformat(),"seconds":p.seconds}

    @property
    def native_value(self):
        p=self.entry.runtime_data.playback
        current=p.current_program
        index=current_index(p.programs,p.now())
        if self.key=="programming_schedule": return len(p.programs)
        if self.key=="current_program": return self.renderer.displays[current.display].name if current else "None"
        if self.key=="next_program":
            following=index+1 if index is not None else next((i for i,program in enumerate(p.programs) if program.start.timestamp()>p.now().timestamp()),None)
            return self.renderer.displays[p.programs[following].display].name if following is not None and following<len(p.programs) else "None"
        if self.key=="program_start": return current.start if current else None
        if self.key=="program_end": return current.end if current else None
        if self.key=="programming_weights": return len(p.plan["weights"]) if p.plan else 0
        return sum(airtime(p.programs).values())//60

    @property
    def extra_state_attributes(self):
        p=self.entry.runtime_data.playback
        if self.key=="programming_schedule":
            return {"window":p.plan["window"] if p.plan else None,
                    "start":p.plan["start"].isoformat() if p.plan else None,
                    "end":p.plan["end"].isoformat() if p.plan else None,
                    "programs":[self._serialize(item) for item in p.programs],
                    "protected":p.plan["protected"] if p.plan else False,
                    "pending_replan":p.pending_programming is not None}
        if self.key=="programming_weights":
            return {"weights":p.plan["weights"] if p.plan else {},
                    "airtime_factors":p.airtime_factors.copy(),"priorities":p.priorities.copy()}
        if self.key=="airtime_allocation":
            planned=airtime(p.programs)
            total=sum(planned.values())
            return {"allocations":{n:{"planned_seconds":planned.get(n,0),
                                       "planned_percent":round(planned.get(n,0)/total*100,2) if total else 0,
                                       "observed_seconds":p.airtime_observed.get(n,0)}
                                   for n in sorted(set(planned)|set(p.airtime_observed))},
                    "observed_scope":"current window, since integration start"}
        if self.key=="current_program" and p.current_program:
            return self._serialize(p.current_program)
        return None

class OperatingWindowsSensor(ProgramEntity,SensorEntity):
    """Report configured references and resolved local clock windows."""

    @property
    def native_value(self):
        p=self.entry.runtime_data.playback
        if p.window_errors: return "Needs configuration"
        return "Ready" if any(w.enabled for w in p.windows.values()) else "Disabled"

    @property
    def extra_state_attributes(self):
        p=self.entry.runtime_data.playback
        now=p.now()
        instant=now.timestamp()
        def serialize(occurrence):
            return {"name":occurrence.name,"anchor_date":occurrence.anchor_day.isoformat(),
                    "start":occurrence.start.isoformat(),"end":occurrence.end.isoformat()}
        today={}
        for name in WINDOW_NAMES:
            window=p.windows.get(name)
            occurrence=next((w for w in p.window_occurrences if w.anchor_day==now.date() and w.name==name),None)
            if window is None:
                today[name]={"status":"invalid"}
            elif not window.enabled:
                today[name]={"status":"disabled"}
            elif occurrence is None:
                today[name]={"status":"unresolved"}
            else:
                today[name]={"status":"resolved",**serialize(occurrence)}
        upcoming=next((w for w in p.window_occurrences if w.start.timestamp()>instant),None)
        return {"configuration":{n:serialize_window(w) for n,w in p.windows.items()},
                "errors":p.window_errors,"today":today,
                "active_windows":[serialize(w) for w in p.window_occurrences
                                  if w.start.timestamp()<=instant<w.end.timestamp()],
                "next_window":serialize(upcoming) if upcoming else None,
                "new_year_extension":p.new_year_extension,
                "active_programming_window":{"name":p.plan["window"],"start":p.plan["start"].isoformat(),
                                              "end":p.plan["end"].isoformat()} if p.plan else None}


class ScheduleSourcesSensor(ProgramEntity,SensorEntity):
    """Explicit native schedule mappings and provider health."""
    _attr_entity_category=EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        status=self.entry.runtime_data.playback.calendar_status
        configured=status.get("configured_count",0)
        ready=status.get("ready_count",0)
        if status.get("errors"): return "Needs configuration"
        if not configured: return "Not configured"
        return "Ready" if ready==configured else "Degraded"

    @property
    def extra_state_attributes(self):
        return self.entry.runtime_data.playback.calendar_status.copy()


class ShowcaseSensor(ProgramEntity,SensorEntity):
    _unrecorded_attributes=frozenset({"programs"})

    @property
    def native_value(self):
        p=self.entry.runtime_data.playback
        if not p.showcase_enabled: return "Disabled"
        if not p.showcase_plan: return "No mapped holiday today"
        if not p._automatic_allowed(): return "Paused"
        if not p.plan or not p.plan.get("showcase"): return "Normal programming"
        if p.failed_key==p.plan["key"]: return "Playback error"
        if p.current_program: return "Playing"
        return "Waiting" if any(slot.start.timestamp()>p.now().timestamp() and slot.start.timestamp() not in p.showcase_skipped for slot in p.showcase_programs) else "Complete"

    @property
    def extra_state_attributes(self):
        p=self.entry.runtime_data.playback
        plan=p.showcase_plan or {}
        slots=[slot for slot in p.showcase_programs if slot.start.timestamp() not in p.showcase_skipped]
        next_slot=next((slot for slot in slots if slot.start.timestamp()>p.now().timestamp()),None)
        return {"enabled":p.showcase_enabled,"date":p.showcase_day.isoformat() if p.showcase_day else None,
                "behavior":plan.get("behavior"),"collections":plan.get("collections",[]),
                "excluded_collections":plan.get("excluded_collections",[]),"policy":plan.get("policy"),
                "errors":p.showcase_errors,"next_start":next_slot.start.isoformat() if next_slot else None,
                "slot_count":len(slots),"programs":[{"collection":s.collection,"display":self.renderer.displays[s.display].name,
                "start":s.start.isoformat(),"end":s.end.isoformat(),"seconds":s.seconds} for s in slots]}


class ProviderSensor(RenderEntity,SensorEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
    @property
    def native_value(self): return self.entry.runtime_data.providers.diagnostics()[self.key]
    @property
    def extra_state_attributes(self):
        p=self.entry.runtime_data.providers
        if self.key=="available_providers":
            return {"providers":p.diagnostics()["available"],"errors":p.errors}
        if self.key=="upcoming_lunar_events":
            return {"events":[{"event_id":n.event_id,"display":n.display,"instant":n.instant.isoformat()} for n in p.lunar_candidates()]}
        if self.key=="upcoming_solar_events":
            return {"events":p.solar if p.fresh_for("solar_astronomy") else []}
        return None

class NoticeSensor(RenderEntity,SensorEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
    def queue(self):
        from .notifications import pending,clean_history
        from homeassistant.util import dt as dt_util
        p=self.entry.runtime_data.providers
        playback=self.entry.runtime_data.playback
        now=dt_util.now()
        return pending(p.events_pending(self.renderer.displays,"Solar" in playback.enabled),now,clean_history(p.last_notice,now),self.renderer.displays,p.notice_policy)
    @property
    def native_value(self):
        p=self.entry.runtime_data.providers
        if self.key=="notification_queue": return len(self.queue())
        if self.key=="active_notification": return p.active_notice or "None"
        return len(p.last_notice)
    @property
    def extra_state_attributes(self):
        if self.key=="notification_queue":
            return {"events":[{"event_id":n.event_id,"title":n.title,"source":n.source,"display":n.display,"instant":n.instant.isoformat()} for n in self.queue()]}
        return None
