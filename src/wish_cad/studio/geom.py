"""ArchFlow shared geometry. World XYZ, mm, Z up. Native outputs never replace a source."""

from __future__ import annotations
import json, hashlib, math, re, itertools
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import numpy as np
import manifold3d as mf
from shapely.geometry import Polygon
from .. import spec, curve

M = mf.Manifold
SCHEMA = "archflow.mesh/1"


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    ).hexdigest()


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def dump(p, d):
    Path(p).write_text(
        json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
        encoding="utf8",
    )


def box(x, y, z, w, d, h):
    if not min(w, d, h) > 0:
        raise ValueError("方体尺寸必须为正")
    return M.cube((w, d, h)).translate((x, y, z))


def prism(poly, z, h):
    if not Polygon(poly).is_valid or h <= 0:
        raise ValueError("无效多边形或拉伸高度")
    return (
        mf.CrossSection([poly if curve._area(poly) > 0 else poly[::-1]])
        .extrude(h)
        .translate((0, 0, z))
    )


def join(items):
    return M.batch_boolean(list(items), mf.OpType.Add)


def rawmesh(v, f):
    return M(
        mf.Mesh64(
            np.ascontiguousarray(v, np.float64), np.ascontiguousarray(f, np.uint64)
        )
    )


def solid(p):
    return rawmesh(p["v"], p["f"])


def check(m, uid):
    if m.status() != mf.Error.NoError or m.is_empty() or m.volume() <= 0.001:
        raise ValueError(f"{uid} 实体无效或为空 {m.status()}")
    return m


def part(uid, kind, m, mat, **props):
    check(m, uid)
    data = m.to_mesh64()
    return dict(
        id=uid,
        kind=kind,
        material=mat,
        v=data.vert_properties[:, :3].tolist(),
        f=data.tri_verts.tolist(),
        props=props,
    )


def validate(scene, clashes=True):
    if (
        scene.get("schema") != SCHEMA
        or scene.get("unit") != "mm"
        or scene.get("up") != "Z"
    ):
        raise ValueError("只接受 archflow.mesh/1 毫米 Z 向上数据")
    shapes = {}
    if not scene["parts"]:
        raise ValueError("没有构件")
    for p in scene["parts"]:
        uid = p["id"]
        if not re.fullmatch(r"[\w.-]{1,100}", uid) or uid in shapes:
            raise ValueError("非法或重复 ID " + uid)
        if not re.fullmatch(r"[A-Za-z0-9_]{1,40}", p["kind"]):
            raise ValueError("非法类别")
        v = np.asarray(p["v"], float)
        f = np.asarray(p["f"])
        if (
            v.ndim != 2
            or v.shape[1] != 3
            or not np.isfinite(v).all()
            or np.abs(v).max() > 1e7
            or f.ndim != 2
            or f.shape[1] != 3
            or f.dtype.kind not in "iu"
            or f.min() < 0
            or f.max() >= len(v)
        ):
            raise ValueError("坐标或索引异常 " + uid)
        shapes[uid] = check(solid(p), uid)
    if clashes:
        hits = []
        bounds = {k: m.bounding_box() for k, m in shapes.items()}
        for a, b in itertools.combinations(shapes, 2):
            x, y = bounds[a], bounds[b]
            if all(min(x[i + 3], y[i + 3]) - max(x[i], y[i]) > 0.05 for i in range(3)):
                vol = (shapes[a] ^ shapes[b]).volume()
                if vol > 1:
                    hits.append((a, b, round(vol, 2)))
        if hits:
            raise ValueError(f"构件体积重叠 mm³ {hits[:10]}")
    return shapes


def scene_of(name, parts, **info):
    return dict(schema=SCHEMA, unit="mm", up="Z", name=name, parts=parts, **info)


# Local origins: lower-left-bottom for rectangular pieces, centre of base for round columns.
CAT = {
    "box": dict(w=1000, d=500, h=750),
    "column": dict(w=350, d=350, h=3300),
    "round_column": dict(radius=180, h=3300, segments=32),
    "beam": dict(w=4000, d=240, h=400),
    "slab": dict(w=6000, d=3500, h=180),
    "canopy": dict(w=3200, d=1500, h=150),
    "wall": dict(w=4200, d=200, h=3200, holes=[]),
    "window": dict(w=1600, d=90, h=1500, frame=60, lights=2),
    "door": dict(w=1000, d=100, h=2200, frame=50),
    "stair": dict(w=1500, tread=300, rise=150, count=5),
    "ramp": dict(w=1400, length=3600, rise=300),
    "screen": dict(w=3000, d=110, h=2700, count=16, bar=50),
    "railing": dict(w=3200, d=50, h=1100, count=9, bar=45),
    "bench": dict(w=1600, d=480, h=450, board=55),
    "gable": dict(w=5000, d=3200, rise=800, t=180),
    "pergola": dict(w=4400, d=3200, h=3000, post=170, count=8, bar=90),
}


def piece(kind, params):
    if kind not in CAT:
        raise ValueError("未知构件 " + kind)
    if set(params) - CAT[kind].keys():
        raise ValueError(f"{kind} 未知参数 {set(params) - CAT[kind].keys()}")
    a = {**CAT[kind], **params}
    for k, x in a.items():
        if k == "holes":
            continue
        if (
            not isinstance(x, (float, int))
            or not 0 < x <= 100000
            or (k in ("lights", "segments", "count") and (int(x) != x or x > 256))
        ):
            raise ValueError(f"{kind}.{k} 不合法")
        if k in ("lights", "segments", "count"):
            a[k] = int(x)
    w, d, h = (a.get(k) for k in ("w", "d", "h"))
    n = a.get("count")
    b = a.get("bar")
    if kind == "box":
        return box(0, 0, 0, w, d, h)
    if kind == "round_column":
        if a["segments"] < 6:
            raise ValueError("圆柱分段不足")
        return M.cylinder(h, a["radius"], quality=a["segments"])
    if kind == "wall":
        m = box(0, 0, 0, w, d, h)
        for x, z, width, height in a["holes"]:
            if x <= 0 or z < 0 or x + width >= w or z + height >= h:
                raise ValueError("洞口越界")
            cutter = box(x, -1, z, width, d + 2, height)
            if abs((m ^ cutter).volume() - width * d * height) > 0.1:
                raise ValueError("洞口重叠")
            m = m - cutter
        return m
    if kind in ("window", "door"):
        t = a["frame"]
        if t * 2 >= min(w, h):
            raise ValueError("框宽越界")
        base = t if kind == "window" else 0
        m = box(0, 0, 0, w, d, h) - box(t, -1, base, w - 2 * t, d + 2, h - t - base)
        if kind == "window":
            if (a["lights"] + 1) * t >= w:
                raise ValueError("窗格过密")
            for i in range(1, a["lights"]):
                m = m + box(i * w / a["lights"] - t / 2, 0, t, t, d, h - 2 * t)
        return m
    if kind == "stair":
        return join(
            box(0, i * a["tread"], 0, w, a["tread"], (i + 1) * a["rise"])
            for i in range(n)
        )
    if kind == "ramp":
        # Local +Y is uphill, local X spans the width.
        return prism(
            [(0, 0), (a["length"], 0), (a["length"], a["rise"])], 0, w
        ).transform([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]])
    if kind == "gable":
        r = a["rise"]
        t = a["t"]
        profile = [(0, 0), (d / 2, r), (d, 0), (d, t), (d / 2, r + t), (0, t)]
        return prism(profile, 0, w).transform(
            [[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]]
        )
    if kind in ("screen", "railing"):
        if n < 2 or n * b >= w:
            raise ValueError("竖杆间距无效")
        return join(
            [box((w - b) * i / (n - 1), 0, 0, b, d, h - b) for i in range(n)]
            + [box(0, 0, h - b, w, d, b)]
        )
    if kind == "bench":
        t = a["board"]
        return join(
            [box(x, 0, 0, t, d, h - t) for x in (0, w - t)]
            + [box(0, 0, h - t, w, d, t)]
        )
    if kind == "pergola":
        t = a["post"]
        if min(w, d) <= 2 * t or n < 2 or n * b >= d:
            raise ValueError("廊架尺寸无效")
        return join(
            [box(x, y, 0, t, t, h - 2 * b) for x in (0, w - t) for y in (0, d - t)]
            + [box(x, 0, h - 2 * b, t, d, b) for x in (0, w - t)]
            + [box(0, (d - b) * i / (n - 1), h - b, w, b, b) for i in range(n)]
        )
    return box(0, 0, 0, w, d, h)


def modules(items):
    for a in items:
        if set(a) - {"id", "kind", "params", "at", "rotation", "material", "repeat"}:
            raise ValueError("构件含未知字段 " + a["id"])
        kind = a["kind"]
        params = a.get("params", {})
        m = piece(kind, params)
        rep = a.get("repeat", {})
        n = rep.get("count", 1)
        if not isinstance(n, int) or not 1 <= n <= 200:
            raise ValueError("重复次数范围 1..200")
        for i in range(n):
            uid = a["id"] + (f".{i + 1:03d}" if n > 1 else "")
            at = np.array(a.get("at", [0, 0, 0]), float) + i * np.array(
                rep.get("step", [0, 0, 0]), float
            )
            if at.shape != (3,) or not np.isfinite(at).all():
                raise ValueError("需要 XYZ 插入点")
            yield part(
                uid,
                kind,
                m.rotate((0, 0, a.get("rotation", 0))).translate(at),
                a.get("material", "concrete"),
                params={**CAT[kind], **params},
                origin=at.tolist(),
            )


def demo():
    return dict(
        name="Gallery",
        components=[
            dict(id="BASE", kind="slab", at=[0, 0, -180], params=dict(w=8000, d=5500)),
            dict(
                id="W01",
                kind="wall",
                at=[0, 0, 0],
                params=dict(
                    w=8000, holes=[[1100, 0, 1000, 2200], [3800, 750, 1600, 1500]]
                ),
            ),
            dict(id="D01", kind="door", at=[1100, 50, 0], material="wood"),
            dict(id="C01", kind="window", at=[3800, 55, 750], material="metal"),
            dict(
                id="Z",
                kind="column",
                at=[300, 4750, 0],
                params=dict(h=3200),
                repeat=dict(count=3, step=[3500, 0, 0]),
            ),
            dict(
                id="TOP",
                kind="canopy",
                at=[-450, -500, 3200],
                params=dict(w=8900, d=6200, h=200),
            ),
            dict(
                id="S", kind="screen", at=[7800, 700, 0], material="wood", rotation=90
            ),
            dict(id="B", kind="bench", at=[2500, 2600, 0], material="wood"),
            dict(id="R", kind="ramp", at=[900, -3600, -300]),
        ],
    )


def roof_volumes(r):
    base = r["base_z"]
    t = r["thickness"]
    poly = r["footprint"]
    kind = r["kind"]
    s = r["surface"] or {}
    if kind == "flat":
        return prism(poly, base, t), None
    if kind in curve.SURFACE_KINDS:
        f, _ = curve.height_fn(
            kind,
            poly,
            r["rise"],
            s.get("axis"),
            s.get("wavelength"),
            s.get("phase", 0),
            s.get("shape"),
            s.get("heights"),
        )
    else:
        x, y, X, Y = Polygon(poly).bounds

        def f(u, v):
            a, b = (u - x) / (X - x), (v - y) / (Y - y)
            if X - x > Y - y:
                a, b = b, a
            return r["rise"] * (
                a
                if kind == "shed"
                else min(2 * a, 2 - 2 * a, 2 * b, 2 - 2 * b)
                if kind == "hip"
                else min(2 * a, 2 - 2 * a)
            )

    # Use precisely the underside triangles of the roof as the wall clipping surface.
    cell = s.get("cell") or max(300, max(np.ptp(poly, axis=0)) / 32)
    if cell < 30 or Polygon(poly).area / cell**2 > 80000:
        raise ValueError("屋面网格过密")
    data = curve.surface_mesh(poly, f, base, t, cell)
    if abs(data["area_ratio"] - 1) > 0.005:
        raise ValueError("屋面不完整")
    pts = data["points"]
    idx = data["tris"]
    roof = check(rawmesh(pts, idx), "屋面")
    n = len(pts) // 2
    under = [(a, b, base - 100000) for a, b, c in pts[:n]] + pts[:n]
    return roof, check(rawmesh(under, idx), "屋面下部")


def _ramp(sl):
    lo = sl["top_z"] - sl["thickness"]
    hi = sl["top_z"]
    poly = sl["polygon"]
    if math.dist(poly[0], sl["slope_from"]) > math.dist(poly[1], sl["slope_from"]):
        poly = poly[2:] + poly[:2]
    pts = [(*p, lo) for p in poly] + [(*poly[i], hi) for i in (1, 2)]
    return pts, [
        (0, 2, 1),
        (0, 3, 2),
        (0, 1, 4),
        (3, 5, 2),
        (1, 2, 5),
        (1, 5, 4),
        (0, 4, 5),
        (0, 5, 3),
    ]


def wish_scene(raw):
    m = spec.load(raw)
    from ..cli import validate_release_spec

    validate_release_spec(m)
    parts = []
    notes = list(m.warnings)
    for p in m.slabs:
        if p.get("role") == "ramp":
            shape = rawmesh(*_ramp(p))
        else:
            shape = prism(p["polygon"], p["top_z"] - p["thickness"], p["thickness"])
        parts.append(part(p["id"], p.get("role", "slab"), shape, p["material"]))
    occupied = []
    for c in m.columns:
        if c["shape"] == "round":
            o = M.cylinder(c["height"], c["dia"] / 2, circular_segments=48)
        else:
            w, d = c["size"]
            o = box(-w / 2, -d / 2, 0, w, d, c["height"]).rotate((0, 0, c["rotation"]))
        o = o.translate((*c["at"], c["base_z"]))
        occupied.append(o)
        parts.append(part(c["id"], "column", o, c["material"], level=c["level"]))
    clip = None
    if m.roof:
        roof, clip = roof_volumes(m.roof)
        parts.append(
            part(m.roof["id"], "roof", roof, m.roof["material"], profile=m.roof["kind"])
        )
    for s in m.segments:
        ux, uy = s.unit
        L = s.length + s.ext_start + s.ext_end
        d = s.thickness
        mat = [
            [ux, -uy, 0, s.built_a[0]],
            [uy, ux, 0, s.built_a[1]],
            [0, 0, 1, s.base_z],
        ]
        extend = (
            clip is not None
            and s.exterior
            and abs(s.height + s.base_z - m.roof["base_z"]) < 0.1
            and raw["roof"].get("fill_walls", True)
        )
        height = roof.bounding_box()[5] - s.base_z if extend else s.height
        wall = box(0, -d / 2, 0, L, d, height)
        for o in (op for op in m.openings if op.wall == s.id):
            left = o.at + s.ext_start
            wall = wall - box(left, -d / 2 - 5, o.sill, o.width, d + 10, o.height)
            if o.kind in ("door", "window") and o.frame:
                t = min(50, o.width * 0.13, o.height * 0.13)
                frame = piece(
                    o.kind, dict(w=o.width, h=o.height, d=min(d, 80), frame=t)
                )
                frame = frame.translate((left, -min(d, 80) / 2, o.sill)).transform(mat)
                parts.append(
                    part(
                        o.id,
                        o.kind,
                        frame,
                        "metal",
                        wall=s.id,
                        width=o.width,
                        height=o.height,
                        sill=o.sill,
                    )
                )
        wall = wall.transform(mat)
        if extend:
            wall = wall ^ clip
        # Give columns and earlier walls priority at corner joints.
        wall = M.batch_boolean([wall] + occupied, mf.OpType.Subtract).simplify(0.005)
        occupied.append(wall)
        parts.append(
            part(
                s.id,
                "wall" if s.kind != "curtain" else "curtain",
                wall,
                s.material,
                level=s.level,
            )
        )
    for b in m.boxes:
        o = prism(b.footprint(), b.at[2], b.size[2])
        parts.append(
            part(
                b.id,
                "asset_proxy" if b.asset else "box",
                o,
                b.material,
                asset=b.asset,
                dimensions=list(b.size),
                rotation=b.rotation,
            )
        )
    if any(b.asset for b in m.boxes):
        notes.append("外部家具用实际尺寸占位体，保留素材 ID，未交换贴图或精细网格")
    if m.stairs:
        notes.append(
            "Stair annotations are 2D only. Use a stair component for a solid."
        )
    return parts, notes


def compile_scene(raw):
    if raw.get("schema") == SCHEMA:
        validate(raw)
        return raw
    if raw.get("unit", "mm") != "mm" or raw.get("up", "Z") != "Z":
        raise ValueError("输入必须为毫米、Z 朝上")
    parts, notes = [], []
    if any(k in raw for k in ("outline", "walls", "boxes", "slabs", "levels", "roof")):
        parts, notes = wish_scene(raw)
    elif set(raw) - {"components", "name", "unit", "up", "section_x", "plan_z"}:
        raise ValueError("未识别的规格，请提供 Wish 规格或 components")
    parts.extend(modules(raw.get("components", [])))
    scene = scene_of(
        raw.get("name", "ArchFlow"),
        parts,
        source_hash=digest(raw),
        notes=notes,
        plan_z=raw.get("plan_z", 1200),
        section_x=raw.get("section_x"),
    )
    validate(scene)
    return scene
