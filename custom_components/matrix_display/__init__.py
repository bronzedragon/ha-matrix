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
from .schedule_config import migrated_options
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
    # Migrate the old scheduler offsets before attaching a config-entry
    # listener. Original offsets remain in Store for Alpha 1 rollback.
    options=migrated_options(entry.options,settings.get("offsets",{}))
    if options!=dict(entry.options):
        hass.config_entries.async_update_entry(entry,options=options)
    from .policy_options import load_notice_policy
    provider=Providers(hass,lambda:async_dispatcher_send(hass,f'{DOMAIN}_{entry.entry_id}'),settings)
    provider.notice_policy=load_notice_policy(entry.options)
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
        for offset in range(-2,5):
            day=now.date()+timedelta(days=offset)
            def event(name):
                try:
                    value=get_astral_event_date(hass,name,day)
                except ValueError:
                    # A solar event may not occur at this latitude/date.
                    return None
                return dt_util.as_local(value) if value else None
            result[day]=(event("sunrise"),event("sunset"))
        return result
    providers=provider.scheduler
    try:
        playlists=await hass.async_add_executor_job(load_playlists,coordinator.renderer.production)
    except Exception:
        _LOGGER.exception("Unable to load playlist catalog")
        playlists={}
    playback=Playback(coordinator.renderer,playlists,dt_util.now,anchors,providers,settings=settings,window_options=entry.options,calendar_sources=provider.calendar_sources)
    provider.native_status=lambda:playback.calendar_status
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
        _LOGGER.info("Retired obsolete Matrix entity %s", entity_id)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    original_data=dict(entry.data)
    original_title=entry.title
    async def refresh_native(_now=None, *, force=False):
        if provider.closed: return
        ids=playback.calendar_config.calendars
        selected=ids if force else {eid for eid in ids if provider.calendar_sources.due(eid)}
        if selected:
            await provider.refresh_calendar_sources(selected)
        if not provider.closed:
            await playback.evaluate()

    async def update_entry(hass, updated):
        if provider.closed: return
        # Geometry/identity reconfiguration still requires a full reload.
        # Ordinary schedule option changes deliberately keep runtime state.
        if dict(updated.data)!=original_data or updated.title!=original_title:
            hass.config_entries.async_schedule_reload(updated.entry_id)
            return
        old_config=playback.calendar_config
        provider.notice_policy=load_notice_policy(updated.options)
        await playback.update_window_options(updated.options)
        provider.changed()
        if old_config!=playback.calendar_config:
            await refresh_native()
    entry.async_on_unload(entry.add_update_listener(update_entry))
    async def tick(_now):
        await playback.evaluate()
    entry.async_on_unload(async_track_time_interval(hass,tick,timedelta(seconds=15)))
    async def refresh(_now=None):
        await provider.refresh()
        if not provider.closed: await playback.evaluate()
    entry.async_on_unload(async_track_time_interval(hass,refresh,timedelta(hours=6)))
    # Retry unavailable/stale selected Holiday data without delaying astronomy.
    entry.async_on_unload(async_track_time_interval(hass,refresh_native,timedelta(minutes=5)))
    entry.async_create_background_task(hass,refresh_native(),"matrix native calendar refresh")
    entry.async_create_background_task(hass,refresh(),"matrix provider refresh")
    await playback.evaluate()
    return True

async def async_unload_entry(hass, entry):
    entry.runtime_data.providers.closed=True
    entry.runtime_data.providers.calendar_sources.close()
    await entry.runtime_data.liveview.close()
    await entry.runtime_data.playback.shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
