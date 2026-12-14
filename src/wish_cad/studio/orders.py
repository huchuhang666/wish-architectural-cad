"""Staged, hash-bound design delivery. No automatic client release."""

import time, shutil, struct
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw, ImageOps

from .common import need, sha, atomic, load
from . import catalog


def inspect_file(f, m=0):
    p = Path(f)
    e = p.suffix.lower()
    need(p.is_file() and p.stat().st_size > 20, "missing or empty " + p.name)
    result = dict(bytes=p.stat().st_size, sha=sha(p))
    if e in [".jpg", ".jpeg", ".png", ".psd", ".tif", ".tiff"]:
        with Image.open(p) as im:
            im.load()
            need(min(im.size) >= m, "resolution " + p.name)
            result.update(size=im.size)
            if e == ".psd":
                result.update(layers=len(im.layers))
    elif e == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(p)
        need(not pdf.is_encrypted and len(pdf.pages) > 0, "invalid PDF")
        result.update(
            pages=len(pdf.pages),
            paper_mm=[
                [
                    round(float(z.mediabox.width) * 25.4 / 72),
                    round(float(z.mediabox.height) * 25.4 / 72),
                ]
                for z in pdf.pages
            ],
        )
    elif e == ".dxf":
        import ezdxf

        doc = ezdxf.readfile(p)
        need(not doc.audit().errors and len(doc.modelspace()) > 0, "DXF failed")
        result.update(entities=len(doc.modelspace()), units=doc.units)
    elif e in [".blend", ".skp", ".dwg"]:
        with p.open("rb") as fp:
            head = fp.read(96)
        need(
            {
                ".blend": head.startswith(
                    (b"BLENDER", b"\x28\xb5\x2f\xfd", b"\x1f\x8b")
                ),
                ".skp": b"SketchUp" in head.replace(b"\0", b""),
                ".dwg": head.startswith(b"AC10"),
            }[e],
            "native header " + p.name,
        )
        result.update(check="header and digest only")
    elif e == ".json":
        load(p)
    elif e in (".md", ".txt", ".csv"):
        p.read_text("utf-8-sig")
    else:
        raise ValueError("unsupported file " + e)
    return result


def psd(path, canvas, layers, dpi):
    # Uncompressed, 8-bit RGB layers and a merged composite.
    def u(x):
        return struct.pack(">I", x)

    def h(x):
        return struct.pack(">H", x)

    def chunk(b):
        return u(len(b)) + b

    def planes(im):
        return [ch.tobytes() for ch in im.split()]

    W, H = canvas.size
    data = []
    records = []
    for name, x, y, im in layers[::-1]:
        l, t = im.size
        key = name.encode("ascii")[:60]
        nm = bytes([len(key)]) + key
        nm += b"\0" * (-len(nm) % 4)
        records.append(
            u(y)
            + u(x)
            + u(y + t)
            + u(x + l)
            + h(3)
            + b"".join(h(i) + u(l * t + 2) for i in range(3))
            + b"8BIMnorm\xff\0\0\0"
            + chunk(u(0) + u(0) + nm)
        )
        data.extend([h(0) + v for v in planes(im)])
    info = h(len(records)) + b"".join(records + data)
    info += b"\0" * (len(info) % 2)
    with path.open("xb") as fp:
        res = b"8BIM" + h(1005) + h(0) + chunk((u(dpi * 65536) + h(1) + h(1)) * 2)
        fp.write(
            b"8BPS"
            + h(1)
            + bytes(6)
            + h(3)
            + u(H)
            + u(W)
            + h(8)
            + h(3)
            + u(0)
            + chunk(res)
            + chunk(chunk(info) + u(0))
            + h(0)
        )
        for v in planes(canvas):
            fp.write(v)


def textguard(items):
    seen = []
    for e in items:
        x, y, X, Y = e["rect"]
        need(x < X and y < Y, "invalid label")
        if e.get("kind") == "dimension":
            need(abs(e["measured_mm"] - e["label_mm"]) <= 0.5, "dimension mismatch")
        need(
            all(
                min(X, b) <= max(x, a) or min(Y, d) <= max(y, c) for a, c, b, d in seen
            ),
            "label overlap",
        )
        seen.append((x, y, X, Y))


def board(d, r):
    pre = catalog.data()[r["preset"]]
    sz = pre["size"]
    lay = pre["layout"]
    mw, mh = dict(A0=(1189, 841), A1=(841, 594), A2=(594, 420))[sz]
    dpi = r.get("dpi", 120)
    need(72 <= dpi <= 180, "dpi")
    W, H = [round(z * dpi / 25.4) for z in (mw, mh)]
    bg = "#F4F1E9"
    canvas = Image.new("RGB", (W, H), bg)
    pad = W // 34
    gap = W // 100
    layers = [("Paper", 0, 0, canvas.copy())]
    regions = []

    def add(name, x, y, im):
        need(x + im.width <= W and y + im.height <= H, "outside sheet")
        regions.append(dict(rect=(x, y, x + im.width, y + im.height)))
        layers.append((name, x, y, im))
        canvas.paste(im, (x, y))

    def line(text, x, y, s, n, limit, bold=False):
        from ..cad.fonts import selected_font

        font = ImageFont.truetype(str(selected_font()), s)
        from fontTools.ttLib import TTFont

        with TTFont(font.path, fontNumber=0) as face:
            chars = face.getBestCmap()
        need(all(ord(k) in chars or k == " " for k in text), "missing glyph")
        l, t, u, v = font.getbbox(text)
        need(u - l <= limit and u > l, "text overflow")
        im = Image.new("RGB", (u - l + 1, v - t + 1), bg)
        ImageDraw.Draw(im).text(
            (-l, -t), text, font=font, fill="#233C37" if bold else "#985832"
        )
        add(n, x, y, im)

    line(r["title"], pad, pad, W // 42, "Title", W * 0.68, True)
    line(r.get("index", "01 / " + sz), int(W * 0.78), pad, W // 85, "Index", W * 0.18)
    y = int(H * 0.145)
    a = W - 2 * pad
    b = H - y - pad * 2
    frames = {
        "hero": [(0, 0, 1, 1)],
        "pair": [(0, 0, 0.5, 1), (0.5, 0, 0.5, 1)],
        "triptych": [(0, 0, 0.66, 1), (0.66, 0, 0.34, 0.5), (0.66, 0.5, 0.34, 0.5)],
        "grid": [(i % 2 / 2, i // 2 / 2, 0.5, 0.5) for i in range(4)],
        "folio": [(0, 0, 1, 0.66)] + [(i / 3, 0.66, 1 / 3, 0.34) for i in range(3)],
    }[lay]
    need(len(r["images"]) == len(frames), "wrong frame count")
    for i, (src, (x, z, l, t)) in enumerate(zip(r["images"], frames)):
        with Image.open(src) as im:
            size = (int(a * l) - gap, int(b * t) - gap)
            fit = ImageOps.fit if r.get("crop", False) else ImageOps.contain
            tile = fit(im.convert("RGB"), size, Image.Resampling.LANCZOS)
            add(
                "View-%02d" % i,
                pad + int(a * x) + (size[0] - tile.width) // 2,
                y + int(b * z) + (size[1] - tile.height) // 2,
                tile,
            )
    line(r["caption"], pad, H - pad * 2, W // 93, "Caption", W * 0.9)
    textguard(regions)
    canvas.save(d / "board.jpg", quality=94, dpi=(dpi, dpi))
    canvas.save(d / "board.pdf", resolution=float(dpi), quality=95)
    if r.get("psd"):
        psd(d / "board.psd", canvas, layers, dpi)
        need(inspect_file(d / "board.psd")["layers"] == len(layers), "layer count")
    return dict(paper_mm=[mw, mh], layout=lay, dpi=dpi, layers=len(layers))


def deliver(w, p):
    d = w / "package"
    d.mkdir()
    if p.get("drawings"):
        from .drawings import generate

        dw = w / "projections"
        dw.mkdir()
        derived = generate(dw, p["drawings"])
        need(not set(derived) & set(p["files"]), "duplicate drawing roles")
        p = dict(p, files={**p["files"], **derived})
    required = p["required"]
    need(required and set(required) <= set(p["files"]), "missing role")
    need(p["project"].strip() and p["revision"].strip(), "project/revision missing")
    textguard(p.get("labels", []))
    roles = {}
    files = {}
    for role, paths in p["files"].items():
        need(isinstance(paths, list) and len(paths), "missing " + role)
        roles[role] = []
        for f in paths:
            src = Path(f).resolve()
            need(not src.is_relative_to(d.resolve()), "recursive package")
            info = inspect_file(src, p.get("min_pixels", 0) if role == "renders" else 0)
            dest = d / src.name
            need(
                not dest.exists()
                and src.name.lower()
                not in ["board.pdf", "board.psd", "board.jpg", "manifest.json"],
                "file name conflict",
            )
            if role in ("blend", "skp", "dwg", "psd"):
                need(src.suffix.lower() == "." + role, "wrong source type")
            if role == "renders":
                need("size" in info, "expected rendered image")
            shutil.copy2(src, dest)
            need(sha(dest) == info["sha"], "copy error")
            roles[role].append(src.name)
            files[src.name] = info
    b = board(d, p["board"]) if p.get("board") else None
    if b:
        for f in d.glob("board.*"):
            files[f.name] = inspect_file(f)
    report = dict(
        project=p["project"],
        revision=p["revision"],
        required=required,
        roles=roles,
        files=files,
        board=b,
        state="review",
        native_review="open originals separately and verify geometry",
        labels=len(p.get("labels", [])),
    )
    atomic(d / "manifest.json", report)
    return verify(dict(folder=str(d), key=sha(d / "manifest.json")))


def verify(p):
    d = Path(p["folder"])
    m = d / "manifest.json"
    need(p["key"] == sha(m), "manifest was changed")
    r = load(m)
    need(
        set(r["files"]) | {"manifest.json"} == {f.name for f in d.iterdir()},
        "inventory mismatch",
    )
    for k, i in r["files"].items():
        need(sha(d / k) == i["sha"], "hash mismatch " + k)
    return dict(
        files=len(r["files"]),
        key=p["key"],
        package=str(d),
        state="review",
        verified=True,
    )


def bench(w, p):
    cases = p["cases"]
    need(
        cases and len(set(c["project"] for c in cases)) == len(cases),
        "unique projects required",
    )
    rows = []
    blocked = []
    for i, c in enumerate(cases):
        path = Path(c["file"])
        first = None
        rec = {}
        d = w / str(i)
        d.mkdir()
        for action in ("open", "package", "verify"):
            start = time.perf_counter()
            row = dict(project=c["project"], action=action, attempt=1)
            try:
                if action == "open":
                    first = inspect_file(path)["sha"]
                if action == "package":
                    rec = deliver(
                        d,
                        dict(
                            project=c["project"],
                            revision="QA",
                            required=["sample"],
                            files=dict(sample=[str(path)]),
                        ),
                    )
                if action == "verify":
                    need(
                        (d / "package/manifest.json").is_file()
                        and Path(rec["package"]) == d / "package",
                        "missing package",
                    )
                    verify(dict(folder=rec["package"], key=rec["key"]))
                    need(sha(path) == first, "source changed")
                row["pass"] = True
            except Exception as e:
                row.update(error=str(e), **{"pass": False})
            row["seconds"] = round(time.perf_counter() - start, 4)
            rows.append(row)
        if "key" in locals().get("rec", {}) and Path(rec["package"]) == d / "package":
            probe = d / "package" / path.name
            with probe.open("ab") as f:
                f.write(b"P4-TEST")
            try:
                verify(dict(folder=rec["package"], key=rec["key"]))
            except ValueError:
                blocked.append(c["project"])
            finally:
                shutil.copyfile(path, probe)
            verify(dict(folder=rec["package"], key=rec["key"]))
    atomic(w / "runs.json", rows)
    seconds = sum(r["seconds"] for r in rows)
    rate = p.get("machine_per_hour")
    manual = p.get("human_per_hour")
    need(
        not p.get("human_minutes", 0) or manual is not None,
        "human hourly rate required",
    )
    cost = (
        None
        if rate is None
        else round(
            seconds * rate / 3600
            + p.get("other", 0)
            + p.get("human_minutes", 0) * (manual or 0) / 60,
            4,
        )
    )
    return dict(
        projects=len(cases),
        tasks=len(rows),
        passed=sum(r["pass"] for r in rows),
        tampering_blocked=len(blocked),
        run_seconds=seconds,
        estimated_cost=cost,
        scope="one historical artifact per project, no redesign or full build",
    )
