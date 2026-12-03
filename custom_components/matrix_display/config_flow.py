"""Manual WLED configuration, without changing controller state."""
import asyncio
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN
from .wled import normalize_host, probe


class MatrixConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                host = normalize_host(user_input['host'])
                info = await probe(async_get_clientsession(self.hass), host)
                if user_input['width'] * user_input['height'] != info['count']:
                    errors['base'] = 'dimensions'
                else:
                    await self.async_set_unique_id(info['mac'])
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title=user_input['name'], data={**user_input, 'host': host, 'mac': info['mac']})
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError):
                errors['base'] = 'cannot_connect'
        defaults = user_input or {'name': 'Matrix', 'host': '', 'width': 20, 'height': 20}
        schema = vol.Schema({vol.Required('name', default=defaults['name']): str, vol.Required('host', default=defaults['host']): str, vol.Required('width', default=defaults['width']): vol.All(vol.Coerce(int), vol.Range(min=1,max=256)), vol.Required('height', default=defaults['height']): vol.All(vol.Coerce(int), vol.Range(min=1,max=256))})
        return self.async_show_form(step_id='user', data_schema=schema, errors=errors)
