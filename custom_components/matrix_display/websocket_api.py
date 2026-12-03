"""Authenticated HA WebSocket preview commands, registered once."""
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from .const import DOMAIN
from .preview import static_preview

def resolve(hass,connection,msg):
    entity_id=msg["entity_id"]
    entity=er.async_get(hass).async_get(entity_id)
    if entity is None or entity.platform!=DOMAIN or not entity.config_entry_id:
        raise ValueError("Select a Matrix Display entity")
    if not connection.user.permissions.check_entity(entity_id,"read"):
        raise ValueError("Entity access denied")
    entry=hass.config_entries.async_get_entry(entity.config_entry_id)
    if entry is None or entry.state!=ConfigEntryState.LOADED:
        raise ValueError("Matrix Display is not loaded")
    return entry.runtime_data

@websocket_api.websocket_command({vol.Required("type"):"matrix_display/preview",vol.Required("entity_id"):str})
@websocket_api.async_response
async def preview(hass,connection,msg):
    try:
        coordinator=resolve(hass,connection,msg)
        data=await static_preview(hass,coordinator.renderer)
        data["playing"]=coordinator.renderer.state=="playing"
        connection.send_result(msg["id"],data)
    except (ValueError,KeyError,OSError) as err:
        connection.send_error(msg["id"],"preview_unavailable",str(err))

@websocket_api.websocket_command({vol.Required("type"):"matrix_display/subscribe",vol.Required("entity_id"):str,vol.Optional("fps",default=15):vol.All(int,vol.Range(min=1,max=15))})
@websocket_api.async_response
async def subscribe(hass,connection,msg):
    try:
        coordinator=resolve(hass,connection,msg)
        unsubscribe=coordinator.liveview.subscribe(lambda data:connection.send_event(msg["id"],data),msg["fps"])
        connection.subscriptions[msg["id"]]=unsubscribe
        connection.send_result(msg["id"])
    except ValueError as err:
        connection.send_error(msg["id"],"preview_unavailable",str(err))


@websocket_api.websocket_command({vol.Required("type"):"matrix_display/controls",vol.Required("entity_id"):str})
@websocket_api.async_response
async def controls(hass,connection,msg):
    """Discover existing control entities by config entry and stable unique ID."""
    try:
        coordinator=resolve(hass,connection,msg)
        registry=er.async_get(hass)
        anchor=registry.async_get(msg["entity_id"])
        prefix=coordinator.renderer.data["mac"]+"_"
        keys={"play":"button","stop":"button","play_playlist":"button",
              "next_display_button":"button","resume_automatic":"button",
              "renderer_enabled":"switch","auto":"switch"}
        result={}
        for entity in er.async_entries_for_config_entry(registry,anchor.config_entry_id):
            if entity.platform!=DOMAIN or entity.disabled_by or not entity.unique_id.startswith(prefix):
                continue
            key=entity.unique_id[len(prefix):]
            if keys.get(key)!=entity.domain:
                continue
            if connection.user.permissions.check_entity(entity.entity_id,"control"):
                result[key]=entity.entity_id
        connection.send_result(msg["id"],result)
    except (ValueError,KeyError) as err:
        connection.send_error(msg["id"],"controls_unavailable",str(err))

def register(hass):
    marker=DOMAIN+"_preview_registered"
    if hass.data.get(marker): return
    websocket_api.async_register_command(hass,preview)
    websocket_api.async_register_command(hass,subscribe)
    websocket_api.async_register_command(hass,controls)
    hass.data[marker]=True
