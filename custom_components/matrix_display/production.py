"""Read validated, immutable production definitions from the bundled ZIP."""
from dataclasses import dataclass
import json
from pathlib import Path
import random
import re
from zipfile import ZipFile
from .legacy_import import COLLECTIONS, NATIVE_KEYS, validate_pixels
from . import hebrew, hanukkah_text

ARCHIVE = Path(__file__).parent / 'collections' / 'production_library.zip'
PREFIX = 'matrix_display_collections/'
IDENTIFIER = re.compile(r'[a-z0-9_]+')

@dataclass(frozen=True)
class ProductionDisplay:
    key: str
    name: str
    category: str
    kind: str
    sequence: tuple
    frames: dict
    frame_ms: int
    frame_durations_ms: dict
    nights: dict
    random_frames: dict
    native_settings: dict
    preview: str | None

    @property
    def native(self):
        return self.kind == 'text'

    def cycle(self, night=None):
        if self.kind == 'nightly':
            if str(night) not in self.nights:
                raise ValueError('Select Hanukkah night 1–8, or Auto with a valid sensor.hanukkah_night')
            labels = self.nights[str(night)]
        else:
            labels = self.sequence
        return tuple((label,self.frame_durations_ms.get(label,self.frame_ms)/1000) for label in labels)

    def pixels(self, label, chooser=random.choice):
        if label in self.random_frames:
            label = chooser(self.random_frames[label])
        return self.frames[label]


def _duration(value):
    if type(value) is not int or not 1 <= value <= 60000:
        raise ValueError('Invalid frame duration')
    return value


def _parse(item, category, files):
    key = item['id']
    if not isinstance(key,str) or not IDENTIFIER.fullmatch(key) or item['category'] != category or item['canvas'] != [20,20]:
        raise ValueError('Invalid display identity or canvas')
    if not isinstance(item['name'],str) or not item['name']:
        raise ValueError('Invalid display name')
    kind = item['kind']
    if kind not in ('animation','static','nightly','text'):
        raise ValueError('Invalid display kind')
    frames = item['frames']
    sequence = tuple(item['sequence'])
    if not sequence or not all(isinstance(s,str) for s in sequence):
        raise ValueError('Invalid frame sequence')
    frame_ms = _duration(item['frame_ms'])
    overrides = item.get('frame_durations_ms',{})
    for label,value in overrides.items():
        if label not in sequence:
            raise ValueError('Timing override refers to missing frame')
        _duration(value)
    nights = item.get('nights',{})
    choices = item.get('random_frames',{})
    native = item.get('native',{})
    preview = item.get('preview')
    if kind == 'text':
        if frames or nights or choices or not native.get('n') or set(native)-set(NATIVE_KEYS):
            raise ValueError('Invalid text settings')
    else:
        if native or not frames:
            raise ValueError('Missing pixel frames')
        for pixels in frames.values():
            validate_pixels(pixels)
        for label,options in choices.items():
            if label not in sequence or not options or any(option not in frames for option in options):
                raise ValueError('Invalid randomized frame')
        if any(label not in frames and label not in choices for label in sequence):
            raise ValueError('Unknown sequence frame')
        if kind == 'nightly':
            if set(nights) != set('12345678') or any(not seq or any(label not in frames for label in seq) for seq in nights.values()):
                raise ValueError('Invalid Hanukkah night sequences')
        elif nights:
            raise ValueError('Unexpected night sequences')
        if not isinstance(preview,str) or Path(preview).name != preview or f'{PREFIX}previews/{preview}.png' not in files:
            raise ValueError('Missing original preview')
    return ProductionDisplay(key,item['name'],category,kind,sequence,frames,frame_ms,overrides,nights,choices,native,preview)


def load_library(path=ARCHIVE):
    """Load all 75 or fail atomically; never execute legacy scripts or templates."""
    result = {}
    names = set()
    with ZipFile(path) as archive:
        files = set(archive.namelist())
        manifest = json.loads(archive.read(PREFIX+'manifest.json'))
        if manifest['schema'] != 1 or manifest['displays'] != 75 or set(manifest['collections']) != set(COLLECTIONS):
            raise ValueError('Unexpected collection manifest')
        for category in COLLECTIONS:
            group = json.loads(archive.read(PREFIX+category+'.json'))
            if group['schema'] != 1 or group['collection'] != category or not group['displays']:
                raise ValueError('Invalid collection')
            for item in group['displays']:
                display = _parse(item,category,files)
                if display.key in result or display.name in names:
                    raise ValueError('Duplicate display')
                result[display.key] = display
                names.add(display.name)
    if len(result) != 75:
        raise ValueError('Production display count mismatch')
    english = next(d for d in result.values() if d.name == hanukkah_text.ENGLISH_NAME)
    english_frames = hanukkah_text.english_frames()
    for tokens in english_frames.values():
        validate_pixels(tokens)
    result[english.key] = ProductionDisplay(english.key,english.name,english.category,'animation',
        tuple(english_frames),english_frames,hanukkah_text.FRAME_MS,{}, {}, {}, {}, None)
    frames = hebrew.encoded_frames()
    if hebrew.KEY in result or hebrew.NAME in names:
        raise ValueError('Duplicate Hebrew display')
    for tokens in frames.values():
        validate_pixels(tokens)
    result[hebrew.KEY] = ProductionDisplay(hebrew.KEY, hebrew.NAME, 'hanukkah', 'animation',
        tuple(frames), frames, hebrew.FRAME_MS, {}, {}, {}, {}, None)
    return result


def read_preview(stem, path=ARCHIVE):
    """Read an original PNG without extracting the ZIP or accepting paths."""
    if not isinstance(stem,str) or not re.fullmatch(r'[A-Za-z0-9_-]+',stem):
        raise ValueError('Invalid preview name')
    with ZipFile(path) as archive:
        return archive.read(f'{PREFIX}previews/{stem}.png')
