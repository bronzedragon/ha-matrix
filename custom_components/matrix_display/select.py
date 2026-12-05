"""Native selection of diagnostic and production displays."""
from homeassistant.components.select import SelectEntity
from .entity import RenderEntity
from .selection import NONE, ALL, themes, options, choose_theme, choose_display
from homeassistant.exceptions import HomeAssistantError

async def async_setup_entry(hass, entry, async_add_entities):
    entities = [ThemeSelect(entry,"theme","Theme"), DisplaySelect(entry,"display","Display")]
    if "hanukkah_menorah" in entry.runtime_data.renderer.production:
        entities.append(HanukkahNightSelect(entry,"hanukkah_night","Hanukkah night"))
    if entry.runtime_data.playback.library:
        entities.extend([PlaylistSelect(entry,'playlist','Playlist'),ModeSelect(entry,'scheduling_mode','Scheduling mode')])
    async_add_entities(entities)

class ThemeSelect(RenderEntity, SelectEntity):
    @property
    def options(self):
        return themes(self.renderer.displays)

    @property
    def current_option(self):
        return self.renderer.theme

    async def async_select_option(self, option):
        try: choose_theme(self.renderer, option)
        except ValueError as err: raise HomeAssistantError(str(err)) from err

class DisplaySelect(RenderEntity, SelectEntity):
    @property
    def options(self):
        return options(self.renderer.displays, self.renderer.theme)

    @property
    def current_option(self):
        return self.renderer.displays[self.renderer.display].name if self.renderer.display is not None else NONE

    async def async_select_option(self, option):
        try: choose_display(self.renderer, option)
        except ValueError as err: raise HomeAssistantError(str(err)) from err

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

class PlaylistSelect(RenderEntity,SelectEntity):
    @property
    def options(self): return [NONE, *sorted(self.entry.runtime_data.playback.library)]
    @property
    def current_option(self): return self.entry.runtime_data.playback.selected or NONE
    async def async_select_option(self,option):
        p=self.entry.runtime_data.playback
        if option != NONE and option not in p.library: raise HomeAssistantError("Invalid playlist")
        p.selected=None if option == NONE else option; p.changed()

class ModeSelect(RenderEntity,SelectEntity):
    _attr_options=["Priority","Weighted","Hybrid"]
    @property
    def current_option(self): return self.entry.runtime_data.playback.mode
    async def async_select_option(self,option):
        p=self.entry.runtime_data.playback
        if option not in self._attr_options: raise ValueError("Invalid mode")
        p.mode=option; p.save(); await p.evaluate()
