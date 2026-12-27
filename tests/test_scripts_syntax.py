import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestCADScripts(unittest.TestCase):
    def test_python_scripts_parse_and_clean(self):
        py_files = [
            ROOT / "cadquery" / "hex_textured_enclosure.py",
            ROOT / "cadquery" / "usb_keychain_case.py",
            ROOT / "fusion360" / "sheet_metal_banana_leaf.py",
        ]
        for p in py_files:
            txt = p.read_text(encoding="utf-8")
            ast.parse(txt, filename=str(p))
            self.assertNotIn("ignius", txt.lower(), f"Branding left in {p.name}")

    def test_openscad_balanced_braces(self):
        scad = (ROOT / "openscad" / "cat_ear_esp32c3_case.scad").read_text(encoding="utf-8")
        self.assertEqual(scad.count("{"), scad.count("}"))
        self.assertEqual(scad.count("("), scad.count(")"))
        self.assertNotIn("ignius", scad.lower())


if __name__ == "__main__":
    unittest.main()
