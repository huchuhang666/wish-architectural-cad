"""Run against an installed wheel from outside its source tree."""

import json
import tempfile
import unittest
from pathlib import Path
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"


@unittest.skipUnless(
    all(find_spec(p) for p in ["cv2", "shapely", "manifold3d", "pypdf"]),
    "Install .[studio]",
)
class StudioTests(unittest.TestCase):
    def setUp(self):
        from wish_cad.studio.entry import run

        self.run_job = run
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.change = dict(
            before=str(EX / "tea.json"), after=str(EX / "tea-775.json"), ids=["T2_V1"]
        )

    def test_external_cwd(self):
        from wish_cad.studio.entry import invoke

        self.assertEqual(invoke("plan", EX / "revise.config.json")["kept"], 6)
        self.assertEqual(
            len(invoke("batch", EX / "batch.config.json", self.dir / "jobs")["jobs"]), 2
        )

    def test_portable_maps(self):
        from wish_cad.studio.entry import inspect

        self.assertFalse(inspect()["missing_or_corrupt"])
        self.assertEqual(self.run_job("catalog", {})["counts"]["pbr"], 208)

    def test_recipes(self):
        from wish_cad.studio import engine, entry

        for f in ["bookbar", "reading-room", "tea", "tea-775"]:
            s = engine.compiled(EX / (f + ".json"))
            c = entry.settings(s, {})
            self.assertEqual(bool(c["tables"]), f.startswith("tea"))
        self.assertEqual(c["tables"]["T2_V1"], 0.775)

    def test_sync_revision(self):
        src = self.dir / "one"
        dst = self.dir / "two"
        self.run_job("sync", dict(source=self.change["before"]), src)
        args = dict(self.change, files={"cad": str(src / "model.dxf")})
        before = (src / "model.dxf").read_bytes()
        self.assertEqual(self.run_job("plan", args)["kept"], 6)
        r = self.run_job("revise", args, dst)
        self.assertTrue(r["cad"]["ok"])
        self.assertEqual(before, (src / "model.dxf").read_bytes())
        with self.assertRaises(ValueError):
            self.run_job("revise", dict(args, ids=[]), self.dir / "bad")
        with self.assertRaises(FileExistsError):
            self.run_job("revise", args, dst)

    def test_clash_block(self):
        from wish_cad.studio.geom import compile_scene

        with self.assertRaises(ValueError):
            compile_scene({"components": [dict(id=k, kind="box") for k in ("A", "B")]})

    def test_batch_resume(self):
        args = {
            "jobs": [dict(action="sync", config=dict(source=self.change["before"]))]
        }
        a = self.dir / "a"
        self.run_job("batch", args, a)
        r = self.run_job("batch", dict(args, resume_from=str(a)), self.dir / "b")
        self.assertEqual(r["jobs"][0]["status"], "reused")
        (a / "0/model.dxf").write_bytes(b"bad")
        r = self.run_job("batch", dict(args, resume_from=str(a)), self.dir / "c")
        self.assertEqual(r["jobs"][0]["status"], "built")

    def test_delivery(self):
        r = self.run_job(
            "deliver",
            dict(
                project="Demo",
                revision="v1",
                required=["source", "section", "elevations"],
                files={"source": [self.change["before"]]},
                drawings={"scene": self.change["before"]},
            ),
            self.dir / "order",
        )
        args = dict(folder=r["package"], key=r["key"])
        self.assertTrue(self.run_job("verify", args)["verified"])
        (Path(r["package"]) / "tea.json").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.run_job("verify", args)
