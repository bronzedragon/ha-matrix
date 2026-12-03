"""Read-only Matrix device management."""
from datetime import timedelta
import asyncio
import logging
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, PLATFORMS
from .wled import probe, geometry
from .renderer import Renderer
from homeassistant.helpers.dispatcher import async_dispatcher_send

_LOGGER = logging.getLogger(__name__)

async def async_migrate_entry(hass, entry):
    if entry.version != 1:
        return False
    if entry.minor_version < 2:
        hass.config_entries.async_update_entry(entry, data={**entry.data,'segment':'full','name':entry.title},minor_version=2)
    return True

async def async_setup_entry(hass, entry):
    async def update():
        try:
            data = await probe(async_get_clientsession(hass), entry.data['host'])
            if data['mac'] != entry.data['mac']:
                raise ValueError('WLED identity changed')
            w,h = geometry(data, entry.data.get('segment','full'), entry.data['width'], entry.data['height'])
            if (w,h) != (entry.data['width'],entry.data['height']):
                raise ValueError('Matrix geometry changed; reconfigure entry')
            return data
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError) as err:
            raise UpdateFailed(str(err)) from err
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=timedelta(seconds=60), update_method=update)
    await coordinator.async_config_entry_first_refresh()
    coordinator.renderer = Renderer(async_get_clientsession(hass), dict(entry.data), lambda: async_dispatcher_send(hass, f'{DOMAIN}_{entry.entry_id}'))
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass, entry):
    await entry.runtime_data.renderer.authorize(False)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
