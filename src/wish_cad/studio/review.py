"""Per-ID round-trip checks. Rasterize every object independently so occlusion cannot hide drift."""

from .geom import digest, dump, solid, check, np, mf
import cv2
from PIL import Image, ImageDraw, ImageFont


def collection(scene):
    keys = [x["id"] for x in scene["parts"]]
    if len(set(keys)) != len(keys):
        raise ValueError("重复的关联 ID")
    return dict(zip(keys, scene["parts"]))


def palette(fn, size):
    from ..cad.fonts import selected_font

    return ImageFont.truetype(str(selected_font()), size)


def compare(ref, live, folder, label):
    a, b = collection(ref), collection(live)
    keys = sorted(set(a) | set(b))
    if not keys:
        raise ValueError("没有可比实体")
    issues = []
    stats = []
    views = [
        ("FRONT", [[1, 0, 0], [0, 0, -1]]),
        ("RIGHT", [[0, 1, 0], [0, 0, -1]]),
        ("TOP", [[1, 0, 0], [0, -1, 0]]),
        ("AXON", [[0.816, -0.577, 0], [0.288, 0.408, -0.866]]),
    ]
    frame = Image.new("RGB", (1512, 1120), "#f7f6f1")
    draw = ImageDraw.Draw(frame)
    draw.text(
        (46, 23),
        "ARCHFLOW    /    " + label.upper(),
        fill="#142f39",
        font=palette("arialbd.ttf", 28),
    )
    draw.text(
        (46, 65),
        "Geometry verification     /     4 projections     /     dimensions in mm",
        fill="#456372",
        font=palette("arial.ttf", 19),
    )
    W, H = 690, 370
    basis = np.vstack([p["v"] for p in list(a.values()) + list(b.values())])
    screens = []
    metrics = {}
    for name, axes in views:
        A = np.array(axes).T
        plane = basis @ A
        scale = min(
            (W - 24) / max(1, np.ptp(plane[:, 0])),
            (H - 24) / max(1, np.ptp(plane[:, 1])),
        )
        center = (plane.min(0) + plane.max(0)) / 2
        screens.append(
            (
                A,
                center,
                scale,
                np.zeros((H, W), np.uint8),
                np.zeros((H, W), np.uint8),
                np.zeros((H, W), np.uint8),
            )
        )
        metrics[name] = [0, 0]

    def mask(obj, A, c, s):
        img = np.zeros((H, W), np.uint8)
        if obj:
            v = np.rint((np.asarray(obj["v"]) @ A - c) * s + [W / 2, H / 2]).astype(
                "int32"
            )
            for tri in v[np.asarray(obj["f"])]:
                cv2.fillConvexPoly(img, tri, 1)
        return img

    for key in keys:
        x, y = a.get(key), b.get(key)
        reasons = []
        delta = []
        iou = {}
        ratio = 0
        err = 0
        if x is None:
            reasons.append("unexpected")
        elif y is None:
            reasons.append("missing")
        else:
            if x["kind"] != y["kind"] or x["material"] != y["material"]:
                reasons.append("metadata")
            aa, bb = solid(x), solid(y)
            check(aa, key)
            check(bb, key)
            da = np.array(aa.bounding_box())
            db = np.array(bb.bounding_box())
            err = float(abs(da - db).max())
            delta = np.round((da[:3] + da[3:] - db[:3] - db[3:]) / 2, 4).tolist()
            if err > 0.5:
                reasons.append("extent_or_position")
            ratio = abs(aa.volume() - bb.volume()) / aa.volume()
            if ratio > 0.001:
                reasons.append("volume")
            # Test solid differences even when a changed opening leaves bounds and volume unchanged.
            if digest([x["v"], x["f"]]) != digest([y["v"], y["f"]]):
                minus = aa - bb
                plus = bb - aa
                if (
                    minus.status() != mf.Error.NoError
                    or plus.status() != mf.Error.NoError
                ):
                    reasons.append("solid_comparison")
                elif (abs(minus.volume()) + abs(plus.volume())) / aa.volume() > 0.002:
                    reasons.append("shape")
        for (name, _), (A, c, s, common, lost, added) in zip(views, screens):
            left, right = mask(x, A, c, s), mask(y, A, c, s)
            intersect = left & right
            extra = right - intersect
            absent = left - intersect
            total = int((left | right).sum())
            match = int(intersect.sum())
            metrics[name][0] += match
            metrics[name][1] += total
            iou[name] = round(match / max(1, total), 6)
            np.maximum(common, intersect, out=common)
            np.maximum(lost, absent, out=lost)
            np.maximum(added, extra, out=added)
            if match < total * 0.985 and total > 32:
                kernel = np.ones((3, 3), np.uint8)
                if (left > cv2.dilate(right, kernel)).any() or (
                    right > cv2.dilate(left, kernel)
                ).any():
                    reasons.append("projection_" + name)
        row = dict(
            id=key,
            delta_to_reference_mm=delta,
            bbox_max_error_mm=round(err, 5),
            volume_error_fraction=round(ratio, 8),
            iou=iou,
        )
        stats.append(row)
        if reasons:
            action = (
                "restore"
                if y is None
                else "remove"
                if x is None
                else "replace_geometry"
            )
            if x and y and any(delta) and len(x["v"]) == len(y["v"]):
                fixed = bb.translate(delta)
                if (
                    abs((aa - fixed).volume()) + abs((fixed - aa).volume())
                ) / aa.volume() < 0.0001 and "metadata" not in reasons:
                    action = "translate"
            issues.append(dict(**row, action=action, reasons=reasons))
    for i, ((name, _), (_, _, _, over, red, blue)) in enumerate(zip(views, screens)):
        x0, y0 = 44 + i % 2 * 728, 118 + i // 2 * 438
        bg = np.full((H, W, 3), [229, 234, 230], dtype=np.uint8)
        bg[over > 0] = [79, 110, 114]
        bg[red > 0] = [227, 87, 49]
        bg[blue > 0] = [32, 129, 210]
        frame.paste(Image.fromarray(bg), (x0, y0 + 29))
        frac = metrics[name][0] / max(1, metrics[name][1])
        draw.text(
            (x0, y0),
            name + "    /    " + f"{frac:.2%}",
            fill="#163640",
            font=palette("arialbd.ttf", 17),
        )
    for xpos, color, desc in [
        (45, "#4F6E72", "Match"),
        (190, "#E35731", "Missing"),
        (350, "#2081D2", "Extra"),
    ]:
        draw.rectangle((xpos, 1008, xpos + 17, 1025), fill=color)
        draw.text(
            (xpos + 27, 1005), desc, fill="#173640", font=palette("arial.ttf", 18)
        )
    draw.text(
        (44, 1056),
        f"{len(keys)} IDs    /    "
        + (
            "PASS"
            if not issues
            else "REVIEW    " + ", ".join(r["id"] for r in issues[:9])[:75]
        ),
        fill="#153b41" if not issues else "#be4026",
        font=palette("arialbd.ttf", 23),
    )
    frame.save(folder / (label + ".overlay.png"))
    report = dict(
        ok=not issues,
        ids=len(keys),
        max_error_mm=max(r["bbox_max_error_mm"] for r in stats),
        issues=issues,
        reference=digest(ref),
        observed=digest(live),
        details=stats,
    )
    dump(folder / (label + ".comparison.json"), report)
    return {k: v for k, v in report.items() if k != "details"}
