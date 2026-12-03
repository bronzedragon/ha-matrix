"""Read-only WLED geometry and identity."""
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
    matrix = leds.get('matrix') or {}
    w, h = int(matrix.get('w', 0)), int(matrix.get('h', 0))
    if not (w > 0 and h > 1):
        w = h = 0
    return {'mac': mac, 'count': count, 'version': str(info['ver']), 'name': str(info.get('name') or 'WLED Matrix'), 'matrix_width': w, 'matrix_height': h}

def segments(state, info):
    """Only rectangular 2D segments within the reported panel."""
    w, h = info['matrix_width'], info['matrix_height']
    result = {}
    if not w or not h:
        return result
    for seg in state.get('seg', []):
        try:
            sid = int(seg['id'])
            x0, x1 = int(seg['start']), int(seg['stop'])
            y0, y1 = int(seg.get('startY', 0)), int(seg.get('stopY', 1))
            if sid < 0 or not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h and y1-y0 > 1):
                continue
            result[str(sid)] = {'id': sid, 'name': str(seg.get('n') or f'Segment {sid}'), 'width': x1-x0, 'height': y1-y0, 'x': x0, 'y': y0, 'grouping': int(seg.get('grp',1)), 'spacing': int(seg.get('spc',0))}
        except (ValueError, TypeError, KeyError):
            continue
    return result

def geometry(info, segment, width, height):
    if segment != 'full':
        item = info['segments'].get(str(segment))
        if item is None:
            raise ValueError('Segment missing')
        return item['width'], item['height']
    if info['matrix_width']:
        return info['matrix_width'], info['matrix_height']
    if width > 0 and height > 0 and width * height == info['count']:
        return width, height
    raise ValueError('Invalid manual dimensions')

async def probe(session, host):
    import asyncio
    async with asyncio.timeout(10):
        async with session.get(f'http://{normalize_host(host)}/json', allow_redirects=False) as response:
            response.raise_for_status()
            if response.status != 200:
                raise ValueError('Unexpected response')
            raw = await response.json(content_type=None)
    result = identity(raw['info'])
    result['segments'] = segments(raw['state'], result)
    return result
