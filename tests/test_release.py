import json
from pathlib import Path
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from wish_cad import spec
from wish_cad.cli import build_plan, inspect_sheet, validate_release_spec

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "reading-room.json"


class ReleaseChecks(unittest.TestCase):
    def test_generation_errors_appear_in_report(self):
        model = spec.load(EXAMPLE)
        with TemporaryDirectory() as root, \
            patch("wish_cad.cad.drawing.draw_plan", side_effect=RuntimeError("plan interrupted")), \
            patch("wish_cad.cad.elevation.write_all", return_value={"section:A": {"error": "section interrupted"}}), \
            patch("wish_cad.cad.fonts.selected_font", return_value=Path("test-font.ttf")), \
            patch("ezdxf.fonts.fonts.load"), \
            patch("ezdxf.fonts.fonts.font_manager.has_font", return_value=True):
            report, path = build_plan(model, Path(root) / "new")
            self.assertFalse(report["ok"])
            self.assertTrue(any("plan interrupted" in s for s in report["issues"]))
            self.assertTrue(any("section interrupted" in s for s in report["issues"]))
            self.assertEqual(report, json.loads(path.read_text(encoding="utf-8")))

    def test_missing_pdf_and_dxf_repair_are_errors(self):
        with TemporaryDirectory() as root:
            dxf = Path(root) / "floor.dxf"
            png = Path(root) / "floor.png"
            dxf.write_text("DXF fixture", encoding="ascii")
            png.write_text("PNG fixture", encoding="ascii")
            problems = inspect_sheet("plan:1F", {"dxf": str(dxf), "png": str(png), "fixes": 1})
        self.assertTrue(any("Missing or empty PDF" in s for s in problems))
        self.assertTrue(any("1 fixes" in s for s in problems))

    def test_optional_readback_error_keeps_verified_sketchup_and_board(self):
        from wish_cad.desktop import workflow

        model = spec.load(EXAMPLE)
        cad = {"ok": True, "issues": [], "sheets": {"plan:1F": {"dxf": "plan.dxf", "png": "plan.png"}}}
        su = {"files": {"skp": "saved.skp", "views": {}}, "save": {}, "reopened": {}}

        with (
            TemporaryDirectory() as root,
            patch("wish_cad.desktop.workflow.desktop_lock", return_value=nullcontext()),
            patch("wish_cad.desktop.workflow.build_plan", return_value=(cad, Path("cad.json"))),
            patch("wish_cad.desktop.sketchup.build", return_value=su),
            patch("wish_cad.desktop.board.render_png", return_value="board.png"),
            patch("wish_cad.desktop.autocad.readback", side_effect=RuntimeError("AutoCAD unavailable")),
        ):
            report, path = workflow.run(model, Path(root) / "new", autocad=True)

            self.assertFalse(report["ok"])
            self.assertTrue(report["core_ok"])
            self.assertEqual(report["issues"], ["AutoCAD: AutoCAD unavailable"])
            self.assertEqual(report["files"]["skp"], "saved.skp")
            self.assertEqual(report["files"]["board_png"], "board.png")
            self.assertEqual(report, json.loads(path.read_text(encoding="utf-8")))

    def test_bookbar_uses_packaged_assets_without_collisions(self):
        from wish_cad.assets import DIRECTORY, FURNITURE

        model = spec.load(EXAMPLE.with_name("bookbar.json"))
        self.assertEqual(model.name, "庭角书吧")
        self.assertEqual(model.warnings, [])
        furniture = [box for box in model.boxes if box.asset]
        self.assertEqual(len(furniture), 18)
        for box in furniture:
            self.assertTrue((DIRECTORY / FURNITURE[box.asset][0]).is_file())
        self.assertTrue((DIRECTORY / model.textures["wood_floor_light"][0]).is_file())

    def test_section_ids_cannot_escape_or_overwrite(self):
        raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        section = raw["sections"][0]
        raw["sections"] += [dict(section, id="a"), dict(section, id="../escaped")]
        with self.assertRaisesRegex(ValueError, "Duplicate section ID"):
            validate_release_spec(spec.build_model(raw))
        with self.assertRaisesRegex(ValueError, "Invalid section ID"):
            validate_release_spec(spec.build_model(raw))


if __name__ == "__main__":
    unittest.main()
