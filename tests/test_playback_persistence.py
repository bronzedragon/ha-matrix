import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

package=types.ModuleType("matrix_persistence_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/matrix_display")]
sys.modules[package.__name__]=package
Playback=importlib.import_module(package.__name__+".playlist").Playback

class Renderer:
    def __init__(self):
        self.enabled=False
        self.changed=lambda:None
        self.stop=AsyncMock()
    async def authorize(self,value):
        self.enabled=value

class PersistenceTests(unittest.IsolatedAsyncioTestCase):
    def playback(self,settings=None):
        p=Playback(Renderer(),{},lambda:None,lambda now:{},lambda:(None,None,None),settings=settings)
        p.evaluate=AsyncMock()
        return p
    async def test_default_and_invalid(self):
        for settings in ({},{"renderer_enabled":"true","auto":1}):
            p=self.playback(settings)
            self.assertFalse(p.r.enabled)
            self.assertFalse(p.auto)
    async def test_restore_combinations(self):
        for enabled in (True,False):
            for auto in (True,False):
                p=self.playback({"renderer_enabled":enabled,"auto":auto})
                self.assertEqual((p.r.enabled,p.auto),(enabled,auto))
    async def test_save_and_disable(self):
        p=self.playback()
        saved=[]
        async def persist():
            saved.append(p.settings())
        p.persist_controls=persist
        await p.authorize(True)
        await p.set_auto(True)
        self.assertEqual([(s["renderer_enabled"],s["auto"]) for s in saved],[(True,False),(True,True)])
        await p.authorize(False)
        self.assertEqual((saved[-1]["renderer_enabled"],saved[-1]["auto"]),(False,False))
    async def test_shutdown_preserves_preferences(self):
        p=self.playback({"renderer_enabled":True,"auto":True})
        p.persist_controls=AsyncMock()
        await p.shutdown()
        self.assertFalse(p.r.enabled)
        self.assertFalse(p.auto)
        p.r.stop.assert_awaited()
        p.persist_controls.assert_not_awaited()
        self.assertTrue(p.settings()["renderer_enabled"])
        self.assertTrue(p.settings()["auto"])
        await p.shutdown()
        self.assertTrue(p.settings()["auto"])
    async def test_auto_independent(self):
        p=self.playback({"renderer_enabled":True,"auto":True})
        await p.set_auto(False)
        self.assertTrue(p.settings()["renderer_enabled"])
        self.assertFalse(p.settings()["auto"])
        p=self.playback()
        await p.set_auto(True)
        self.assertFalse(p.r.enabled)
        self.assertTrue(p.settings()["auto"])
