"""Lossless importer for the Yard West Matrix v1.8.6.2 display library."""
import ast
import json
from pathlib import Path
import re
import shutil
import tempfile

COLLECTIONS = ('autumn','christmas','easter','halloween','hanukkah','independence_day','memorial_day','new_year','solar','spring','st_patrick','summer','thanksgiving','valentine','winter','zodiac')
NATIVE_KEYS = ('n','col','sx','ix','pal','c1','c2','c3','o1','o2','o3','si','m12')
HEX = re.compile(r'[0-9a-fA-F]{6}')


def validate_pixels(tokens):
    """Validate both WLED range and sequential single-color notation."""
    if not isinstance(tokens, list) or not tokens or len(tokens) > 1200:
        raise ValueError('Invalid pixel list')
    position = 0
    indexes = []
    covered = set()
    for token in tokens:
        if type(token) is int:
            if not 0 <= token <= 400 or len(indexes) >= 2:
                raise ValueError('Invalid pixel index')
            indexes.append(token)
            continue
        if not isinstance(token, str) or not HEX.fullmatch(token):
            raise ValueError('Invalid RGB value')
        start = indexes[0] if indexes else position
        stop = indexes[1] if len(indexes) == 2 and indexes[1] > start else start + 1
        if not 0 <= start < stop <= 400:
            raise ValueError('Invalid pixel range')
        covered.update(range(start, stop))
        position = stop
        indexes = []
    if indexes or len(covered) != 400:
        raise ValueError('Frame does not define all 400 pixels')


def convert(source, previews, destination):
    """Import to a new directory, without executing templates or altering legacy files."""
    import yaml
    source, previews, destination = map(Path, (source, previews, destination))
    if destination.exists():
        raise FileExistsError(destination)
    if not source.is_dir():
        raise FileNotFoundError(source)
    groups = {name: [] for name in COLLECTIONS}
    names = set()
    for category in COLLECTIONS:
        for path in sorted((source / category).glob('matrix_*.yaml')):
            data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
            for block in data.get('template', []):
                for sensor in block.get('sensor', []):
                    expression = sensor.get('attributes', {}).get('matrix_display')
                    if not expression:
                        continue
                    expression = expression.strip()
                    if not expression.startswith('{{') or not expression.endswith('}}'):
                        raise ValueError(f'Unsupported registry expression: {path}')
                    meta = ast.literal_eval(expression[2:-2].strip())
                    script = meta['renderer'].removeprefix('script.')
                    if not script.startswith('yard_west_matrix_') or meta['category'] != category:
                        raise ValueError(f'Invalid registration: {path}')
                    key = script.removeprefix('yard_west_matrix_')
                    if meta['name'] in names:
                        raise ValueError(f'Duplicate display: {meta["name"]}')
                    names.add(meta['name'])
                    library = data['script'][script]['variables']['library']
                    result = {'id':key,'name':meta['name'],'category':category,'kind':meta['kind'],'canvas':[20,20], 'sequence':meta['frames'],'frame_ms':meta['frame_ms'],'frame_durations_ms':meta.get('frame_durations_ms',{}),'frames':{},'source':str(path.relative_to(source))}
                    if 'nights' in meta:
                        result['nights'] = meta['nights']
                    if key == 'hanukkah_dreidel':
                        result['random_frames'] = {'Dreidel Result':['Dreidel Nun','Dreidel Gimel','Dreidel Hey','Dreidel Shin']}
                    if meta['kind'] == 'text':
                        value = library[meta['frames'][0]]['seg']
                        value = value[0] if isinstance(value,list) else value
                        if value.get('fx') != 122:
                            raise ValueError(f'Unsupported native effect: {path}')
                        result['native'] = {k:value[k] for k in NATIVE_KEYS if k in value}
                    else:
                        for label,payload in library.items():
                            seg = payload['seg']
                            seg = seg[0] if isinstance(seg,list) else seg
                            validate_pixels(seg['i'])
                            result['frames'][label] = seg['i']
                        result['preview'] = meta.get('preview') or meta['frames'][0].lower().replace(' ','_')
                        for label in result['sequence']:
                            if label not in result['frames'] and label not in result.get('random_frames',{}):
                                raise ValueError(f'Missing frame: {label}')
                    groups[category].append(result)
    if len(names) != 75 or any(not items for items in groups.values()):
        raise ValueError(f'Expected 75 displays in 16 collections; found {len(names)}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.matrix-import-',dir=destination.parent))
    try:
        (temp/'previews').mkdir()
        for category,items in groups.items():
            (temp/f'{category}.json').write_text(json.dumps({'schema':1,'collection':category,'displays':items},separators=(',',':'))+'\n',encoding='utf-8')
            for item in items:
                if 'preview' in item and not (previews/f'{item["preview"]}.png').is_file():
                    raise ValueError(f'Missing preview: {item["preview"]}')
        for png in sorted(previews.glob('*.png')):
            if png.is_file():
                shutil.copyfile(png,temp/'previews'/png.name)
        (temp/'manifest.json').write_text(json.dumps({'schema':1,'source':'Yard West Matrix v1.8.6.2','collections':list(COLLECTIONS),'displays':75},indent=2)+'\n',encoding='utf-8')
        temp.rename(destination)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    return len(names)

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('previews', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(f'Imported {convert(args.source,args.previews,args.destination)} displays')
