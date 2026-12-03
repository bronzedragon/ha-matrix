"""Discover and configure WLED matrices without writing controller state."""
import asyncio
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN
from .wled import normalize_host, probe, geometry

PROBE_ERRORS = (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError)

class MatrixConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    async def async_step_user(self, user_input=None):
        """Allow existing native WLED entries or a manually supplied host."""
        choices = {'manual': 'Enter hostname manually'}
        for entry in self.hass.config_entries.async_entries('wled'):
            if entry.data.get('host'):
                choices[entry.entry_id] = entry.title
        if user_input is not None:
            selected = user_input['controller']
            if selected != 'manual':
                entry = self.hass.config_entries.async_get_entry(selected)
                if entry and entry.domain == 'wled' and entry.data.get('host'):
                    return await self.async_step_connect({'host': entry.data['host']})
                return self.async_abort(reason='cannot_connect')
            return await self.async_step_connect()
        return self.async_show_form(step_id='user', data_schema=vol.Schema({vol.Required('controller', default='manual'): vol.In(choices)}))

    async def async_step_zeroconf(self, discovery_info):
        host = discovery_info.host
        if ':' in host and not host.startswith('['):
            host = f'[{host}]'
        if discovery_info.port != 80:
            host = f'{host}:{discovery_info.port}'
        try:
            self._host = normalize_host(host)
            self._info = await probe(async_get_clientsession(self.hass), self._host)
        except PROBE_ERRORS:
            return self.async_abort(reason='cannot_connect')
        await self.async_set_unique_id(self._info['mac'])
        self._abort_if_unique_id_configured()
        if not self._info['matrix_width']:
            return self.async_abort(reason='not_matrix')
        self.context['title_placeholders'] = {'name': self._info['name']}
        return await self.async_step_geometry()

    async def async_step_connect(self, user_input=None):
        errors = {}
        old = self._get_reconfigure_entry() if self.source == 'reconfigure' else None
        if user_input is not None:
            try:
                self._host = normalize_host(user_input['host'])
                self._info = await probe(async_get_clientsession(self.hass), self._host)
            except PROBE_ERRORS:
                errors['base'] = 'cannot_connect'
            else:
                await self.async_set_unique_id(self._info['mac'])
                if old:
                    self._abort_if_unique_id_mismatch(reason='unique_id_mismatch')
                else:
                    self._abort_if_unique_id_configured()
                return await self.async_step_geometry()
        return self.async_show_form(step_id='connect', data_schema=vol.Schema({vol.Required('host', default=(user_input or {}).get('host', old.data['host'] if old else '')): str}), errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        return await self.async_step_connect(user_input)

    async def async_step_geometry(self, user_input=None):
        old = self._get_reconfigure_entry() if self.source == 'reconfigure' else None
        info = self._info
        choices = {'full': 'Full matrix'}
        choices.update({key: f"{s['name']} ({s['width']} × {s['height']})" for key,s in info['segments'].items()})
        errors = {}
        if user_input is not None:
            try:
                w,h = geometry(info, user_input['segment'], user_input.get('width',0), user_input.get('height',0))
            except ValueError:
                errors['base'] = 'dimensions'
            else:
                data = {'host':self._host, 'mac':info['mac'], 'width':w,'height':h,'segment':user_input['segment'],'name':user_input['name']}
                if old:
                    return self.async_update_reload_and_abort(old, title=user_input['name'], data_updates=data)
                return self.async_create_entry(title=user_input['name'], data=data)
        previous = user_input or (old.data if old else {})
        selected = str(previous.get('segment','full'))
        fields = {vol.Required('name',default=previous.get('name',old.title if old else info['name'])):str,vol.Required('segment',default=selected if selected in choices else 'full'):vol.In(choices)}
        if not info['matrix_width']:
            fields.update({vol.Required('width',default=previous.get('width',20)):vol.All(vol.Coerce(int),vol.Range(min=1,max=256)),vol.Required('height',default=previous.get('height',20)):vol.All(vol.Coerce(int),vol.Range(min=1,max=256))})
        return self.async_show_form(step_id='geometry',data_schema=vol.Schema(fields),errors=errors,description_placeholders={'dimensions':f"{info['matrix_width']} × {info['matrix_height']}" if info['matrix_width'] else 'Manual'})
