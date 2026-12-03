from homeassistant.components.select import SelectEntity
from .entity import RenderEntity
from .registry import DISPLAYS

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([DisplaySelect(entry,"display","Display")])

class DisplaySelect(RenderEntity, SelectEntity):
    _attr_options = [d.name for d in DISPLAYS.values()]
    @property
    def current_option(self):
        return DISPLAYS[self.renderer.display].name
    async def async_select_option(self, option):
        self.renderer.display = next(k for k,d in DISPLAYS.items() if d.name == option)
        self.renderer.changed()
