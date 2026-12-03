"""Read-only diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MatrixInfo(entry, key, label) for key,label in [('version','WLED firmware'),('count','Pixel count'),('dimensions','Matrix dimensions'),('matrix_mode','2D matrix mode'),('segment','Selected segment'),('segment_count','2D segment count')]])
    async_add_entities([RenderSensor(entry,k,n) for k,n in [('playback_state','Playback state'),('registered_displays','Registered displays'),('fps','Rendering FPS'),('current_display','Current display')]])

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
                "diagnostic_count":len(r.displays)-len(r.production),
                "collections":sorted({d.category for d in r.production.values()}),
                "library_error":r.library_error,
            }
        return None
