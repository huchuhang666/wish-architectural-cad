"""Shared serialization, process isolation and external dependency checks."""

import json, os, shutil, subprocess, sys, uuid, hashlib
from pathlib import Path
from .geom import load, digest as digest

ROOT = Path(__file__).resolve().parent


def need(pred, msg):
    if not pred:
        raise ValueError(msg)


def sha(p):
    with Path(p).open("rb") as fp:
        h = hashlib.sha256()
        for chunk in iter(lambda: fp.read(1048576), b""):
            h.update(chunk)
        return h.hexdigest()


def atomic(p, x):
    p = Path(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    tmp = p.with_name(p.name + "." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(
        json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + "\n", "utf8"
    )
    tmp.replace(p)


def blender_path():
    manual = os.environ.get("WISH_BLENDER")
    if manual:
        f = Path(manual)
        need(
            f.is_absolute() and f.is_file(),
            "WISH_BLENDER must name the Blender executable",
        )
        return str(f)
    app = shutil.which("blender")
    if app:
        return str(Path(app).resolve())
    if sys.platform == "darwin":
        f = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if f.is_file():
            return str(f)
    if os.name == "nt":
        for key in ["ProgramFiles", "ProgramFiles(x86)"]:
            if key not in os.environ:
                continue
            f = Path(os.environ[key])
            for sub in [
                "Blender Foundation/Blender */blender.exe",
                "Steam/steamapps/common/Blender/blender.exe",
            ]:
                for file in sorted(f.glob(sub), reverse=True):
                    if file.is_file():
                        return str(file)
    raise FileNotFoundError(
        "Set WISH_BLENDER to your installed Blender executable. See docs/studio.md"
    )


def worker(folder, script, *args):
    env = dict(os.environ)
    for k in (
        "PYTHONPATH",
        "PYTHONHOME",
        "BLENDER_USER_SCRIPTS",
        "BLENDER_USER_EXTENSIONS",
    ):
        env.pop(k, None)
    log = folder / (script + ".log")
    with log.open("wb") as fp:
        r = subprocess.run(
            [
                blender_path(),
                "--background",
                "--factory-startup",
                "--offline-mode",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                str(ROOT / (script + ".py")),
                "--",
                *map(str, args),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=fp,
            stderr=subprocess.STDOUT,
            timeout=3600,
        )
    need(r.returncode == 0, "Blender failed. Inspect " + str(log))


def runblend(w, j, worker_name="native"):
    atomic(w / "plan.json", j)
    worker(w, worker_name, w)
    return load(w / "blender-proof.json")


def readblend(w, src=None):
    worker(w, "blender_io", "read" if src else "write", w, src or w / "scene.json")
    return load(w / "blender.read.json")
