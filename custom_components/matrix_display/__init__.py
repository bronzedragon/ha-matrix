"""Read-only integration scaffold."""
from datetime import timedelta
import asyncio
import logging
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, PLATFORMS
from .wled import probe

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    async def update():
        try:
            data = await probe(async_get_clientsession(hass), entry.data['host'])
            if data['mac'] != entry.data['mac'] or data['count'] != entry.data['width'] * entry.data['height']:
                raise ValueError('WLED identity or dimensions changed')
            return data
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError) as err:
            raise UpdateFailed(str(err)) from err
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=timedelta(seconds=60), update_method=update)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
