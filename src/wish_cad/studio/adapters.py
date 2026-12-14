"""Native adapters. Read actual world-space triangles back after serialization."""

from .geom import validate, np, hashlib, re
import ezdxf


def token(uid):
    return "AF_" + hashlib.sha256(uid.encode()).hexdigest()[:20].upper()


def colors(scene):
    for p in scene["parts"]:
        k = p["material"].lower()
        tint = next(
            (
                c
                for name, c in [
                    ("wood", "#AE7547"),
                    ("metal", "#364D59"),
                    ("brick", "#B36148"),
                    ("glass", "#719DA6"),
                    ("floor", "#CEB492"),
                    ("asset", "#A4907F"),
                    ("roof", "#495D60"),
                    ("plaster", "#EBE5D7"),
                    ("travertine", "#D8CEB4"),
                ]
                if name in k
            ),
            None,
        )
        p["color"] = k if re.fullmatch("#[0-9a-f]{6}", k) else tint or "#B4B5AB"
    return scene


def mesh_faces(faces):
    ids = {}
    tris = []
    for tri in faces:
        if len(tri) != 3:
            raise ValueError("只接受三角面")
        row = []
        for p in tri:
            key = tuple(round(float(q), 6) for q in p)
            row.append(ids.setdefault(key, len(ids)))
        tris.append(row)
    return list(ids), tris


def write_cad(scene, out, dwg):
    doc = ezdxf.new("R2018", setup=False, units=4)
    doc.appids.add("ARCHFLOW")
    for p in scene["parts"]:
        name = token(p["id"])
        layer = "A-" + p["kind"].upper()
        if layer not in doc.layers:
            doc.layers.add(layer, color=7)
        blk = doc.blocks.new(name=name)
        # Local origin means the block can be moved or rotated about its own corner.
        base = np.min(p["v"], axis=0)
        vs = np.asarray(p["v"]) - base
        for tri in p["f"]:
            blk.add_3dface(vs[tri], dxfattribs={"layer": "0", "color": 0})
        ref = doc.modelspace().add_blockref(
            name,
            base,
            dxfattribs={"layer": layer, "true_color": int(p["color"][1:], 16)},
        )
        ref.set_xdata(
            "ARCHFLOW", [(1000, p["id"]), (1000, p["kind"]), (1000, p["material"])]
        )
    doc.set_modelspace_vport(
        height=max(
            1000,
            np.ptp(np.vstack([p["v"] for p in scene["parts"]]), axis=0).max() * 1.5,
        ),
        center=(
            (
                np.max(np.vstack([p["v"] for p in scene["parts"]]), axis=0)
                + np.min(np.vstack([p["v"] for p in scene["parts"]]), axis=0)
            )
            / 2
        )[:2],
    )
    dx = out / "model.dxf"
    doc.saveas(dx)
    if dwg:
        raise ValueError("Use DXF for portable exchange")
    return read_cad(dx, out)


def read_cad(src, out):
    doc = ezdxf.readfile(src)
    if doc.units != 4:
        raise ValueError("CAD 图纸需为毫米")
    audit = doc.audit()
    if audit.errors:
        raise ValueError("DXF 实体审计不通过")
    parts = []
    for e in doc.modelspace():
        if e.dxftype() != "INSERT" or not e.has_xdata("ARCHFLOW") or e.mcount > 1:
            raise ValueError("存在非关联 CAD 对象，请使用 P1 三维块文件")
        uid, kind, mat = [v.value for v in e.get_xdata("ARCHFLOW")]
        if token(uid) != e.dxf.name:
            raise ValueError("CAD ID 与构件不符 " + uid)
        layer = doc.layers.get(e.dxf.layer)
        if e.dxf.invisible or layer.is_off() or layer.is_frozen():
            raise ValueError("CAD 构件被隐藏 " + uid)
        tr = e.matrix44()
        faces = []
        for ent in e.block():
            if ent.dxftype() != "3DFACE" or not ent.dxf.vtx2.isclose(ent.dxf.vtx3):
                raise ValueError("块中存在非三角面 " + uid)
            faces.append(
                [
                    list(tr.transform(v))
                    for v in (ent.dxf.vtx0, ent.dxf.vtx1, ent.dxf.vtx2)
                ]
            )
        if tr.determinant() < 0:
            faces = [a[::-1] for a in faces]
        v, f = mesh_faces(faces)
        parts.append(dict(id=uid, kind=kind, material=mat, v=v, f=f))
    return parts


def write_cuts(scene, out):
    shapes = validate(scene, False)
    vs = np.vstack([p["v"] for p in scene["parts"]])
    x = scene.get("section_x")
    if x is None:
        x = float((np.max(vs[:, 0]) + np.min(vs[:, 0])) / 2)
    profiles = {}
    for name, coord in [("plan", scene.get("plan_z", 1200)), ("section", x)]:
        doc = ezdxf.new("R2018", units=4)
        doc.appids.add("ARCHFLOW")
        expect = {}
        for p in scene["parts"]:
            uid = p["id"]
            m = shapes[uid]
            if name == "section":
                m = m.transform([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, 0]])
            layer = "A-CUT-" + p["kind"].upper()
            if layer not in doc.layers:
                doc.layers.add(layer, color=7)
            for ring in m.slice(coord).to_polygons():
                if len(ring) < 3:
                    continue
                e = doc.modelspace().add_lwpolyline(
                    ring, close=True, dxfattribs={"layer": layer}
                )
                e.set_xdata("ARCHFLOW", [(1000, uid), (1040, float(coord))])
                expect.setdefault(uid, []).append(np.array(ring).tolist())
        if not expect:
            profiles[name] = dict(axis_mm=coord, skipped="剖切平面没有穿过任何构件")
            continue
        path = out / (name + ".dxf")
        doc.saveas(path)
        test = ezdxf.readfile(path)
        found = {}
        for e in test.modelspace():
            uid = e.get_xdata("ARCHFLOW")[0].value
            found.setdefault(uid, []).append(e.get_points("xy"))
        if set(found) != set(expect) or any(
            len(found[u]) != len(expect[u])
            or any(
                not np.allclose(r, t, atol=1e-5, rtol=0)
                for r, t in zip(found[u], expect[u])
            )
            for u in expect
        ):
            raise ValueError(name + " 切片回读不符")
        profiles[name] = dict(axis_mm=coord, objects=len(found))
    return profiles
