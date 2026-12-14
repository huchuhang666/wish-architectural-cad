import itertools, json
from pathlib import Path
from PIL import Image

LIB = Path(__file__).with_name("materials.json")
styles = {
    "tea": (
        "暖木与青瓷",
        "暖灰与深木，青绿软包。",
        ["DCC6AE", "B09077", "D7BDA2", "F5EBD6", "BDC2A0"],
        5.4,
        0,
    ),
    "linen": (
        "浅木与亚麻",
        "浅橡木与灰白织物。",
        ["FFF3E2", "D9CBBB", "EFE6DC", "FFFDF9", "E6DAD2"],
        3.2,
        0.18,
    ),
    "ink": (
        "墨木与青灰",
        "石灰与低饱和蓝绿。",
        ["B5A192", "74665F", "B7AEA2", "D9E1DF", "89A4A6"],
        4.9,
        0.35,
    ),
}

for n, title, concept, c, sun, ev in [
    (
        "autumn",
        "秋汀",
        "柿色软装配烟熏橡木，低角度暖阳",
        "B5835A 78503C C1A488 EDDABD BE6337",
        6,
        0.1,
    ),
    (
        "mist",
        "水雾",
        "石灰和水绿织物，适合临水空间",
        "C9BCAF 999E8F C6C6BD E2E5DE 81ACA5",
        2,
        0.5,
    ),
    (
        "clay",
        "陶土",
        "赭墙、麻布、深木收边",
        "C28058 785038 B4816D E3BEA2 D8B289",
        4,
        0.2,
    ),
    ("garden", "竹影", "浅竹与苔绿", "DAC68D 877B58 D2C6AE F4F3DD 749464", 4.8, 0.18),
    (
        "bone",
        "象牙",
        "高明度中性色，控制反光",
        "E4D3C1 C5B095 F9EAD5 FFFBF1 F1DFCB",
        2.8,
        0.05,
    ),
    (
        "indigo",
        "靛染",
        "靛蓝软包，浅木与白墙",
        "D7AE8F A49180 C2A995 EAE6DD 395375",
        5,
        0.3,
    ),
    (
        "cocoa",
        "栗木",
        "降低木色明度，少量黄铜",
        "8A5C3D 683F30 A38475 C9B89F BA9166",
        3.2,
        0.55,
    ),
    (
        "basalt",
        "玄岩",
        "灰墙、深色木作、岩灰地面",
        "8F877F 514C48 928D85 C3C3C0 A49A87",
        3,
        0.45,
    ),
    (
        "reed",
        "芦洲",
        "干草黄、砂岩色、亚麻",
        "E8B777 9E774D D9C196 EFE2C3 E9BA68",
        5.8,
        0.08,
    ),
]:
    styles[n] = (title, concept, c.split(), sun, ev)


def data():
    a = {}
    for i, (typ, w, d, h) in enumerate(
        [
            ("dining", 1.45, 0.82, 0.75),
            ("desk", 1.3, 0.65, 0.74),
            ("coffee", 1, 0.61, 0.42),
            ("console", 1.34, 0.38, 0.84),
            ("stool", 0.42, 0.41, 0.43),
            ("chair", 0.49, 0.49, 0.46),
            ("bench", 1.5, 0.47, 0.43),
            ("sofa", 1.95, 0.83, 0.41),
            ("bed", 1.63, 2.07, 0.43),
            ("cabinet", 1.24, 0.49, 0.91),
            ("shelf", 1.1, 0.36, 1.85),
            ("nightstand", 0.49, 0.44, 0.52),
        ]
    ):
        for k, f in itertools.product(range(5), repeat=2):
            a[f"F-{typ}-{k}{f}"] = dict(
                group="furniture",
                type=typ,
                w=round(w * (0.84 + k * 0.08), 3),
                d=d,
                h=h,
                finish=f,
            )
    for i, (form, height) in enumerate(
        [
            ("grass", 0.48),
            ("fern", 0.69),
            ("reed", 1.32),
            ("shrub", 1.02),
            ("sapling", 2.4),
        ]
    ):
        for t, k in itertools.product(range(5), range(4)):
            a[f"V-{form}-{t}{k}"] = dict(
                group="plant",
                type=form,
                h=height * (0.72 + 0.14 * t),
                count=12 + k * 6,
                seed=i * 33 + k * 5 + t,
            )
    for x in json.loads(LIB.read_text("utf-8-sig")).values():
        if (
            x["kind"] != "material"
            or not {"color", "normal", "roughness"} <= x.get("maps", {}).keys()
            or x.get("license") != "CC0-1.0"
        ):
            continue
        x["maps"] = {k: str(LIB.parent / "maps" / v) for k, v in x["maps"].items()}
        for k, (f, r, c) in enumerate(
            itertools.product(
                [0.84, 1.16], [0.78, 1.09], [(1, 1, 1), (0.88, 0.79, 0.68)]
            )
        ):
            a["M-" + x["source_id"] + "-" + str(k)] = dict(
                group="pbr",
                source=x["source_id"],
                credit=x["url"],
                license=x["license"],
                maps=x["maps"],
                tile=x["tile_mm"][0] * 0.001 * f,
                rough=r,
                tint=c,
            )
    for i, (alt, az) in enumerate(
        itertools.product([15, 27, 44, 68], [-135, -67, 0, 67, 135])
    ):
        a["L-%02d" % i] = dict(group="light", alt=alt, az=az, energy=2.5 + alt / 20)
    for i, (ang, f) in enumerate(itertools.product(range(0, 360, 36), [24, 38, 65])):
        a["C-%02d" % i] = dict(group="camera", az=ang, lens=f, height=1.4 + f / 34)
    for i, (sz, lay) in enumerate(
        itertools.product(
            ["A0", "A1", "A2"], ["hero", "pair", "triptych", "grid", "folio"]
        )
    ):
        a["B-%02d" % i] = dict(group="board", size=sz, layout=lay)
    return a


def counts():
    from collections import Counter

    return dict(Counter(r["group"] for r in data().values()), styles=len(styles))


def lookup(p):
    a = data()
    group = p.get("group")
    q = p.get("query", "").lower()
    rows = {
        k: v
        for k, v in a.items()
        if (not group or v["group"] == group) and q in k.lower()
    }
    result = dict(
        total=len(rows), records=dict(list(rows.items())[p.get("start", 0) :][:40])
    )
    if "reference" in p:
        with Image.open(p["reference"]) as im:
            result["aspect"] = round(im.width / im.height, 3)
            x = im.convert("RGB").resize((120, 120)).quantize(5)
            pal = x.getpalette()
            result["palette"] = [
                (
                    "".join("%02x" % i for i in pal[3 * j : 3 * j + 3]),
                    round(n / 14400, 4),
                )
                for n, j in sorted(x.getcolors(), reverse=True)
            ]
    return result


def select(p):
    a = data()
    ids = p["ids"]
    if ids == ["all"]:
        ids = [k for k, v in a.items() if v["group"] != "board"]
    if (
        not ids
        or len(set(ids)) != len(ids)
        or any(a[k]["group"] == "board" for k in ids)
    ):
        raise ValueError("invalid selection")
    return {k: a[k] for k in ids}
