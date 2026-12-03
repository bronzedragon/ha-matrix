"""Read-only diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MatrixInfo(entry, key, label) for key,label in [('version','WLED firmware'),('count','Pixel count'),('dimensions','Matrix dimensions'),('matrix_mode','2D matrix mode'),('segment','Selected segment'),('segment_count','2D segment count')]])
    async_add_entities([RenderSensor(entry,k,n) for k,n in [('playback_state','Playback state'),('registered_displays','Registered displays'),('fps','Rendering FPS'),('current_display','Current display')]])

    async_add_entities([ProviderSensor(entry,k,k.replace("_"," ").capitalize()) for k in ("registered_providers","available_providers","current_zodiac","moon_phase","hanukkah_start_date","hanukkah_night","hanukkah_candle_count","hanukkah_days_until","upcoming_solar_events","upcoming_lunar_events")])
    async_add_entities([NoticeSensor(entry,k,n) for k,n in [("notification_queue","Notification queue"),("active_notification","Active notification"),("notification_history_count","Notification history count")]])
    if entry.runtime_data.playback.library:
        async_add_entities([PlaylistSensor(entry,k,n) for k,n in [("registered_playlists","Registered playlists"),("registered_schedules","Registered schedules"),("active_playlist","Active playlist"),("playlist_position","Playlist position"),("next_display","Next display"),("schedule_candidate","Schedule candidate"),("active_window","Active operating window"),("playback_owner","Playback owner")]])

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
            return {"plan":serial(p.plan) if p.plan else None,"candidates":[serial(i) for i in p.items],"manual_override":p.override,"failed_key":p.failed_key}
        return None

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
        return pending(p.events_pending(self.renderer.displays,"Solar" in playback.enabled),now,clean_history(p.last_notice,now),self.renderer.displays)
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
