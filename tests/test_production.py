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
        self.assertEqual(len(self.library),75)
        self.assertEqual(len({d.category for d in self.library.values()}),16)
        self.assertEqual(sum(len(d.frames) for d in self.library.values()),652)
        self.assertEqual(sum(d.native for d in self.library.values()),10)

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
            else:
                self.assertEqual(p.read_preview(d.preview)[:8],b'\x89PNG\r\n\x1a\n')
        with self.assertRaises(ValueError): p.read_preview('../manifest.json')

    def test_mixed_pixel_stream(self):
        d = next(d for d in self.library.values() if d.name=='ChristmasTree')
        for label in d.sequence:
            self.assertTrue(any(isinstance(a,str) and isinstance(b,str) for a,b in zip(d.pixels(label),d.pixels(label)[1:])))

    def test_invalid_pixel_stream(self):
        for invalid in ([0,399,'000000'],[0,401,'000000'],[0,400,'oops!!']):
            with self.assertRaises(ValueError): p.validate_pixels(invalid)
