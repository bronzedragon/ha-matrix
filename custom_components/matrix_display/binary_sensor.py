from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity import RenderEntity

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([HanukkahActive(entry,"hanukkah_active","Hanukkah active")])

class HanukkahActive(RenderEntity,BinarySensorEntity):
    @property
    def is_on(self):
        return self.entry.runtime_data.providers.night() is not None
