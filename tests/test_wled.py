import unittest
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("wled", Path(__file__).resolve().parents[1] / "custom_components/matrix_display/wled.py")
wled = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wled)
normalize_host, identity = wled.normalize_host, wled.identity

class TestWled(unittest.TestCase):
    def test_host(self):
        self.assertEqual(normalize_host(' Matrix_LED.local '), 'Matrix_LED.local')
        self.assertEqual(normalize_host('10.0.0.2:80'), '10.0.0.2:80')
    def test_invalid_host(self):
        for host in ['', 'http://host', 'user@host', 'host/path', 'host?x=1', 'host:bad', 'bad host']:
            with self.subTest(host=host), self.assertRaises(ValueError):
                normalize_host(host)
    def test_identity(self):
        self.assertEqual(identity({'mac':'AA:BB:CC:DD:EE:FF','ver':'16.0.1','leds':{'count':400}})['mac'],'aabbccddeeff')
    def test_bad_identity(self):
        for info in [{}, {'mac':'aabbccddeeff','ver':'16.0.1','leds':{'count':0}}]:
            with self.assertRaises(ValueError): identity(info)
