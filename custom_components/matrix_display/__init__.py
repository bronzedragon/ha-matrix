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
from .production import load_library
from .playlist import Playback, load_playlists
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
    def read_night():
        state = hass.states.get("sensor.hanukkah_night")
        return state.state if state else None
    coordinator.renderer = Renderer(
        async_get_clientsession(hass), dict(entry.data),
        lambda: async_dispatcher_send(hass, f'{DOMAIN}_{entry.entry_id}'),
        production=production, read_night=read_night, library_error=library_error,
    )
    store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.scheduler")
    settings=await store.async_load() or {}
    def anchors(now):
        result={}
        for offset in (-1,0,1):
            day=now.date()+timedelta(days=offset)
            result[day]=tuple(dt_util.as_local(t) if t else None for t in (get_astral_event_date(hass,"sunrise",day),get_astral_event_date(hass,"sunset",day)))
        return result
    def providers():
        raw=read_night()
        night=int(raw) if raw and raw.isdigit() and 1<=int(raw)<=8 and hass.states.is_state("binary_sensor.hanukkah_active","on") else None
        zodiac=None
        from homeassistant.helpers import entity_registry as er
        registry=er.async_get(hass)
        signs={"aries","taurus","gemini","cancer","leo","virgo","libra","scorpio","sagittarius","capricorn","aquarius","pisces"}
        for e in registry.entities.values():
            if e.platform=="zodiac" and e.domain=="sensor":
                state=hass.states.get(e.entity_id)
                if state and state.state.lower() in signs:
                    zodiac=state.state.title(); break
        state=hass.states.get("sensor.hanukkah_start_date")
        start=dt_util.parse_date(state.state) if state else None
        return night,zodiac,start
    try:
        playlists=await hass.async_add_executor_job(load_playlists,coordinator.renderer.production)
    except Exception:
        _LOGGER.exception("Unable to load playlist catalog")
        playlists={}
    playback=Playback(coordinator.renderer,playlists,dt_util.now,anchors,providers,settings=settings)
    playback.save=lambda:store.async_delay_save(playback.settings,1)
    coordinator.playback=playback
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async def tick(_now):
        await playback.evaluate()
    entry.async_on_unload(async_track_time_interval(hass,tick,timedelta(seconds=15)))
    await playback.evaluate()
    return True

async def async_unload_entry(hass, entry):
    await entry.runtime_data.playback.shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
