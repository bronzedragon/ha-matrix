from homeassistant.components.switch import SwitchEntity
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RendererSwitch(entry,"renderer_enabled","Renderer enabled")])

class RendererSwitch(RenderEntity, SwitchEntity):
    @property
    def is_on(self):
        return self.renderer.enabled
    async def async_turn_on(self, **kwargs):
        await self.renderer.authorize(True)
    async def async_turn_off(self, **kwargs):
        await self.renderer.authorize(False)
