"""Blender offline patch worker. No script execution in imported files."""

from pathlib import Path
import bpy as b, json, hashlib, sys, array, math
from mathutils import Vector

W = Path(sys.argv[-1])
j = json.loads((W / "plan.json").read_text("utf8"))


def need(x, m):
    if not x:
        raise ValueError(m)


def reopen(f):
    b.ops.wm.open_mainfile(filepath=str(f), load_ui=True, use_scripts=False)
    b.context.view_layer.update()


def sig(o):
    d = o.data
    h = hashlib.sha256()
    if o.type == "MESH":
        for col, k, ty, n in [
            (d.vertices, "co", "f", 3),
            (d.loops, "vertex_index", "i", 1),
            (d.polygons, "material_index", "i", 1),
        ]:
            t = array.array(ty, [0]) * (len(col) * n)
            col.foreach_get(k, t)
            h.update(t)
        for uv in d.uv_layers:
            t = array.array("f", [0]) * (len(d.loops) * 2)
            uv.data.foreach_get("uv", t)
            h.update(t)
    elif o.type == "CAMERA":
        h.update(str((d.lens, d.shift_x, d.shift_y, d.clip_start, d.clip_end)).encode())
    elif o.type == "LIGHT":
        h.update(str((d.energy, tuple(d.color))).encode())
    h.update(
        str(
            (
                tuple(round(v, 6) for r in o.matrix_world for v in r),
                o.hide_render,
                [s.material.name if s.material else None for s in o.material_slots],
                [(m.name, m.type) for m in o.modifiers],
            )
        ).encode()
    )
    return h.hexdigest()


def snap():
    return {o.name: sig(o) for o in b.context.scene.objects}


def shaders():
    def value(s):
        v = getattr(s, "default_value", None)
        if isinstance(v, (int, str, float, bool)) or v == None:
            return v
        if hasattr(v, "name"):
            return v.name
        return list(v)

    return {
        m.name: hashlib.sha256(
            repr(
                sorted(
                    [
                        (
                            n.name,
                            n.type,
                            getattr(getattr(n, "image", None), "name", None),
                            [value(s) for s in n.inputs],
                            [
                                (l.from_node.name, l.to_node.name, l.to_socket.name)
                                for s in n.inputs
                                for l in s.links
                            ],
                        )
                        for n in m.node_tree.nodes
                    ]
                )
            ).encode()
        ).hexdigest()
        for m in b.data.materials
        if m.node_tree and m.users
    }


reopen(j["input"])
b.context.preferences.filepaths.save_version = 0
history = []
for no, job in enumerate(j["steps"]):
    sc = b.context.scene
    scene = sc.objects
    pre = snap()
    materials = shaders()
    target = set()
    for row in job:
        uid = row["id"]
        candidates = [
            x for x in scene if (x.get("studio_id") or x.get("af_id") or x.name) == uid
        ]
        need(len(candidates) == 1, "ambiguous / missing ID " + uid)
        o = candidates[0]
        target.add(o.name)
        need(
            not o.library and not o.constraints and not o.animation_data,
            "linked, constrained or animated object",
        )
        if row["action"] == "light":
            need(
                o.type == "LIGHT"
                and o.data.users == 1
                and not o.data.animation_data
                and 0 <= row["watts"] <= 100000,
                "unsafe light change",
            )
            o.data.energy = row["watts"]
        elif row["action"] == "translate":
            need(
                o.type == "MESH"
                and len(row["mm"]) == 3
                and all(math.isfinite(x) for x in row["mm"]),
                "invalid translation",
            )
            mat = o.matrix_world.copy()
            mat.translation += Vector(row["mm"]) * (
                0.001 / sc.unit_settings.scale_length
            )
            o.matrix_world = mat
        elif row["action"] == "affine":
            need(
                o.type == "MESH"
                and o.data.users == 1
                and not o.data.shape_keys
                and (
                    not o.modifiers
                    or (
                        sc.get("AF_profile")
                        and all(m.type == "BEVEL" for m in o.modifiers)
                    )
                ),
                "edited modifier stack or shared mesh",
            )
            if sc.get("AF_profile"):
                need(
                    sc.get("AF_source") == j["before"]
                    and uid in ("T2_V1", "T2_V2")
                    and j.get("tea_profile"),
                    "non-matching visual source",
                )
                dz = (row["new"][1][2] - row["old"][1][2]) * 0.001
                # Rigid top and apron, extend only the upper leg vertices. World space metres.
                top = row["old"][1][2] * 0.001
                need(
                    abs(max((o.matrix_world @ v.co).z for v in o.data.vertices) - top)
                    < 0.00001,
                    "manually modified table",
                )
                for v in o.data.vertices:
                    if (o.matrix_world @ v.co).z > top - 0.25:
                        v.co.z += dz
                x = sum(a[0] for a in row["old"]) / 2000
                service = [
                    a
                    for a in scene
                    if a.name.startswith("Tea service")
                    and abs(
                        (
                            a.matrix_world
                            @ (sum([Vector(t) for t in a.bound_box], Vector()) / 8)
                        ).x
                        - x
                    )
                    < 0.87
                ]
                need(len(service) == 1, "tea service ambiguity")
                service[0].location.z += dz
                target.add(service[0].name)
            else:
                need(sc.get("archflow_schema") == "archflow.mesh/1", "not a P1 model")
                k = 1000 * sc.unit_settings.scale_length
                for v in o.data.vertices:
                    p = o.matrix_world @ v.co * k
                    v.co = o.matrix_world.inverted() @ (
                        Vector(
                            [
                                a + (x - a) * s + t
                                for x, a, s, t in zip(
                                    p, row["origin"], row["scale"], row["move"]
                                )
                            ]
                        )
                        / k
                    )
                o["af_props"] = json.dumps(row["props"], ensure_ascii=False)
            o.data.update()
        else:
            raise ValueError("unknown action")
    if sc.get("AF_profile") and j.get("after"):
        sc["AF_source"] = j["after"]
    b.context.view_layer.update()
    expected = snap()
    f = W / ("model.blend" if no + 1 == len(j["steps"]) else "rev%02d.blend" % (no + 1))
    need(not f.exists(), "output exists")
    b.ops.wm.save_as_mainfile(filepath=str(f), compress=True, relative_remap=True)
    reopen(f)
    post = snap()
    diff = sorted(k for k in set(pre) | set(post) if pre.get(k) != post.get(k))
    need(set(diff) == target, "unexpected delta " + str(diff[:20]))
    need(shaders() == materials, "shader change detected")
    need(all(post[k] == expected[k] for k in target), "changed object did not persist")
    history.append(
        dict(
            changed=diff,
            preserved=len(pre) - len(target),
            shaders=len(materials),
            path=str(f),
            reopened=True,
        )
    )
(W / "blender-proof.json").write_text(
    json.dumps(history, ensure_ascii=False, indent=2), "utf8"
)
