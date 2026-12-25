import importlib
import sys
import types
import unittest
from pathlib import Path

package=types.ModuleType("matrix_migration_fixture")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/matrix_display")]
sys.modules[package.__name__]=package
m=importlib.import_module(package.__name__+".migration")
p=importlib.import_module(package.__name__+".production")
play=importlib.import_module(package.__name__+".playlist")

class MigrationTests(unittest.TestCase):
    def test_exact_retirement(self):
        def e(entity_id,unique_id,platform="matrix_display",entry="target"):
            return types.SimpleNamespace(entity_id=entity_id,unique_id=unique_id,platform=platform,config_entry_id=entry)
        entries=[e("sensor.renamed_firmware","mac_version"),
                 e("sensor.renamed_count","mac_count"),
                 e("sensor.geometry","mac_dimensions"),
                 e("sensor.wled_count","mac_count","wled"),
                 e("sensor.other_count","mac_count",entry="other"),
                 e("sensor.other_mac","other_count"),
                 e("switch.example","mac_count"),
                 e("sensor.renderer","mac_fps")]
        self.assertEqual(m.retired_entities(entries,"target","mac"),["sensor.renamed_firmware","sensor.renamed_count"])
        self.assertEqual(m.retired_entities(entries[2:],"target","mac"),[])
        self.assertEqual(len(m.MATRIX_DIAGNOSTICS),4)
    def test_exact_offset_retirement(self):
        def e(entity_id,unique_id,platform="matrix_display",entry="target"):
            return types.SimpleNamespace(entity_id=entity_id,unique_id=unique_id,platform=platform,config_entry_id=entry)
        old=[e("number.renamed_"+key,"mac_"+key) for key in m.RETIRED_OFFSETS]
        other=[e("number.other_offset","mac_morning_start",entry="other"),
               e("number.wled_offset","mac_morning_start","wled"),
               e("number.other_mac","other_morning_start"),
               e("switch.example","mac_morning_start"),
               e("number.factor","mac_airtime_factor_christmas")]
        self.assertEqual(m.retired_entities(old+other,"target","mac"),[e.entity_id for e in old])
        self.assertEqual(m.retired_entities(other,"target","mac"),[])

    def test_playlist_catalog_parity(self):
        library=p.load_library()
        playlists=play.load_playlists(library)
        self.assertEqual(len(library),76)
        self.assertEqual(len(playlists),16)
        self.assertEqual(set(playlists),set(play.RULES))
        names={d.name for d in library.values()}
        for playlist in playlists.values():
            for name,seconds in playlist["slots"]:
                self.assertTrue(name in names or name=="$zodiac")
                self.assertGreater(seconds,0)
