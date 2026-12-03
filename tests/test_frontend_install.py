import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("frontend_install", Path(__file__).resolve().parents[1] / "custom_components/matrix_display/frontend_install.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class FrontendInstallTests(unittest.TestCase):
    def test_install_update_idempotence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.js"
            source.write_text("version one")
            target = root / "www/community/matrix-display/matrix-adaptive-preview-card.js"
            self.assertTrue(module.install_card(root, source))
            self.assertEqual(target.read_text(), "version one")
            self.assertFalse(module.install_card(root, source))
            other = target.parent / "other.js"
            other.write_text("keep")
            source.write_text("version two")
            self.assertTrue(module.install_card(root, source))
            self.assertEqual(target.read_text(), "version two")
            self.assertEqual(other.read_text(), "keep")
            self.assertEqual(list(target.parent.glob(".matrix-card-*")), [])
    def test_empty_source_preserves_installed_card(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.js"
            source.write_text("valid")
            module.install_card(root, source)
            source.write_text("")
            with self.assertRaises(ValueError):
                module.install_card(root, source)
            self.assertEqual((root / "www/community/matrix-display/matrix-adaptive-preview-card.js").read_text(), "valid")
