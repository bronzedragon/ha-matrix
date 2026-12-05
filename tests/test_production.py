import hashlib
import importlib
import sys
import types
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT/'custom_components'/'matrix_display'
if not COMPONENT.is_dir():
    COMPONENT = ROOT/'pkg'
package = types.ModuleType('matrix_production_fixture')
package.__path__ = [str(COMPONENT)]
sys.modules[package.__name__] = package
p = importlib.import_module(package.__name__+'.production')

class TestProduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = p.load_library()

    def test_archive_integrity(self):
        self.assertEqual(hashlib.sha256(p.ARCHIVE.read_bytes()).hexdigest(),'b99bdc0c2f76c6c66c57a560898db7c9082685be7715b34a8b23a05e95003da6')
        with ZipFile(p.ARCHIVE) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(sum(n.endswith('.png') for n in z.namelist()),437)

    def test_inventory(self):
        self.assertEqual(len(self.library),76)
        self.assertEqual(len({d.category for d in self.library.values()}),16)
        self.assertEqual(sum(len(d.frames) for d in self.library.values() if d.key!=p.hebrew.KEY and d.name!=p.hanukkah_text.ENGLISH_NAME),652)
        self.assertEqual(sum(d.native for d in self.library.values()),9)

    def test_dreidel(self):
        d = self.library['hanukkah_dreidel']
        cycle = d.cycle()
        self.assertEqual(len(cycle),37)
        self.assertEqual(sum(t for _,t in cycle[:-1]),18)
        self.assertEqual(cycle[-1],('Dreidel Result',12))
        for face in d.random_frames['Dreidel Result']:
            self.assertEqual(d.pixels('Dreidel Result',lambda _:face),d.frames[face])

    def test_menorah(self):
        d = self.library['hanukkah_menorah']
        for night in range(1,9):
            self.assertEqual(len(d.cycle(night)),3)
            self.assertTrue(all(label.startswith(f'Hanukkah {night} ') for label,_ in d.cycle(night)))
        for invalid in (None,0,9,'Auto'):
            with self.assertRaises(ValueError): d.cycle(invalid)

    def test_zodiac_timing(self):
        for d in self.library.values():
            if d.category == 'zodiac':
                self.assertEqual(len(d.cycle()),20)
                self.assertAlmostEqual(sum(t for _,t in d.cycle()),40)

    def test_solar_timing(self):
        for d in self.library.values():
            if d.category == 'solar':
                self.assertAlmostEqual(sum(t for _,t in d.cycle()),26 if 'Eclipse' in d.name else 6)

    def test_native_and_preview(self):
        for d in self.library.values():
            if d.native:
                self.assertTrue(d.native_settings['n'])
                self.assertNotIn('id',d.native_settings)
                self.assertNotIn('stop',d.native_settings)
            elif d.key != p.hebrew.KEY and d.name != p.hanukkah_text.ENGLISH_NAME:
                self.assertEqual(p.read_preview(d.preview)[:8],b'\x89PNG\r\n\x1a\n')
        with self.assertRaises(ValueError): p.read_preview('../manifest.json')

    def test_mixed_pixel_stream(self):
        d = next(d for d in self.library.values() if d.name=='ChristmasTree')
        for label in d.sequence:
            self.assertTrue(any(isinstance(a,str) and isinstance(b,str) for a,b in zip(d.pixels(label),d.pixels(label)[1:])))

    def test_invalid_pixel_stream(self):
        for invalid in ([0,399,'000000'],[0,401,'000000'],[0,400,'oops!!']):
            with self.assertRaises(ValueError): p.validate_pixels(invalid)

    def test_hebrew_scroll(self):
        h=p.hebrew
        self.assertEqual(h.TEXT, '\u05d7\u05e0\u05d5\u05db\u05d4 \u05e9\u05de\u05d7!')
        self.assertEqual(len(h.RIBBON),13)
        self.assertEqual(h.RIBBON_WIDTH,99)
        self.assertTrue(all(len(row)==99 for row in h.RIBBON))
        self.assertEqual(h.RIBBON[0][:5], '01110')
        self.assertEqual(h.FRAME_COUNT,120)
        self.assertEqual(h.pixels(0),[h.BLACK]*400)
        self.assertEqual(h.pixels(h.FRAME_COUNT-1),[h.BLACK]*400)
        for i in range(h.FRAME_COUNT-1):
            a,b=h.pixels(i),h.pixels(i+1)
            for y in range(20):
                self.assertEqual([c!=h.BLACK for c in a[y*20:y*20+19]],[c!=h.BLACK for c in b[y*20+1:y*20+20]])
        for i in range(h.FRAME_COUNT):
            p.validate_pixels(h.encode(h.pixels(i)))
        self.assertGreater(len(set(h.pixels(h.RIBBON_WIDTH))),4)

    def test_shared_hanukkah_gradient(self):
        g=p.hanukkah_text
        self.assertEqual(g.gradient(0,0),g.WHITE)
        self.assertEqual(g.gradient(0,16),g.BLUE)
        self.assertNotEqual(g.gradient(0,0),g.gradient(0,8))
        self.assertEqual(g.gradient(0,0),g.gradient(0,32))
        d=next(d for d in self.library.values() if d.name==g.ENGLISH_NAME)
        self.assertFalse(d.native)
        self.assertEqual(d.frame_ms,p.hebrew.FRAME_MS)
        self.assertEqual(g.english_pixels(0),[g.BLACK]*400)
        self.assertEqual(g.english_pixels(len(g.ENGLISH_RIBBON[0])+20),[g.BLACK]*400)
        for i in range(len(g.ENGLISH_RIBBON[0])+20):
            a,b=g.english_pixels(i),g.english_pixels(i+1)
            for y in range(20):
                self.assertEqual([c!=g.BLACK for c in a[y*20+1:y*20+20]], [c!=g.BLACK for c in b[y*20:y*20+19]])
            p.validate_pixels(g.encode(a))
        self.assertGreater(len(set(g.english_pixels(20))),4)
