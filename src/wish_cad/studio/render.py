"""P3 Blender renderer. All geometry in metres, UVs at room scale."""

import bpy, sys, json, math, random, time, hashlib
from math import pi, sin, cos
from mathutils import Vector
from pathlib import Path

out = Path(sys.argv[-1])


def read(n):
    return json.loads((out / n).read_text(encoding="utf8"))


def dump(n, d):
    (out / n).write_text(
        json.dumps(d, ensure_ascii=False, indent=2, default=str), encoding="utf8"
    )


opt = read("settings.json")
data = read("scene.json")
preset = opt["style"]
tea = opt["recipe"] == "tea_profile"
final = opt["quality"] == "final"
random.seed(27)
start = time.monotonic()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.length_unit = "MILLIMETERS"
sc.render.engine = "CYCLES"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = opt.get("exposure", 0.0)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "16" if final else "8"
sc.cycles.samples = opt["samples"]
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8
sc.cycles.diffuse_bounces = 5
sc.cycles.glossy_bounces = 4
sc.cycles.sample_clamp_indirect = 6
sc.cycles.adaptive_threshold = 0.012 if final else 0.065
sc.cycles.use_adaptive_sampling = True
sc.cycles.seed = 47
device = "CPU"
prefs = bpy.context.preferences.addons["cycles"].preferences
for tech in ["OPTIX", "CUDA", "HIP"]:
    try:
        prefs.compute_device_type = tech
        prefs.refresh_devices()
        if any(d.type == tech for d in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == tech
            device = tech
            sc.cycles.device = "GPU"
            break
    except Exception:
        pass
print("DEVICE", device, flush=True)
lib = Path(__file__).resolve().parent / "maps"
mats = {}
images = {}
records = {}


def rgb(c):
    return tuple((int(c[k : k + 2], 16) / 255) ** 2.2 for k in (0, 2, 4)) + (1.0,)


def material(n, c, r=0.48, metal=0, tex=None, scale=1, emit=0, normal=0.25):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    m.diffuse_color = rgb(c)
    mats[n] = m
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    b = nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = rgb(c)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = r
    if emit:
        b.inputs["Emission Color"].default_value = rgb(c)
        b.inputs["Emission Strength"].default_value = emit
    if tex:
        rec = records[n] = dict(source=tex, scale_m=scale, tint=c, maps={})
        uv = nodes.new("ShaderNodeTexCoord")
        uv.location = (-1040, 0)
        v = nodes.new("ShaderNodeVectorMath")
        v.operation = "SCALE"
        v.inputs["Scale"].default_value = 1 / scale
        v.location = (-840, 0)
        link(uv.outputs["UV"], v.inputs[0])
        for i, suffix in enumerate(["Color", "Roughness", "NormalGL"]):
            f = lib / (tex + "_" + suffix + ".jpg")
            rec["maps"][suffix] = hashlib.sha256(f.read_bytes()).hexdigest()
            if f not in images:
                im = bpy.data.images.load(str(f))
                images[f] = im
                if i:
                    im.colorspace_settings.name = "Non-Color"
            t = nodes.new("ShaderNodeTexImage")
            t.image = images[f]
            t.location = (-630, 290 - 340 * i)
            link(v.outputs[0], t.inputs[0])
            outp = t.outputs[0]
            if i == 0:
                mix = nodes.new("ShaderNodeMixRGB")
                mix.blend_type = "MULTIPLY"
                mix.inputs[0].default_value = 1
                mix.inputs[2].default_value = rgb(c)
                mix.location = (-280, 290)
                link(outp, mix.inputs[1])
                link(mix.outputs[0], b.inputs["Base Color"])
            elif i == 1:
                rem = nodes.new("ShaderNodeMapRange")
                rem.location = (-280, 0)
                rem.inputs[3].default_value = max(0.04, r - 0.2)
                rem.inputs[4].default_value = min(0.95, r + 0.19)
                link(outp, rem.inputs[0])
                link(rem.outputs[0], b.inputs["Roughness"])
            else:
                nm = nodes.new("ShaderNodeNormalMap")
                nm.location = (-270, -300)
                nm.inputs[0].default_value = normal
                link(outp, nm.inputs["Color"])
                link(nm.outputs[0], b.inputs["Normal"])
    return m


pal = opt["palette"]
material("Oak", pal["oak"], 0.37, tex="Wood094", scale=1.45)
material("Ash", pal["ash"], 0.4, tex="Wood089", scale=1.9)
material("Lime", pal["plaster"], 0.78, tex="PaintedPlaster017", scale=2.1, normal=0.26)
material("Floor", pal["floor"], 0.4, tex="WoodFloor051", scale=3.2)
material("Fabric", pal["fabric"], 0.82, tex="Fabric086", scale=0.68, normal=0.5)
material("Stone", "E2D9C9", 0.5, tex="Travertine009", scale=1.3)
material("Ink", "322E27", 0.32, 0.65)
material("Brass", "C89A5C", 0.29, 0.85)
material("Paper", "FFDA9F", 0.55, emit=2.4)
material("Silk", "F2DFC1", 0.72)
material("Celadon", "A0B7A8", 0.21)
material("Tea", "804117", 0.09)
material("Clay", "653827", 0.38)
material("Bronze", "35514E", 0.5, 0.28)
material("White", "EEEADB", 0.21)
mn = mats["Clay"].node_tree
noise = mn.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 195
bump = mn.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.23
bump.inputs["Distance"].default_value = 0.0013
mn.links.new(noise.outputs["Fac"], bump.inputs["Height"])
mn.links.new(bump.outputs["Normal"], mn.nodes["Principled BSDF"].inputs["Normal"])
material("Moss", "657B39", 0.65)
material("Bark", "47352A", 0.87)
glass = material("Glazing", "D4E8EA", 0.05)
nt = glass.node_tree
mix = nt.nodes.new("ShaderNodeMixShader")
mix.inputs[0].default_value = 0.035
tr = nt.nodes.new("ShaderNodeBsdfTransparent")
nt.links.new(tr.outputs[0], mix.inputs[1])
nt.links.new(nt.nodes["Principled BSDF"].outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], nt.nodes.get("Material Output").inputs[0])
cols = {}


def group(n):
    if n not in cols:
        col = bpy.data.collections.new(n)
        sc.collection.children.link(col)
        cols[n] = col
    return cols[n]


class Assembly:
    def __init__(self, name, coll="02 Joinery"):
        self.n = name
        self.c = coll
        self.v = []
        self.f = []
        self.mi = []
        self.m = []
        self.sm = []

    def add(self, vs, faces, mat, smooth=False):
        idx = len(self.v)
        self.v.extend(vs)
        if mat not in self.m:
            self.m.append(mat)
        for f in faces:
            self.f.append(tuple(i + idx for i in f))
            self.mi.append(self.m.index(mat))
            self.sm.append(smooth)

    def box(self, pos, dim, mat, angle=0):
        x, y, z = pos
        a, b, c = [k * 0.5 for k in dim]
        co, si = cos(angle), sin(angle)
        vs = [
            (x + u * co - v * si, y + u * si + v * co, z + w)
            for w in (-c, c)
            for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))
        ]
        self.add(
            vs,
            [
                (3, 2, 1, 0),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ],
            mat,
        )

    def tube(self, a, b, r, mat, r2=None, N=12):
        a = Vector(a)
        b = Vector(b)
        axis = (b - a).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        vs = [
            pt + (x * cos(i * 2 * pi / N) + y * sin(i * 2 * pi / N)) * ra
            for pt, ra in ((a, r), (b, r2 if r2 != None else r))
            for i in range(N)
        ]
        f = [tuple(reversed(range(N))), tuple(range(N, N * 2))] + [
            (i, (i + 1) % N, (i + 1) % N + N, i + N) for i in range(N)
        ]
        self.add(vs, f, mat, True)
        self.sm[-len(f)] = False
        self.sm[-len(f) + 1] = False

    def lathe(self, pt, profile, mat, n=40):
        x, y, z = pt
        vs = [
            (x + r * cos(i * 2 * pi / n), y + r * sin(i * 2 * pi / n), z + h)
            for r, h in profile
            for i in range(n)
        ]
        last = len(vs) - n
        fs = [tuple(reversed(range(n))), tuple(range(last, last + n))] + [
            (k + i, k + (i + 1) % n, k + (i + 1) % n + n, k + i + n)
            for k in range(0, last, n)
            for i in range(n)
        ]
        self.add(vs, fs, mat, True)
        self.sm[-len(fs)] = False
        self.sm[-len(fs) + 1] = False

    def finish(self, bevel=0, role="subject"):
        mesh = bpy.data.meshes.new(self.n)
        mesh.from_pydata(self.v, [], self.f)
        mesh.update()
        o = bpy.data.objects.new(self.n, mesh)
        group(self.c).objects.link(o)
        o["audit_role"] = role
        for m in self.m:
            mesh.materials.append(mats[m])
        uv = mesh.uv_layers.new(name="Metric")
        for face, m, s in zip(mesh.polygons, self.mi, self.sm):
            face.material_index = m
            face.use_smooth = s
            if self.m[m] not in records:
                continue
            axis = max(range(3), key=lambda a: abs(face.normal[a]))
            a, b = [(1, 2), (0, 2), (0, 1)][axis]
            for i in face.loop_indices:
                p = mesh.vertices[mesh.loops[i].vertex_index].co
                uv.data[i].uv = (p[a], p[b])
        if bevel:
            mod = o.modifiers.new("Soft edges", "BEVEL")
            mod.width = bevel
            mod.segments = 3
            mod.harden_normals = True
        return o


parts = {p["id"]: p for p in data["parts"]}


def furniture(a, p):
    props = p.get("props", {})
    key = props.get("asset")
    if key not in (
        "ph:Shelf_01",
        "ph:round_wooden_table_01",
        "ph:wooden_stool_01",
    ) or not props.get("dimensions"):
        return False
    w, d, h = [v * 0.001 for v in props["dimensions"]]
    xyz = list(zip(*p["v"]))
    x, y = [(min(q) + max(q)) * 0.0005 for q in xyz[:2]]
    z = min(xyz[2]) * 0.001
    rot = math.radians(props["rotation"])
    if min(w, d, h) < 0.15:
        return False
    if key == "ph:Shelf_01":
        for j in [-1, 1]:
            a.box((j * (w / 2 - 0.014), 0, h / 2), (0.028, d, h), "Ash")
        a.box((0, d / 2 - 0.008, h / 2), (w - 0.056, 0.016, h), "Oak")
        n = max(2, min(12, round(h / 0.35)))
        pitch = (h - 0.094) / n
        for i in range(n + 1):
            bottom = 0.062 + pitch * i
            a.box((0, 0, bottom + 0.016), (w - 0.056, d - 0.016, 0.032), "Oak")
            if i == n:
                continue
            u = 0.046 - w / 2
            for j in range(60):
                width = random.uniform(0.023, 0.059)
                th = random.uniform(0.56, 0.89) * (pitch - 0.04)
                if u + width > w / 2 - 0.043:
                    break
                if (j + 5 * i) % 21 > 16:
                    u += 0.044
                    continue
                a.box(
                    (u + width / 2, 0.004, bottom + 0.034 + th / 2),
                    (width - 0.002, d * 0.72, th),
                    random.choice(["Bronze", "White", "Clay", "Fabric", "Ash", "Silk"]),
                )
                u += width
    else:
        stool = key.endswith("stool_01")
        radius = min(w, d) * 0.498
        a.tube((0, 0, h - 0.046), (0, 0, h), radius, "Oak", N=48)
        for i in range(4):
            j = i * pi / 2 + pi / 4
            a.tube(
                (cos(j) * radius * 0.85, sin(j) * radius * 0.85, 0),
                (cos(j) * radius * 0.61, sin(j) * radius * 0.61, h - 0.046),
                min(0.024, radius * 0.093),
                "Ash",
                min(0.033, radius * 0.113),
                N=18,
            )
        a.tube((0, 0, h - 0.103), (0, 0, h - 0.046), radius * 0.66, "Ash", N=36)
    a.v = [
        (x + cos(rot) * u - sin(rot) * v, y + sin(rot) * u + cos(rot) * v, z + t)
        for u, v, t in a.v
    ]
    return True


def base():
    for uid, p in parts.items():
        k = p["kind"]
        a = Assembly(uid, "01 Architecture")
        m = opt.get("overrides", {}).get(
            uid,
            {
                "slab": "Floor",
                "column": "Ash",
                "beam": "Ash",
                "wall": "Lime",
                "curtain": "Glazing",
                "door": "Oak",
                "window": "Ink",
                "roof": "Ash",
                "box": "Oak",
                "ramp": "Stone",
                "stair": "Stone",
                "bench": "Oak",
                "screen": "Ash",
                "railing": "Ink",
            }.get(k, "Stone"),
        )
        if tea and uid in ("T2_V1", "T2_V2"):
            continue
        if p["material"] == "glass":
            m = "Glazing"
        if k == "asset_proxy":
            m = "Oak"
        if k != "asset_proxy" or not furniture(a, p):
            a.add([tuple(q * 0.001 for q in v) for v in p["v"]], p["f"], m)
        o = a.finish(0.0015 if k != "curtain" else 0)
        o["af_id"] = uid
        o["af_kind"] = k


base()


def table(x, y, uid):
    dz = opt.get("tables", {}).get(uid, 0.75) - 0.75
    a = Assembly(uid, "03 Tea settings")
    a.box((x, y, 4.025 + dz), (1.35, 0.8, 0.05), "Oak")
    for s in (-1, 1):
        a.box((x + s * 0.506, y, 3.65 + dz / 2), (0.075, 0.564, 0.70 + dz), "Ash")
        a.box((x + s * 0.506, y, 3.335), (0.084, 0.575, 0.036), "Brass")
    a.box((x, y, 3.895 + dz), (0.943, 0.088, 0.15), "Ash")
    a.finish(0.005)["af_id"] = uid
    for dx in (-0.335, 0.335):
        for s in (-1, 1):
            cx = x + dx
            cy = y + s * 0.682
            a = Assembly("Dining chair", "03 Tea settings")
            a.box((cx, cy, 3.707), (0.49, 0.48, 0.05), "Ash")
            a.box((cx, cy, 3.757), (0.475, 0.451, 0.05), "Fabric")
            for i in (-1, 1):
                for j in (-1, 1):
                    h = 4.105 if j == 1 else 3.688
                    a.tube(
                        (cx + i * 0.215, cy + j * s * 0.21, 3.3),
                        (cx + i * 0.19, cy + s * j * 0.183, h),
                        0.017,
                        "Ash",
                        0.024,
                        16,
                    )
            for i in range(13):
                u = (i - 6) * 0.039
                a.box(
                    (cx + u, cy + s * (0.21 - 0.85 * u * u), 4.074),
                    (0.041, 0.036, 0.092),
                    "Ash",
                    -s * math.atan(1.7 * u),
                )
            for i in range(-3, 4):
                a.tube(
                    (cx + i * 0.044, cy + s * 0.19, 3.73),
                    (cx + i * 0.044, cy + s * (0.21 - 0.85 * (i * 0.044) ** 2), 4.05),
                    0.006,
                    "Oak",
                )
            a.finish()
    a = Assembly("Tea service", "03 Tea settings")
    a.box((x, y, 4.062), (0.56, 0.282, 0.024), "Ash")
    for i in range(-8, 9):
        a.box((x + i * 0.028, y, 4.077), (0.019, 0.242, 0.006), "Oak")
    for i in (-1, 1):
        for j in (-1, 1):
            p = (x + i * 0.316, y + j * 0.252, 4.05)
            a.lathe(
                p,
                [(0.065, 0), (0.083, 0.009), (0.079, 0.014), (0.046, 0.009)],
                "Bronze",
            )
            a.lathe(
                p,
                [
                    (0.024, 0.01),
                    (0.025, 0.018),
                    (0.043, 0.045),
                    (0.047, 0.065),
                    (0.044, 0.066),
                    (0.035, 0.04),
                    (0.024, 0.025),
                ],
                "Celadon",
            )
            a.tube((p[0], p[1], 4.099), (p[0], p[1], 4.101), 0.037, "Tea", N=36)

    a.lathe(
        (x + 0.056, y, 4.08),
        [
            (0.06, 0),
            (0.079, 0.022),
            (0.084, 0.066),
            (0.071, 0.102),
            (0.05, 0.113),
            (0.052, 0.116),
            (0.045, 0.117),
            (0.045, 0.120),
            (0.053, 0.121),
            (0.05, 0.125),
            (0.025, 0.131),
            (0.008, 0.136),
            (0.015, 0.147),
            (0.013, 0.153),
        ],
        "Clay",
    )
    a.tube((x + 0.01, y, 4.122), (x - 0.08, y, 4.2), 0.026, "Clay", 0.012, 26)
    a.tube((x - 0.078, y, 4.198), (x - 0.0805, y, 4.2005), 0.008, "Ink", N=24)
    vs = []
    for k in range(33):
        ang = k * pi / 32
        for j in range(12):
            w = 2 * pi * j / 12
            vs.append(
                (
                    x + 0.105 + (0.064 + 0.009 * cos(w)) * sin(ang),
                    y + 0.009 * sin(w),
                    4.144 + (0.046 + 0.009 * cos(w)) * cos(ang),
                )
            )
    a.add(
        vs,
        [tuple(reversed(range(12))), tuple(range(384, 396))]
        + [
            (
                12 * i + j,
                12 * i + (j + 1) % 12,
                12 * i + (j + 1) % 12 + 12,
                12 * i + j + 12,
            )
            for i in range(32)
            for j in range(12)
        ],
        "Clay",
        True,
    )
    a.lathe(
        (x - 0.17, y, 4.08),
        [
            (0.025, 0),
            (0.05, 0.025),
            (0.05, 0.06),
            (0.037, 0.11),
            (0.029, 0.116),
            (0.025, 0.114),
            (0.028, 0.092),
        ],
        "White",
    )
    # Small branch arrangement
    vx, vy = x - 0.505, y + 0.045
    a.lathe(
        (vx, vy, 4.05),
        [
            (0.046, 0),
            (0.064, 0.05),
            (0.052, 0.13),
            (0.023, 0.161),
            (0.021, 0.218),
            (0.015, 0.218),
            (0.014, 0.19),
        ],
        "Bronze",
    )
    for i in range(5):
        p = (vx, vy, 4.247)
        for j in range(5):
            q = (
                p[0] + (i - 2) * 0.022 + random.uniform(-0.023, 0.023),
                p[1] + sin(i * 3) * 0.04,
                p[2] + random.uniform(0.03, 0.09),
            )
            a.tube(p, q, 0.002, "Bark", 0.001, 6)
            if j > 0:
                for k in (-1, 1):
                    leaf = Vector(
                        (
                            random.uniform(-0.035, 0.035),
                            k * 0.049,
                            random.uniform(0.015, 0.052),
                        )
                    )
                    side = Vector((leaf.y, -leaf.x, 0.023)).normalized()
                    vs = []
                    for jj in range(9):
                        tt = jj / 8
                        centre = (
                            Vector(q) + tt * leaf + Vector((0, 0, sin(pi * tt) * 0.011))
                        )
                        half = 0.0003 + sin(pi * tt) ** 0.8 * 0.012
                        vs.extend(
                            [
                                centre
                                + off * side * half
                                + Vector((0, 0, -abs(off) * 0.23 * half))
                                for off in (-1, 0, 1)
                            ]
                        )
                    a.add(
                        vs,
                        [
                            (3 * z + j1, 3 * z + j1 + 1, 3 * z + j1 + 4, 3 * z + j1 + 3)
                            for z in range(8)
                            for j1 in range(2)
                        ],
                        "Moss",
                        True,
                    )
            p = q
    a.finish(0, "sheet").location.z += dz
    a = Assembly("Silk lantern", "04 Lighting")
    a.tube((x, y, 5.44), (x, y, 6.42), 0.004, "Ink")
    a.tube((x, y, 6.385), (x, y, 6.42), 0.064, "Ink", N=32)
    a.tube((x, y, 5.415), (x, y, 5.495), 0.038, "Brass", N=36)
    prof = [
        (0.095, 0),
        (0.192, 0.016),
        (0.243, 0.057),
        (0.265, 0.129),
        (0.265, 0.184),
        (0.243, 0.257),
        (0.193, 0.291),
        (0.095, 0.316),
    ]
    a.lathe((x, y, 5.11), prof, "Paper", 64)
    for n in range(1, 19):
        z = n * 0.016
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            if h0 <= z < h1:
                r = r0 + (z - h0) / (h1 - h0) * (r1 - r0)
                a.tube((x, y, 5.11 + z), (x, y, 5.112 + z), r + 0.001, "Oak", N=64)
    a.tube((x, y, 5.098), (x, y, 5.115), 0.098, "Ash", N=40)
    a.finish(0, "hanging")
    light("Lantern", "POINT", (x, y, 5.058), 16, (1, 0.61, 0.32), 0.18)


def light(n, k, loc, w, c, size, aim=None):
    l = bpy.data.lights.new(n, k)
    o = bpy.data.objects.new(n, l)
    group("04 Lighting").objects.link(o)
    o.location = loc
    l.energy = w
    l.color = c
    if k == "AREA":
        l.shape = "DISK"
        l.size = size
    elif k == "POINT":
        l.shadow_soft_size = size
    else:
        l.angle = size
    if aim:
        o.rotation_euler = (
            (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
        )
    return o


def room():
    for x, uid in [(1.775, "T2_V1"), (4.575, "T2_V2")]:
        table(x, 8.55, uid)
    a = Assembly("Coffered ceiling")
    a.box((4.30, 9.03, 6.465), (8.296, 3.354, 0.09), "Lime")
    for i in range(15):
        a.box((0.30 + i * 0.57, 9.03, 6.37), (0.07, 3.35, 0.1), "Oak")
    a.box((4.30, 7.38, 6.27), (8.285, 0.06, 0.10), "Ash")
    a.finish(0.003, "hanging")
    a = Assembly("South mullions")
    for i in range(1, 8):
        if i == 4:
            continue
        a.box((0.15 + i * 1.0375, 7.345, 4.76), (0.043, 0.049, 2.92), "Ink")
    for x, w in ((2.20, 4.09), (6.50, 3.89)):
        a.box((x, 7.39, 3.35), (w, 0.137, 0.1), "Ash")
        a.box((x, 7.38, 5.88), (w, 0.08, 0.074), "Ink")
        for i in range(35):
            a.box((x, 7.447, 6.198 - i * 0.017), (w, 0.024, 0.012), "Oak")
        for i in [-1, 1]:
            a.box((x + i * 1.57, 7.462, 5.90), (0.009, 0.005, 0.60), "Ash")
    a.finish(0.001)
    a = Assembly("Tea room detailing")
    # slim reveals at the west window and a glazing layer in its clear opening
    a.box((0.08, 9.10, 4.8), (0.008, 1.798, 2.398), "Glazing")
    a.box((0.236, 9.1, 3.565), (0.18, 2.01, 0.07), "Stone")
    for y in (8.14, 10.06):
        a.box((0.175, y, 4.8), (0.058, 0.10, 2.4), "Oak")
    a.box((0.174, 9.1, 6.056), (0.056, 2.02, 0.108), "Oak")
    a.box((0.174, 9.1, 4.8), (0.056, 0.045, 2.4), "Ink")
    a.box((3.5, 10.817, 4.33), (0.894, 0.024, 2.036), "Ash")
    a.box((3.18, 10.774, 4.33), (0.017, 0.061, 0.37), "Brass")
    for i in range(17):
        a.box((3.10 + i * 0.05, 10.796, 4.33), (0.012, 0.018, 2.04), "Oak")
    for x, w in ((1.565, 2.83), (4.2, 0.38)):
        a.box((x, 10.712, 3.69), (w, 0.054, 0.78), "Ash")
        a.box((x, 10.70, 4.091), (w, 0.08, 0.019), "Brass")
        for i in range(int(w / 0.046)):
            a.box(
                (x - w * 0.5 + 0.022 + i * 0.046, 10.674, 3.69),
                (0.022, 0.021, 0.74),
                "Oak",
            )
    # Decorative bronze wall relief, fitted into the clear wall bay
    for r, yy, ma in ((0.668, 10.705, "Brass"), (0.647, 10.676, "Bronze")):
        a.tube((1.58, yy, 5.155), (1.58, yy + 0.027, 5.155), r, ma, N=120)
    a.tube((1.398, 10.664, 5.412), (1.398, 10.673, 5.412), 0.109, "Brass", N=64)
    for i in range(26):
        prev = None
        for j in range(65):
            u = (j - 32) * 0.019
            h = (
                -0.3
                + i * 0.015
                + 0.059 * sin(8 * u + i * 0.08)
                + 0.032 * sin(15 * u - i * 0.084)
                + 0.04 * cos(4 * u)
            )
            if u * u + h * h > 0.624**2:
                continue
            p = (1.58 + u, 10.666, 5.155 + h)
            if prev:
                a.tube(prev, p, 0.0024, "Brass", N=5)
            prev = p
    a.finish()
    light(
        "Wall wash",
        "AREA",
        (1.58, 10.02, 6.294),
        38,
        (1, 0.745, 0.47),
        0.67,
        (1.58, 10.70, 5.19),
    )
    light(
        "Interior bounce",
        "AREA",
        (6.8, 9.24, 6.16),
        87,
        (1, 0.88, 0.72),
        2.4,
        (3.0, 9, 3.6),
    )


def outside():
    # Separate non-building backdrop. Preserve the original drawing coordinates.
    for i, c in enumerate(["2D4D30", "749143", "527337", "A6B753", "426748", "899F51"]):
        material("Leaf" + str(i), c, 0.62)
    material("Hills", "839D92", 1)
    material("Mist", "BDCCC4", 1)
    env = Assembly("Landscape context", "06 Context")
    water = material("Lake", "638B87", 0.32, 0.25)
    nt = water.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 5.1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.26
    b.inputs["Distance"].default_value = 0.095
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])
    env.box((0, 0, -0.14), (190, 190, 0.16), "Lake")
    for j in range(2):
        for i in range(43):
            theta = i * 0.091 + 1.42
            x, y = cos(theta) * (48 + 24 * j), 9 + sin(theta) * (48 + 24 * j)
            z = (
                6.5
                + 2.7 * j
                + 3.4 * sin(4 * theta + 4 * j)
                + 1.75 * cos(13 * theta)
                + random.random() * 0.93
            )
            env.lathe(
                (x, y, 0),
                [(14, 0), (9, z * 0.45), (5, z * 0.78), (2, z * 0.95), (0.3, z)],
                "Mist" if j else "Hills",
                24,
            )
    # irregular tree crowns, radiating branch structure
    rnd = random.uniform
    for i in range(65):
        theta = i * 0.061 + 1.45
        x, y = cos(theta) * 29, 9 + sin(theta) * 29
        env.lathe((x, y, 0), [(5, 0), (4, 1.15), (1.5, rnd(1.4, 3))], "Hills", 16)
    for i in range(23):
        x, y = (rnd(-8, -3.7), rnd(5, 18)) if i < 9 else (rnd(-7, 17), rnd(-5, 3.45))
        H = rnd(3.4, 5.90)
        env.lathe(
            (x, y, -0.06),
            [(3.3, 0), (2.75, 0.52), (1.3, 0.82), (0.75, 0.87)],
            "Moss",
            18,
        )
        fork = Vector((x + 0.18, y, H * 0.54))
        env.tube((x, y, 0), fork, 0.13, "Bark", 0.09)
        for j in range(10):
            ang = j * 2.4
            tip = Vector((x + 1.3 * cos(ang), y + 1.3 * sin(ang), H + rnd(-1.5, 1.1)))
            elbow = (tip + fork) * 0.5 + Vector(
                (rnd(-0.32, 0.32), rnd(-0.32, 0.32), 0.18)
            )
            env.tube(fork, elbow, 0.055, "Bark", 0.034, 7)
            env.tube(elbow, tip, 0.036, "Bark", 0.01, 6)
            for k in range(7):
                apex = tip + Vector(
                    (rnd(-0.88, 0.88), rnd(-0.88, 0.88), rnd(-0.5, 0.65))
                )
                env.tube(tip, apex, 0.012, "Bark", 0.003, 5)
                tone = random.randrange(6)
                for n in range(46):
                    p = apex + Vector(
                        (rnd(-0.42, 0.42), rnd(-0.42, 0.42), rnd(-0.27, 0.3))
                    )
                    u = Vector((rnd(-0.14, 0.14), rnd(-0.14, 0.14), rnd(-0.08, 0.08)))
                    v = Vector((-u.y * 0.5, u.x * 0.5, rnd(-0.064, 0.064)))
                    env.add(
                        [p - u, p + v, p + u, p - v], [(0, 1, 2, 3)], "Leaf" + str(tone)
                    )
    env.finish(0, "ignore")


def camera(name, at, look, focal, aperture=0):
    cam = bpy.data.cameras.new(name)
    o = bpy.data.objects.new(name, cam)
    group("05 Views").objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.lens = focal
    cam.clip_end = 500
    if aperture:
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = aperture
        cam.dof.focus_distance = (Vector(look) - Vector(at)).length
        cam.dof.aperture_blades = 9
    return o


sc.world = bpy.data.worlds.new("Daylight")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.76, 0.865, 1, 1)
bg.inputs["Strength"].default_value = 1.15
light(
    "Afternoon sun",
    "SUN",
    (-1, -8, 10.4),
    opt.get("sun", 5.4),
    (1, 0.851, 0.696),
    0.046,
    (3, 9, 3),
)
if tea:
    room()
    outside()
    cams = [
        camera("01 Gallery", (8.08, 9.27, 4.635), (2.14, 8.887, 4.46), 26),
        camera("02 Tea ritual", (5.207, 9.834, 4.66), (4.491, 8.575, 4.168), 47, 3.8),
        camera("03 Bronze relief", (1.78, 7.53, 4.51), (1.604, 10.665, 4.85), 34, 8),
    ]
else:
    allv = [v for p in parts.values() for v in p["v"]]
    lo = Vector([min(v[i] for v in allv) * 0.001 for i in range(3)])
    hi = Vector([max(v[i] for v in allv) * 0.001 for i in range(3)])
    ct = (lo + hi) * 0.5
    r = (hi - lo).length
    a = Assembly("Ground study", "06 Context")
    a.box((ct.x, ct.y, lo.z - 0.041), (r * 6, r * 6, 0.08), "Stone")
    a.finish()
    cams = [
        camera("01 Exterior", ct + Vector((0.61, -0.91, 0.33)) * r, ct, 42),
        camera("02 Elevated", ct + Vector((-0.64, -0.87, 0.8)) * r, ct, 42),
    ]
    for uid, p in parts.items():
        if p.get("props", {}).get("asset") == "ph:round_wooden_table_01":
            x, y, z = map(lambda v: (min(v) + max(v)) * 0.0005, zip(*p["v"]))
            light(
                uid + " softbox",
                "AREA",
                (x, y, z + 2.12),
                72,
                (1, 0.86, 0.695),
                1.9,
                (x, y, z),
            )
if opt.get("views"):
    cams = [
        camera("View_%02d" % (i + 1), v["eye"], v["aim"], v["lens"], v.get("fstop", 0))
        for i, v in enumerate(opt["views"])
    ]
sc.camera = cams[0]
sc.render.resolution_x = opt["width"]
sc.render.resolution_y = opt["width"] * 2 // 3
sc["AF_source"] = opt["geometry"]
sc["AF_profile"] = preset
sc.render.use_stamp_filename = False
sc.render.filepath = "//render.png"
sc.cycles.preview_samples = 24
sc.cycles.use_preview_denoising = True
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            sh = space.shading
            sh.type = "SOLID"
            sh.light = "STUDIO"
            sh.studio_light = "paint.sl"
            sh.color_type = "MATERIAL"
            sh.background_type = "VIEWPORT"
            sh.background_color = (0.633, 0.782, 0.916)
            sh.show_shadows = True
            sh.shadow_intensity = 0.155
            sh.show_specular_highlight = False
            sh.show_object_outline = False
            sh.show_cavity = True
            sh.cavity_type = "WORLD"
            sh.cavity_valley_factor = 0.72
            space.overlay.show_overlays = False
            space.camera = sc.camera
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 21
sc.camera.data.passepartout_alpha = 0.18
for im in images.values():
    im.pack()
    im.filepath = "//packed/" + im.name
bpy.context.view_layer.update()
dest = out / "presentation.blend"
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True):
    raise RuntimeError("save failed")
names = [o.name for o in cams]
if "FINISHED" not in bpy.ops.wm.open_mainfile(
    filepath=str(dest), load_ui=False, use_scripts=False
):
    raise RuntimeError("reopen failed")
sc = bpy.context.scene
assert Path(bpy.data.filepath).resolve() == dest.resolve()
assert sc["AF_source"] == opt["geometry"]
ims = [im for im in bpy.data.images if im.source == "FILE" and im.type == "IMAGE"]
if len(ims) != 18 or not all(im.packed_file and min(im.size) > 0 for im in ims):
    raise RuntimeError("Missing packed textures")
ids = [o["af_id"] for o in sc.objects if "af_id" in o]
assert sorted(ids) == sorted(parts)
bpy.context.view_layer.update()
invalid = [
    o.name
    for o in sc.objects
    if o.type == "MESH"
    and (
        not o.data.polygons or not all(math.isfinite(k) for v in o.bound_box for k in v)
    )
]
if invalid:
    raise ValueError("Invalid mesh bounds or empty objects " + str(invalid))
status = dict(
    ok=True,
    scope="Reopened blend, matched IDs, packed textures, non-empty mesh bounds. Visual review and collision checks on detailing required.",
)
dump("audit.json", status)
dump("materials.json", records)
report = dict(
    audit=status,
    images=len(ims),
    objects=len(ids),
    device=device,
    version=bpy.app.version_string,
    views=[],
    seconds=0,
)
dump("blender.json", report)
for i, n in enumerate(names):
    sc.camera = bpy.data.objects[n]
    sc.render.filepath = str(out / ("view_%02d.png" % (i + 1)))
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError("render failed")
    report["views"].append(
        dict(name=n, eye=list(sc.camera.location), lens=sc.camera.data.lens)
    )
    report["seconds"] = round(time.monotonic() - start, 3)
    dump("blender.json", report)
print("RENDER_DONE", report, flush=True)
