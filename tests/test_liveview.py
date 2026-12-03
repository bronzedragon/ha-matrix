import importlib.util
import sys
import unittest
import types
from pathlib import Path
package=types.ModuleType("preview_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"matrix_display")]
sys.modules[package.__name__]=package
import importlib
# Test pure decoding without requiring aiohttp in the lightweight CI environment.
import ast
source=Path(package.__path__[0],"liveview.py").read_text()
tree=ast.parse(source)
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="decode_frame"]
import json,re
ns={"json":json,"HEX":re.compile(r"[0-9a-fA-F]+")}
exec(compile(ast.Module(body=nodes,type_ignores=[]),"<decode_frame>","exec"),ns)
decode=ns["decode_frame"]
class LiveDecode(unittest.TestCase):
    def test_json(self):
        self.assertEqual(decode('{"leds":["FF0000","00FF00"],"n":1}',2,1),["FF0000","00FF00"])
    def test_binary(self):
        self.assertEqual(decode(bytes([76,1,255,0,0,0,255,0]),2,1),["ff0000","00ff00"])
    def test_invalid(self):
        for raw in ['{}','[]','{"leds":["invalid"]}', '{"leds":["FFFFFF"],"n":2}',b'L']:
            self.assertIsNone(decode(raw,1,1))
    def test_matrix_v2(self):
        rgb=bytes([255,0,0,0,255,0,0,0,255,255,255,255])
        packet=bytes([76,2,2,2])+rgb
        self.assertEqual(decode(packet,2,2),["ff0000","00ff00","0000ff","ffffff"])
        self.assertEqual(decode(packet+bytes(3),2,2),decode(packet,2,2))
        self.assertIsNone(decode(packet[:-1],2,2))
        self.assertIsNone(decode(packet,4,1))
        self.assertIsNone(decode(bytes([76,3,2,2])+rgb,2,2))
    def test_yard_west_20x20(self):
        packet=bytes([76,2,20,20])+bytes([255,255,255,0,0,0])*200
        pixels=decode(packet,20,20)
        self.assertEqual(len(pixels),400)
        self.assertEqual(pixels[:4],["ffffff","000000","ffffff","000000"])
