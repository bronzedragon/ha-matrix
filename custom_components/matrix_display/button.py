import asyncio
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    entities=[Play(entry,"play","Play"),Stop(entry,"stop","Stop")]
    if entry.runtime_data.playback.library:
        entities.extend([PlaylistPlay(entry,"play_playlist","Play playlist"),Next(entry,"next_display_button","Next display"),Resume(entry,"resume_automatic","Resume automatic scheduling")])
    entities.append(Refresh(entry,"refresh_providers","Refresh providers"))
    async_add_entities(entities)

class Play(RenderEntity,ButtonEntity):
    async def async_press(self):
        try:
            await self.entry.runtime_data.playback.manual_display()
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

class Stop(RenderEntity,ButtonEntity):
    async def async_press(self):
        await self.entry.runtime_data.playback.stop()

class PlaylistPlay(RenderEntity,ButtonEntity):
    async def async_press(self):
        try: await self.entry.runtime_data.playback.manual_playlist()
        except ValueError as err: raise HomeAssistantError(str(err)) from err

class Next(RenderEntity,ButtonEntity):
    async def async_press(self): await self.entry.runtime_data.playback.next()

class Resume(RenderEntity,ButtonEntity):
    async def async_press(self): await self.entry.runtime_data.playback.resume()

class Refresh(RenderEntity,ButtonEntity):
    async def async_press(self):
        coordinator=self.entry.runtime_data
        await asyncio.gather(coordinator.providers.refresh(),
            coordinator.providers.refresh_calendar_sources(coordinator.playback.calendar_config.calendars))
        await coordinator.playback.evaluate()
