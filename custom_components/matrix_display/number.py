from homeassistant.components.number import NumberEntity
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Duration(entry,"duration","Playback duration")])

class Duration(RenderEntity, NumberEntity):
    _attr_native_min_value = 5
    _attr_native_max_value = 900
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "s"
    @property
    def native_value(self):
        return self.renderer.duration
    async def async_set_native_value(self,value):
        if not 5 <= value <= 900:
            raise ValueError("Duration out of range")
        self.renderer.duration = int(value)
        self.renderer.changed()
