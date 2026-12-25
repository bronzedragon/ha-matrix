"""Shared renderer entity lifecycle."""
from homeassistant.helpers.entity import Entity, DeviceInfo
from .const import DOMAIN

class RenderEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _signal_suffix = ""

    def __init__(self, entry, key, name):
        self.entry = entry
        self.renderer = entry.runtime_data.renderer
        self._attr_name = name
        self._attr_unique_id = f"{entry.data['mac']}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN,entry.data['mac'])},name=entry.title,manufacturer="WLED",model="Matrix")

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        from homeassistant.helpers.dispatcher import async_dispatcher_connect
        self.async_on_remove(async_dispatcher_connect(self.hass,f"{DOMAIN}_{self.entry.entry_id}{self._signal_suffix}",self.async_write_ha_state))


class ProgramEntity(RenderEntity):
    """Update on programming events, not every pixel frame."""
    _signal_suffix = "_programming"
