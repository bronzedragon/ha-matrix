"""Native selection of diagnostic and production displays."""
from homeassistant.components.select import SelectEntity
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    entities = [DisplaySelect(entry,"display","Display")]
    if "hanukkah_menorah" in entry.runtime_data.renderer.production:
        entities.append(HanukkahNightSelect(entry,"hanukkah_night","Hanukkah night"))
    async_add_entities(entities)

class DisplaySelect(RenderEntity, SelectEntity):
    @property
    def options(self):
        return [d.name for d in self.renderer.displays.values()]

    @property
    def current_option(self):
        return self.renderer.displays[self.renderer.display].name

    async def async_select_option(self, option):
        self.renderer.display = next(k for k,d in self.renderer.displays.items() if d.name == option)
        self.renderer.changed()

class HanukkahNightSelect(RenderEntity, SelectEntity):
    _attr_options = ["Auto", "1", "2", "3", "4", "5", "6", "7", "8"]

    @property
    def current_option(self):
        return self.renderer.night

    async def async_select_option(self, option):
        if option not in self._attr_options:
            raise ValueError("Invalid Hanukkah night")
        self.renderer.night = option
        self.renderer.changed()
