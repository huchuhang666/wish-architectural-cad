"""Public actions share the same validation paths in CLI and MCP."""

import sys, shutil, math, time
from pathlib import Path
from . import catalog, engine, geom, adapters, orders
from .common import (
    sha,
    need,
    load,
    atomic,
    digest,
    blender_path,
    worker,
    runblend,
    readblend,
    ROOT,
)
from .increment import tea_profile

ACTIONS = (
    "catalog",
    "diagnose",
    "lookup",
    "sync",
    "visual",
    "plan",
    "revise",
    "native",
    "assets",
    "deliver",
    "verify",
    "bench",
    "batch",
)


def inspect():
    from ..assets import DIRECTORY, FURNITURE, FLOOR
    from ..cad.fonts import selected_font

    bad = []
    for x in load(ROOT / "materials.json").values():
        for channel, v in x["maps"].items():
            f = ROOT / "maps" / v
            if not f.is_file() or sha(f) != x["sha256"][channel]:
                bad.append(v)
    for name in [v[0] for v in FURNITURE.values()] + [FLOOR[0]]:
        f = DIRECTORY / name
        if not f.is_file() or f.stat().st_size < 1024:
            bad.append(name)
    try:
        app = blender_path()
    except (ValueError, OSError) as ex:
        app = None
        msg = str(ex)
    try:
        font = str(selected_font())
    except Exception as e:
        font = None
        bad.append(str(e))
    return dict(
        python=sys.executable,
        missing_or_corrupt=bad,
        blender=app,
        font=font,
        geometry="P1",
        render_ready=bool(app and not bad),
        advice=[msg] if not app else [],
        desktop_check="wish-cad doctor",
    )


def settings(scene, p):
    style = p.get("style", "tea")
    name, concept, colors, sun, ev = catalog.styles[style]
    table = tea_profile(scene)
    quality = p.get("quality", "preview")
    final = quality == "final"
    need(quality in ("preview", "final"), "quality must be preview or final")
    width = p.get("width", 2400 if final else 900)
    samples = p.get("samples", 96 if final else 12)
    need(
        type(width) == type(samples) == int
        and 480 <= width <= 4800
        and 4 <= samples <= 512,
        "resolution or samples out of range",
    )
    need(not final or (width >= 1600 and samples >= 32), "insufficient final quality")
    views = p.get("views", [])
    need(len(views) <= 6, "at most 6 views")
    for v in views:
        eye = v["eye"]
        aim = v["aim"]
        need(
            len(eye) == len(aim) == 3
            and all(math.isfinite(t) and abs(t) < 1e5 for t in eye + aim)
            and math.dist(eye, aim) > 0.01
            and 14 <= v["lens"] <= 180
            and 0 <= v.get("fstop", 0) <= 32,
            "invalid camera",
        )
    return dict(
        style=style,
        title=name,
        concept=concept,
        palette=dict(zip(["oak", "ash", "floor", "plaster", "fabric"], colors)),
        views=views,
        tables=table,
        sun=sun,
        exposure=ev,
        recipe="tea_profile" if table else "general",
        geometry=digest(scene),
        width=width,
        samples=samples,
        quality=quality,
    )


def sync(w, p, s):
    targets = p.get("targets", ["cad"])
    need(targets and set(targets) <= {"cad", "blend", "su"}, "targets: cad, blend, su")
    result = {}
    if "cad" in targets:
        result["cad"] = engine.check(s, adapters.write_cad(s, w, False), w, "cad")
        result["cuts"] = adapters.write_cuts(s, w)
    if "blend" in targets:
        result["blend"] = engine.check(s, readblend(w), w, "blend")
    if "su" in targets:
        from ..desktop.bridge import desktop_lock
        from .su_io import sketchup

        need(p.get("expected_skp"), "Give the exact saved active SKP path")
        with desktop_lock():
            result["su"] = engine.check(s, sketchup(s, w, p["expected_skp"]), w, "su")
    return result


def batch(w, p):
    # Resume into a new directory. Never replay a desktop operation or an unknown mutation.
    jobs = p["jobs"]
    need(0 < len(jobs) <= 64, "1..64 jobs")
    previous = Path(p["resume_from"]).resolve() if p.get("resume_from") else None
    report = []
    for i, j in enumerate(jobs):
        action = j["action"]
        params = j["config"]
        need("source" in params, "batch jobs require an explicit source")
        need(
            action in ("sync", "visual") and "su" not in params.get("targets", []),
            "batch accepts only offline sync or visual jobs",
        )
        key = digest(
            [build_id(), action, params, sha(params.get("source", ROOT / "tea.json"))]
        )
        if previous and (previous / str(i) / "receipt.json").is_file():
            rec = load(previous / str(i) / "receipt.json")
            if rec["key"] == key and rec["files"] == fingerprints(previous / str(i)):
                shutil.copytree(previous / str(i), w / str(i))
                report.append(dict(index=i, status="reused"))
                continue
        try:
            d = w / str(i)
            run(action, params, d)
            atomic(d / "receipt.json", dict(key=key, files=fingerprints(d)))
            report.append(dict(index=i, status="built"))
        except Exception as exc:
            report.append(dict(index=i, status="failed", error=str(exc)))
    atomic(w / "batch.json", report)
    need(all(x["status"] != "failed" for x in report), "failed jobs, see batch.json")
    return dict(jobs=report)


def build_id():
    return digest(
        [
            sha(f)
            for f in sorted(
                [
                    *ROOT.glob("*.py"),
                    ROOT / "materials.json",
                    ROOT.parent / "spec.py",
                    ROOT.parent / "curve.py",
                ]
            )
        ]
    )


def fingerprints(d):
    paths = list(d.rglob("*"))
    need(not any(p.is_symlink() for p in paths), "symlinks cannot be reused")
    return {
        p.relative_to(d).as_posix(): sha(p)
        for p in paths
        if p.is_file() and p.name != "receipt.json"
    }


def run(action, p, output=None):
    from importlib.metadata import version

    need(action in ACTIONS, "unknown action")
    if action == "catalog":
        return dict(
            version=version("wish-architectural-cad"),
            actions=ACTIONS,
            counts=catalog.counts(),
            styles=list(catalog.styles),
            components=list(geom.CAT),
        )
    if action == "diagnose":
        d = inspect()
        return dict(d, ok=not d["missing_or_corrupt"])
    if action == "lookup":
        return catalog.lookup(p)
    if action == "plan":
        return engine.revise(None, p, True)
    if action == "verify":
        return orders.verify(p)
    need(output, "--output must be a new directory")
    w = Path(output).resolve()
    w.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    try:
        if action in ("visual", "sync"):
            s = engine.compiled(p.get("source", ROOT / "tea.json"))
            atomic(w / "scene.json", s)
            if action == "sync":
                r = sync(w, p, s)
            else:
                cfg = settings(s, p)
                atomic(w / "settings.json", cfg)
                worker(w, "render", w)
                r = load(w / "blender.json")
                need(r["audit"]["ok"] and r["views"], "render failed")
                for k in range(len(r["views"])):
                    with orders.Image.open(w / ("view_%02d.png" % (k + 1))) as im:
                        need(
                            im.width == cfg["width"]
                            and any(a != b for a, b in im.getextrema()),
                            "blank or undersized render",
                        )
                r.update(recipe=cfg["recipe"], style=cfg["style"], state="review")
            r.update(parts=len(s["parts"]), notes=s.get("notes", []))
            if action == "visual" and any(
                o["kind"] == "asset_proxy" for o in s["parts"]
            ):
                r["notes"].append(
                    "Blender substitutes parametric models for the three bundled SketchUp assets. Unrecognized furniture remains a volume."
                )
        elif action == "batch":
            r = batch(w, p)
        elif action == "revise":
            r = engine.revise(w, p, False)
        elif action == "native":
            r = engine.native(w, p)
        elif action == "assets":
            r = runblend(w, catalog.select(p), "library")
        elif action == "deliver":
            r = orders.deliver(w, p)
        elif action == "bench":
            r = orders.bench(w, p)
        r.update(seconds=round(time.monotonic() - start, 3), folder=str(w))
        atomic(w / "result.json", r)
        return r
    except Exception as e:
        atomic(w / "failed.json", dict(action=action, error=str(e)))
        raise


def resolve_config(p, base):
    """Resolve inputs beside their JSON file, independent of the MCP host cwd."""

    def path(v):
        return str((base / Path(v)).resolve())

    for k in (
        "source",
        "before",
        "after",
        "input",
        "reference",
        "expected_skp",
        "folder",
        "resume_from",
    ):
        if k in p and p[k]:
            p[k] = path(p[k])
    for k, v in p.get("files", {}).items():
        p["files"][k] = [path(i) for i in v] if isinstance(v, list) else path(v)
    for job in p.get("jobs", []):
        resolve_config(job["config"], base)
    for case in p.get("cases", []):
        case["file"] = path(case["file"])
    if p.get("drawings"):
        p["drawings"]["scene"] = path(p["drawings"]["scene"])
    if p.get("board"):
        p["board"]["images"] = [path(i) for i in p["board"]["images"]]


def invoke(
    action,
    config=None,
    output=None,
    source=None,
    style=None,
    quality=None,
    example=None,
):
    p = load(config) if config else {}
    need(isinstance(p, dict), "JSON object required")
    if config:
        resolve_config(p, Path(config).resolve().parent)
    for k, v in [("source", source), ("style", style), ("quality", quality)]:
        if v is not None:
            p[k] = str(v)
    if example:
        p["example"] = example
    if "source" in p and "example" in p:
        raise ValueError("Choose a source or an example")
    if action in ("visual", "sync", "batch", "revise", "plan", "native", "assets"):
        keys = dict(
            sync=["source", "targets", "expected_skp"],
            visual=[
                "example",
                "source",
                "views",
                "style",
                "quality",
                "width",
                "samples",
            ],
            batch=["jobs", "resume_from"],
            revise=["before", "after", "ids", "files"],
            plan=["before", "after", "ids", "files"],
            native=["input", "steps"],
            assets=["ids"],
        )
        need(
            not set(p) - set(keys[action]),
            "unknown fields " + str(sorted(set(p) - set(keys[action]))),
        )
    if action == "sync":
        need("source" in p, "sync requires a source")
    if action == "visual" and "source" not in p:
        need(p.get("example") == "tea", "Specify --source or --example tea")
    return {"ok": True, **run(action, p, output)}
