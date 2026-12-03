from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Play(entry,"play","Play"),Stop(entry,"stop","Stop")])

class Play(RenderEntity,ButtonEntity):
    async def async_press(self):
        try:
            await self.renderer.play()
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

class Stop(RenderEntity,ButtonEntity):
    async def async_press(self):
        await self.renderer.stop()
