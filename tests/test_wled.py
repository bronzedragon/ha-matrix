import unittest
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("wled", Path(__file__).resolve().parents[1] / "custom_components/matrix_display/wled.py")
wled = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wled)

class TestWled(unittest.TestCase):
    def test_host(self):
        self.assertEqual(wled.normalize_host(' Matrix_LED.local '), 'Matrix_LED.local')
        self.assertEqual(wled.normalize_host('10.0.0.2:80'), '10.0.0.2:80')
    def test_invalid_host(self):
        for host in ['', 'http://host', 'user@host', 'host/path', 'host?x=1', 'host:bad', 'bad host']:
            with self.subTest(host=host), self.assertRaises(ValueError):
                wled.normalize_host(host)
    def test_identity(self):
        self.assertEqual(wled.identity({'mac':'AA:BB:CC:DD:EE:FF','ver':'16.0.1','leds':{'count':400}})['mac'],'aabbccddeeff')
    def test_bad_identity(self):
        for info in [{}, {'mac':'aabbccddeeff','ver':'16.0.1','leds':{'count':0}}]:
            with self.assertRaises(ValueError): wled.identity(info)
    def fixture(self):
        info = wled.identity({'mac':'aabbccddeeff','ver':'16.0.1','leds':{'count':400,'matrix':{'w':20,'h':20}}})
        info['segments'] = wled.segments({'seg':[{'id':0,'start':0,'stop':20,'startY':0,'stopY':20},{'id':1,'start':5,'stop':15,'startY':2,'stopY':12},{'id':2,'start':0,'stop':400},{'id':3,'start':0,'stop':20,'startY':0,'stopY':1}]},info)
        return info
    def test_matrix(self):
        self.assertEqual(wled.geometry(self.fixture(),'full',0,0),(20,20))
    def test_segment(self):
        info = self.fixture()
        self.assertEqual(set(info['segments']),{'0','1'})
        self.assertEqual(wled.geometry(info,'1',0,0),(10,10))
        self.assertEqual(info['segments']['1']['x'],5)
    def test_missing_segment(self):
        with self.assertRaises(ValueError): wled.geometry(self.fixture(),'9',0,0)
    def test_manual(self):
        info = {'matrix_width':0,'matrix_height':0,'count':400,'segments':{}}
        self.assertEqual(wled.geometry(info,'full',20,20),(20,20))
        with self.assertRaises(ValueError): wled.geometry(info,'full',16,16)
