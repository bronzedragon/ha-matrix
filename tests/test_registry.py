import unittest
import importlib.util
import sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("matrix_registry",Path(__file__).resolve().parents[1]/"custom_components/matrix_display/registry.py")
r=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=r
spec.loader.exec_module(r)

class TestRegistry(unittest.TestCase):
    def test_six(self):
        self.assertEqual(len(r.DISPLAYS),6)
    def test_frames(self):
        for k,d in r.DISPLAYS.items():
            if not d.native:
                for i in range(len(d.durations)):
                    self.assertEqual(len(r.frame(k,i,20,20)),400)
    def test_encode(self):
        self.assertEqual(r.encode(["FF0000","FF0000","000000"]),[0,2,"FF0000",2,3,"000000"])
    def test_round_trip(self):
        for k,d in r.DISPLAYS.items():
            if d.native: continue
            p=r.frame(k,0,20,20)
            e=r.encode(p)
            out=[]
            for i in range(0,len(e),3):
                self.assertEqual(len(out),e[i])
                out.extend([e[i+2]]*(e[i+1]-e[i]))
            self.assertEqual(p,out)
    def test_address(self):
        p=r.frame("address",0,20,20)
        self.assertEqual([p[i] for i in (0,19,380,399)],["FF0000","00FF00","0000FF","FFFFFF"])
    def test_timing(self):
        self.assertEqual(r.DISPLAYS["timing"].durations,(.25,.75,2.))
