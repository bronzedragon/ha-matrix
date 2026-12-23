"""Matrix playback, scheduling and controller geometry management."""
from datetime import timedelta
import asyncio
import logging
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, PLATFORMS
from .migration import retired_entities
from homeassistant.helpers import entity_registry as er
from .wled import probe, geometry
from .renderer import Renderer
from .production import load_library
from .playlist import Playback, load_playlists
from .providers import Providers
from .liveview import LiveView
from .websocket_api import register
from .frontend_install import install_card
from .frontend_resource import register_resource, RESOURCE_URL
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.helpers.dispatcher import async_dispatcher_send

_LOGGER = logging.getLogger(__name__)

async def async_migrate_entry(hass, entry):
    if entry.version != 1:
        return False
    if entry.minor_version < 2:
        hass.config_entries.async_update_entry(entry, data={**entry.data,'segment':'full','name':entry.title},minor_version=2)
    return True

async def async_setup_entry(hass, entry):
    # Serialize file installation and shared Lovelace resource changes across entries.
    lock = hass.data.setdefault(DOMAIN + "_frontend_lock", asyncio.Lock())
    async with lock:
        try:
            if await hass.async_add_executor_job(install_card, hass.config.config_dir):
                _LOGGER.info("Installed Matrix Display frontend resource")
            lovelace = hass.data.get(LOVELACE_DATA)
            if lovelace is not None:
                result = await register_resource(lovelace.resources)
                if result == "yaml":
                    _LOGGER.warning("Lovelace YAML resource mode: add %s as a module to YAML resources", RESOURCE_URL)
                elif result != "unchanged":
                    _LOGGER.info("Matrix Display Lovelace resource %s", result)
            else:
                _LOGGER.warning("Lovelace unavailable; preview file installed but resource registration skipped")
        except Exception:
            _LOGGER.exception("Unable to install or register Matrix Display frontend resource; playback remains available")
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
    try:
        production = await hass.async_add_executor_job(load_library)
        library_error = None
    except Exception as err:
        production = {}
        library_error = str(err)
        _LOGGER.exception("Unable to load bundled production library; diagnostics remain available")
    store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.scheduler")
    settings=await store.async_load() or {}
    provider=Providers(hass,lambda:async_dispatcher_send(hass,f'{DOMAIN}_{entry.entry_id}'),settings)
    coordinator.providers=provider
    def read_night():
        return provider.night()
    coordinator.renderer = Renderer(
        async_get_clientsession(hass), dict(entry.data),
        lambda: async_dispatcher_send(hass, f'{DOMAIN}_{entry.entry_id}'),
        production=production, read_night=read_night, library_error=library_error,
        read_phase=lambda: provider.moon, southern=hass.config.latitude < 0,
    )
    register(hass)
    coordinator.liveview=LiveView(coordinator.renderer)
    def anchors(now):
        result={}
        for offset in (-1,0,1):
            day=now.date()+timedelta(days=offset)
            result[day]=tuple(dt_util.as_local(t) if t else None for t in (get_astral_event_date(hass,"sunrise",day),get_astral_event_date(hass,"sunset",day)))
        return result
    providers=provider.scheduler
    try:
        playlists=await hass.async_add_executor_job(load_playlists,coordinator.renderer.production)
    except Exception:
        _LOGGER.exception("Unable to load playlist catalog")
        playlists={}
    playback=Playback(coordinator.renderer,playlists,dt_util.now,anchors,providers,settings=settings)
    playback.programming_changed=lambda:async_dispatcher_send(hass,f"{DOMAIN}_{entry.entry_id}_programming")
    playback.notice=provider.notice
    def saved_settings():
        return {**playback.settings(),**provider.settings()}
    playback.save=lambda:store.async_delay_save(saved_settings,1)
    async def persist_notice():
        await store.async_save(saved_settings())
    playback.persist_controls=persist_notice
    provider.persist=persist_notice
    provider.save=playback.save
    playback.reserve_notice=provider.reserve
    playback.finish_notice=provider.finish_notice
    coordinator.playback=playback
    entry.runtime_data = coordinator
    registry = er.async_get(hass)
    for entity_id in retired_entities(er.async_entries_for_config_entry(registry, entry.entry_id), entry.entry_id, entry.data['mac']):
        registry.async_remove(entity_id)
        _LOGGER.info("Retired duplicate WLED diagnostic %s; use native WLED entities", entity_id)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async def tick(_now):
        await playback.evaluate()
    entry.async_on_unload(async_track_time_interval(hass,tick,timedelta(seconds=15)))
    async def refresh(_now=None):
        await provider.refresh()
        if not provider.closed: await playback.evaluate()
    entry.async_on_unload(async_track_time_interval(hass,refresh,timedelta(hours=6)))
    entry.async_create_background_task(hass,refresh(),"matrix provider refresh")
    await playback.evaluate()
    return True

async def async_unload_entry(hass, entry):
    entry.runtime_data.providers.closed=True
    entry.runtime_data.providers.calendar_sources.close()
    await entry.runtime_data.liveview.close()
    await entry.runtime_data.playback.shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
