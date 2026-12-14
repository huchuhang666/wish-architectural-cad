"""Executed only by a fresh background Blender. All coordinates in Blender are metres."""

import sys, json, bpy
from pathlib import Path

mode, folder, src = sys.argv[sys.argv.index("--") + 1 :]
folder = Path(folder)


def write(name, d):
    (folder / name).write_text(
        json.dumps(d, ensure_ascii=False, default=str), encoding="utf8"
    )


def rgb(hexv):
    return tuple((int(hexv[i : i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)) + (1,)


if mode == "write":
    scene = json.loads(Path(src).read_text(encoding="utf8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = "MILLIMETERS"
    sc["archflow_schema"] = scene["schema"]
    mats = {}
    cols = {}
    for p in scene["parts"]:
        uid = p["id"]
        kind = p["kind"]
        mesh = bpy.data.meshes.new(uid)
        # Keep origins near each piece to make native rotation and re-use practical.
        origin = [min(v[i] for v in p["v"]) for i in range(3)]
        mesh.from_pydata(
            [tuple((a - b) * 0.001 for a, b in zip(v, origin)) for v in p["v"]],
            [],
            p["f"],
        )
        if mesh.validate():
            raise ValueError("Blender invalid mesh " + uid)
        mesh.update()
        o = bpy.data.objects.new(uid, mesh)
        o.location = [a / 1000 for a in origin]
        if kind not in cols:
            cols[kind] = bpy.data.collections.new("AF_" + kind)
            sc.collection.children.link(cols[kind])
        cols[kind].objects.link(o)
        o["af_id"] = uid
        o["af_kind"] = kind
        o["af_material"] = p["material"]
        o["af_props"] = json.dumps(p.get("props", {}), ensure_ascii=False)
        o["audit_role"] = "subject"
        key = p["material"]
        if key not in mats:
            mat = bpy.data.materials.new(key)
            mat.diffuse_color = rgb(p["color"])
            mat.use_nodes = True
            bs = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bs.inputs[0].default_value = mat.diffuse_color
            mats[key] = mat
        mesh.materials.append(mats[key])
    dest = folder / "model.blend"
    bpy.context.view_layer.update()
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True):
        raise RuntimeError("blend 保存失败")
else:
    dest = Path(src).resolve()
if "FINISHED" not in bpy.ops.wm.open_mainfile(
    filepath=str(dest), load_ui=False, use_scripts=False
):
    raise RuntimeError("blend 重开失败")
if Path(bpy.data.filepath).resolve() != dest.resolve():
    raise RuntimeError("路径不符")
if bpy.context.scene.get("archflow_schema") != "archflow.mesh/1":
    raise ValueError("仅接受带 P1 标识的 blend")
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
parts = []
for o in bpy.context.scene.objects:
    if o.type in ("LIGHT", "CAMERA"):
        continue
    if o.type != "MESH" or not o.get("af_id") or not o.visible_get():
        raise ValueError("未关联或隐藏的对象 " + o.name)
    ev = o.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        vs = [
            list(
                (ev.matrix_world @ v.co)
                * 1000
                * bpy.context.scene.unit_settings.scale_length
            )
            for v in mesh.vertices
        ]
        fs = [list(f.vertices) for f in mesh.loop_triangles]
        if ev.matrix_world.to_3x3().determinant() < 0:
            fs = [a[::-1] for a in fs]
        parts.append(
            dict(
                id=o["af_id"],
                kind=o["af_kind"],
                material=o["af_material"],
                props=json.loads(o["af_props"]),
                v=vs,
                f=fs,
            )
        )
    finally:
        ev.to_mesh_clear()
write("blender.read.json", parts)
write(
    "blender.status.json",
    dict(
        ok=True, parts=len(parts), blender=bpy.app.version_string, scope="mesh readback"
    ),
)
