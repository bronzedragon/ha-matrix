import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1]/"custom_components"/"matrix_display"
package = types.ModuleType("matrix_renderer_fixture")
package.__path__ = [str(COMPONENT)]
sys.modules[package.__name__] = package
r = importlib.import_module(package.__name__+".renderer")
p = importlib.import_module(package.__name__+".production")

class TestProductionRenderer(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = p.load_library()

    def make(self, size=20, night=None):
        return r.Renderer(None,{"width":size,"height":size,"host":"matrix.local","mac":"aabbccddeeff","segment":"full"},lambda:None,production=self.library,read_night=lambda:night)

    def fake_transport(self, renderer, stop_after):
        state = {"on":False,"bri":100,"seg":[{"id":0,"start":0,"stop":20,"startY":0,"stopY":20,"on":True,"bri":200,"fx":1,"n":"Previous","frz":False}]}
        raw = {"info":{"mac":"aabbccddeeff","ver":"16.0.1","leds":{"count":400,"matrix":{"w":20,"h":20}}},"state":state,"effects":["Solid","Scrolling Text"]}
        posts=[]
        async def get(): return raw
        async def post(payload): posts.append(payload)
        async def wait(seconds):
            if len(posts)>=stop_after: renderer.stop_event.set()
        renderer.get=get
        renderer.post=post
        renderer.wait=wait
        return posts

    async def test_catalog_and_authorization(self):
        renderer=self.make()
        self.assertEqual(len(renderer.displays),90)
        self.assertEqual(len(self.make(16).displays),6)
        self.assertFalse(renderer.enabled)
        with self.assertRaises(ValueError): await renderer.play()

    async def test_nightly_rejects_before_writes(self):
        renderer=self.make(night="0")
        renderer.enabled=True
        renderer.display="hanukkah_menorah"
        with self.assertRaises(ValueError): await renderer.play()
        self.assertIsNone(renderer.task)

    async def test_original_pixel_stream_and_restore(self):
        renderer=self.make()
        display=next(d for d in self.library.values() if d.name=="ChristmasTree")
        posts=self.fake_transport(renderer,2)
        await renderer.run(display.key,60)
        self.assertEqual(posts[1]["seg"][0]["i"],display.pixels(display.sequence[0]))
        self.assertEqual(posts[-1]["on"],False)
        self.assertEqual(posts[-1]["bri"],100)
        self.assertEqual(posts[-1]["seg"][0]["fx"],1)
        self.assertEqual(renderer.state,"idle")

    async def test_native_text_settings(self):
        renderer=self.make()
        display=next(d for d in self.library.values() if d.native)
        posts=self.fake_transport(renderer,2)
        await renderer.run(display.key,60)
        payload=posts[1]["seg"][0]
        self.assertEqual(payload["fx"],1)
        self.assertEqual(payload["n"],display.native_settings["n"])
        self.assertEqual(payload["col"],display.native_settings["col"])
        self.assertNotIn("stop",payload)
        self.assertEqual(posts[-1]["seg"][0]["n"],"Previous")
        self.assertEqual(renderer.state,"idle")

    async def test_menorah_selected_night(self):
        renderer=self.make(night="4")
        posts=self.fake_transport(renderer,2)
        renderer.enabled=True
        renderer.display="hanukkah_menorah"
        await renderer.play()
        await renderer.task
        d=self.library["hanukkah_menorah"]
        self.assertEqual(posts[1]["seg"][0]["i"],d.pixels(d.cycle(4)[0][0]))

    async def test_phase_playback(self):
        renderer=self.make()
        renderer.enabled=True
        renderer.display="lunar_phase"
        renderer.read_phase=lambda:"first_quarter"
        posts=self.fake_transport(renderer,2)
        await renderer.play()
        await renderer.task
        self.assertEqual(posts[1]["seg"][0]["i"],r.encode(r.phase_frame("first_quarter",20,20)))
        self.assertFalse(posts[-1]["on"])

    async def test_hebrew_playback_restore(self):
        renderer=self.make()
        renderer.enabled=True
        renderer.display=p.hebrew.KEY
        posts=self.fake_transport(renderer,5)
        await renderer.play()
        await renderer.task
        d=self.library[p.hebrew.KEY]
        self.assertEqual(posts[1]['seg'][0]['i'],d.pixels('0'))
        self.assertEqual(posts[4]['seg'][0]['i'],d.pixels('3'))
        self.assertEqual(posts[-1]['bri'],100)
        self.assertFalse(posts[-1]['on'])
        self.assertEqual(renderer.state,'idle')

    async def test_english_gradient_playback(self):
        renderer=self.make()
        renderer.enabled=True
        d=next(d for d in self.library.values() if d.name==p.hanukkah_text.ENGLISH_NAME)
        renderer.display=d.key
        posts=self.fake_transport(renderer,5)
        await renderer.play()
        await renderer.task
        self.assertEqual(posts[1]['seg'][0]['i'],d.pixels('0'))
        self.assertEqual(posts[4]['seg'][0]['i'],d.pixels('3'))
        self.assertFalse(posts[-1]['on'])
        self.assertEqual(renderer.state,'idle')
