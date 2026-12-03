"""Read-only WLED identity validation."""
import re
from urllib.parse import urlsplit


def normalize_host(host):
    host = host.strip()
    parsed = urlsplit('http://' + host)
    if not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or any(c.isspace() for c in host):
        raise ValueError('Enter a hostname or IP address, optionally with port')
    _ = parsed.port
    return parsed.netloc


def identity(info):
    mac = re.sub(r'[:-]', '', str(info.get('mac', ''))).lower()
    if not re.fullmatch(r'[0-9a-f]{12}', mac):
        raise ValueError('Invalid WLED MAC')
    leds = info.get('leds', {})
    count = int(leds.get('count', 0))
    if count <= 0 or not info.get('ver'):
        raise ValueError('Invalid WLED information')
    return {'mac': mac, 'count': count, 'version': str(info['ver']), 'name': str(info.get('name') or 'WLED Matrix')}


async def probe(session, host):
    import asyncio
    async with asyncio.timeout(10):
        async with session.get(f'http://{normalize_host(host)}/json/info', allow_redirects=False) as response:
            response.raise_for_status()
            if response.status != 200:
                raise ValueError('Unexpected response')
            return identity(await response.json(content_type=None))
