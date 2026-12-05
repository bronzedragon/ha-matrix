import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

package=types.ModuleType("matrix_selection_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/matrix_display")]
sys.modules[package.__name__]=package
s=importlib.import_module(package.__name__+".selection")
r=importlib.import_module(package.__name__+".renderer")
p=importlib.import_module(package.__name__+".production")
pl=importlib.import_module(package.__name__+".playlist")
preview=importlib.import_module(package.__name__+".preview")

class SelectionTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.library=p.load_library()
    def make(self,size=20):
        return r.Renderer(None,{"width":size,"height":size,"mac":"fixture","host":"matrix.local"},lambda:None,production=self.library)
    async def test_defaults_and_catalog(self):
        renderer=self.make()
        self.assertIsNone(renderer.display)
        self.assertEqual(renderer.theme,s.ALL)
        self.assertEqual(len(renderer.displays),90)
        self.assertEqual(len(s.options(renderer.displays,s.ALL)),91)
        self.assertEqual(s.options(renderer.displays,s.ALL)[0],s.NONE)
        self.assertEqual(len(s.themes(renderer.displays)),19)
        self.assertEqual(s.themes(self.make(16).displays),[s.ALL,"Diagnostic"])
        data=await preview.static_preview(None,renderer)
        self.assertEqual(data["pixels"],["000000"]*400)
    async def test_filter_and_reset(self):
        renderer=self.make()
        s.choose_theme(renderer,"Diagnostic")
        self.assertEqual(s.options(renderer.displays,renderer.theme),[s.NONE,"RGB Color Cycle","Pixel Addressing","Checkerboard","Moving Pixel","Variable Timing","Scrolling Text"])
        s.choose_display(renderer,"Checkerboard")
        s.choose_theme(renderer,s.ALL)
        self.assertEqual(renderer.display,"checker")
        s.choose_theme(renderer,"Lunar")
        self.assertIsNone(renderer.display)
        self.assertEqual(len(s.options(renderer.displays,"Lunar")),9)
        with self.assertRaises(ValueError): s.choose_display(renderer,"Checkerboard")
        s.choose_display(renderer,"Lunar Blue Moon")
        self.assertEqual(renderer.display,"lunar_blue")
    async def test_none_stop_and_auto_independence(self):
        renderer=self.make()
        renderer.stop=AsyncMock()
        renderer.play=AsyncMock()
        playback=pl.Playback(renderer,pl.load_playlists(self.library),lambda:None,lambda now:{},lambda:(None,None,None),settings={"auto":True,"renderer_enabled":True})
        self.assertIsNone(playback.selected)
        await playback.manual_display()
        renderer.stop.assert_awaited_once()
        renderer.play.assert_not_awaited()
        self.assertTrue(playback.override)
        self.assertTrue(playback.auto and renderer.enabled)
        playback.override=False
        await playback.manual_playlist()
        self.assertTrue(playback.override)
        self.assertTrue(playback.slots("Christmas"))
        self.assertEqual(len(playback.library),16)
    async def test_no_selection_direct_play_rejected(self):
        renderer=self.make()
        renderer.enabled=True
        with self.assertRaises(ValueError): await renderer.play()

    async def test_phase_preview_and_provider_guard(self):
        renderer=self.make()
        renderer.enabled=True
        s.choose_theme(renderer,"Lunar")
        s.choose_display(renderer,"Lunar Phase")
        renderer.get=AsyncMock()
        renderer.post=AsyncMock()
        with self.assertRaises(ValueError): await renderer.play()
        renderer.get.assert_not_awaited()
        renderer.post.assert_not_awaited()
        data=await preview.static_preview(None,renderer)
        self.assertIn("unavailable",data["text"])
        renderer.read_phase=lambda:"waxing_crescent"
        data=await preview.static_preview(None,renderer)
        self.assertEqual(len(data["pixels"]),400)
        self.assertIn("Waxing Crescent",data["display"])

    async def test_hebrew_theme_preview_playlist(self):
        renderer=self.make()
        s.choose_theme(renderer,'Hanukkah')
        self.assertIn('ST Happy Hanukkah',s.options(renderer.displays,'Hanukkah'))
        s.choose_display(renderer,p.hebrew.NAME)
        data=await preview.static_preview(None,renderer)
        self.assertEqual(data['text'],p.hebrew.TEXT)
        self.assertEqual(data['pixels'],p.hebrew.pixels(p.hebrew.RIBBON_WIDTH))
        playback=pl.Playback(renderer,pl.load_playlists(self.library),lambda:None,lambda now:{},lambda:(4,None,None))
        self.assertIn((p.hebrew.KEY,120),playback.slots('Hanukkah'))
        self.assertEqual(len(playback.slots('Hanukkah')),5)
