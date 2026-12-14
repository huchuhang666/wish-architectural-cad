import bpy as b, sys, json, math, random
from mathutils import Vector
from pathlib import Path

w = Path(sys.argv[-1])
src = json.loads((w / "plan.json").read_text("utf8"))
S = b.context.scene
D = b.data
b.ops.wm.read_factory_settings(use_empty=True)
S = b.context.scene


def mat(n, c):
    m = D.materials.new(n)
    m.diffuse_color = (*c, 1)
    m.use_nodes = True
    m.node_tree.nodes.get("Principled BSDF").inputs[0].default_value = (*c, 1)
    return m


fin = [
    mat("P4-%s" % i, c)
    for i, c in enumerate(
        [
            (0.3, 0.12, 0.05),
            (0.6, 0.4, 0.22),
            (0.16, 0.22, 0.25),
            (0.58, 0.5, 0.42),
            (0.25, 0.05, 0.025),
            (0.08, 0.18, 0.046),
            (0.26, 0.36, 0.04),
        ]
    )
]


def box(x, y, z, a, d, h, mi=0):
    k = len(v)
    v.extend(
        [
            (x + i * a / 2, y + j * d / 2, z + t * h)
            for t in [0, 1]
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
    )
    f.extend(
        [
            tuple(k + i for i in face)
            for face in [
                (3, 2, 1, 0),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ]
        ]
    )
    labels.extend([mi] * 6)


def furniture(t, x, y, h):
    if t in ["cabinet", "shelf", "nightstand"]:
        for s in [-1, 1]:
            box(s * (x / 2 - 0.013), 0, 0, 0.026, y, h)
        n = {"shelf": 6, "cabinet": 3, "nightstand": 2}[t]
        for k in range(n + 1):
            box(0, 0, 0.07 + (h - 0.097) * k / n, x - 0.052, y, 0.027, 1)
        if t != "shelf":
            for k in range(n):
                z = 0.08 + (h - 0.09) * k / n
                box(0, -y / 2 - 0.01, z, x - 0.012, 0.02, (h - 0.09) / n - 0.008)
                box(0, -y / 2 - 0.043, z + 0.068, 0.126, 0.046, 0.014, 1)
        return
    pad = t in ("bed", "chair", "sofa", "bench")
    th = 0.04 + (0.081 if pad else 0)
    for i in [-1, 1]:
        for j in [-1, 1]:
            box(i * (x / 2 - 0.062), j * (y / 2 - 0.064), 0, 0.057, 0.057, h - th)
    box(0, 0, h - th, x, y, 0.04)
    if pad:
        box(0, 0, h - 0.081, x - 0.014, y - 0.016, 0.081, 1)
    if t in ("chair", "sofa", "bed"):
        box(0, y / 2 + 0.026, h - th, x, 0.052, 0.53)
        if t == "sofa":
            for i in [-1, 1]:
                box(i * (x / 2 + 0.044), 0, h - th, 0.088, y, 0.34)


def plants(r):
    rng = random.Random(r["seed"])
    h = r["h"]
    t = r["type"]
    z = {"grass": 0, "fern": 0.03, "reed": 0.11, "shrub": 0.2, "sapling": 0.53}[t] * h
    if z:
        box(0, 0, 0, h * 0.029, h * 0.029, z)
    for i in range(r["count"] * 2):
        a = i * 2.4
        R = h * rng.uniform(0.09, 0.46) * (0.46 if t == "reed" else 1)
        width = h * (0.012 if t in ("grass", "reed") else 0.042)
        k = len(v)
        top = (h - z) * rng.uniform(0.42, 1)
        for u, weight in [(0, 0.12), (0.44, 1), (0.76, 0.74), (1, 0.035)]:
            for r1, r2 in [(-1, 0), (1, 0), (0, 0.38)]:
                v.append(
                    (
                        math.cos(a) * R * u - math.sin(a) * width * r1 * weight,
                        math.sin(a) * R * u + math.cos(a) * width * r1 * weight,
                        z
                        + top * (u + 0.26 * math.sin(u * math.pi))
                        + r2 * width * weight,
                    )
                )
        for j in range(3):
            for q in range(3):
                f.append(
                    tuple(
                        k + j * 3 + i for i in [q, (q + 1) % 3, (q + 1) % 3 + 3, q + 3]
                    )
                )
        f.extend([(k + 2, k + 1, k), (k + 9, k + 10, k + 11)])
        labels.extend([i % 2] * 11)


def pbr(n, r):
    m = mat(n, r["tint"])
    t = m.node_tree
    N = t.nodes.new
    L = t.links.new
    shader = t.nodes.get("Principled BSDF")
    uv = N("ShaderNodeTexCoord")
    vec = N("ShaderNodeVectorMath")
    vec.operation = "SCALE"
    vec.inputs["Scale"].default_value = 1 / r["tile"]
    L(uv.outputs["Object"], vec.inputs[0])
    for i, key in enumerate(["color", "roughness", "normal"]):
        tx = N("ShaderNodeTexImage")
        tx.image = D.images.load(r["maps"][key], check_existing=True)
        tx.projection = "BOX"
        tx.projection_blend = 0.15
        tx.location = (-650, 450 - i * 340)
        L(vec.outputs[0], tx.inputs[0])
        if i:
            tx.image.colorspace_settings.name = "Non-Color"
        if i == 0:
            z = N("ShaderNodeMixRGB")
            z.blend_type = "MULTIPLY"
            z.inputs[0].default_value = 1
            z.inputs[2].default_value = (*r["tint"], 1)
            L(tx.outputs[0], z.inputs[1])
            L(z.outputs[0], shader.inputs[0])
        elif i == 1:
            z = N("ShaderNodeMath")
            z.operation = "MULTIPLY"
            z.inputs[1].default_value = r["rough"]
            z.use_clamp = True
            L(tx.outputs[0], z.inputs[0])
            L(z.outputs[0], shader.inputs["Roughness"])
        else:
            z = N("ShaderNodeNormalMap")
            L(tx.outputs[0], z.inputs["Color"])
            L(z.outputs[0], shader.inputs["Normal"])
        z.location = (-260, 450 - i * 340)
    uv.location = (-1180, 300)
    vec.location = (-960, 300)
    return m


counts = {}
num = 0
for n, r in src.items():
    g = r["group"]
    counts[g] = counts.get(g, 0) + 1
    if g == "pbr":
        o = pbr(n, r)
    elif g in ["light", "camera"]:
        a = math.radians(r["az"])
        if g == "light":
            dat = D.lights.new(n, "SUN")
            dat.energy = r["energy"]
            o = D.objects.new(n, dat)
            o.rotation_euler = (math.radians(90 - r["alt"]), 0, a)
        else:
            dat = D.cameras.new(n)
            dat.lens = r["lens"]
            o = D.objects.new(n, dat)
            o.location = (5 * math.cos(a), 5 * math.sin(a), r["height"])
            o.rotation_euler = (
                (Vector((0, 0, 1)) - o.location).to_track_quat("-Z", "Y").to_euler()
            )
        S.collection.objects.link(o)
        o.hide_render = g == "light" and counts[g] > 1
    else:
        v = []
        f = []
        labels = []
        if g == "plant":
            plants(r)
            mats = fin[5:7]
        else:
            furniture(r["type"], r["w"], r["d"], r["h"])
            mats = [fin[r["finish"]], fin[(r["finish"] + 2) % 5]]
        mesh = D.meshes.new(n)
        mesh.from_pydata(v, [], f)
        mesh.update()
        assert not mesh.validate()
        for m in mats:
            mesh.materials.append(m)
        for p, i in zip(mesh.polygons, labels):
            p.material_index = i
        o = D.objects.new(n, mesh)
        S.collection.objects.link(o)
        o.location = ((num % 20) * 3, (num // 20) * 3, 0)
        num += 1
        if g == "furniture":
            mod = o.modifiers.new("Edge", "BEVEL")
            mod.width = 0.006
            mod.segments = 3
    o.asset_mark()
    o["preset"] = json.dumps(r)
    o["license"] = r.get("license", "P4 procedural")
for im in D.images:
    if im.source == "FILE":
        im.pack()
b.ops.wm.save_as_mainfile(filepath=str(w / "P4-assets.blend"), compress=True)
b.ops.wm.open_mainfile(filepath=str(w / "P4-assets.blend"), use_scripts=False)
assert all(
    (D.materials if r["group"] == "pbr" else D.objects)[k].asset_data
    for k, r in src.items()
)
assert all(i.packed_file for i in D.images if i.source == "FILE")
(w / "blender-proof.json").write_text(
    json.dumps(
        dict(counts=counts, assets=len(src), images=len(D.images), reopened=True)
    )
)
