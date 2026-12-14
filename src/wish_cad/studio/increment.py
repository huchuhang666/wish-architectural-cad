"""Stable-ID diff, including conservative checks for the two authored tea settings."""

import json, itertools
from pathlib import Path


def bounds(p):
    cols = list(zip(*p["v"]))
    return [list(map(min, cols)), list(map(max, cols))]


def index(s):
    return {p["id"]: p for p in s["parts"]}


def canon(p):
    return (
        p["kind"],
        p["material"],
        sorted(
            sorted(tuple(round(v, 4) for v in p["v"][i]) for i in f) for f in p["f"]
        ),
    )


def delta(before, after):
    a, b = index(before), index(after)
    changes = []
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b:
            changes.append(dict(id=k, action="add" if k in b else "remove"))
            continue
        if canon(a[k]) == canon(b[k]) and a[k].get("props") == b[k].get("props"):
            continue
        lo, hi = bounds(a[k])
        L, H = bounds(b[k])
        scale = [(h - l) / (y - x) for l, h, x, y in zip(L, H, lo, hi)]
        v = [
            [l + (t - x) * r for x, t, l, r in zip(lo, p, L, scale)] for p in a[k]["v"]
        ]
        action = "affine" if canon(dict(a[k], v=v)) == canon(b[k]) else "replace"
        changes.append(
            dict(
                id=k,
                action=action,
                origin=lo,
                scale=scale,
                move=[l - x for l, x in zip(L, lo)],
                old=[lo, hi],
                new=[L, H],
            )
        )
    return changes


def tea_profile(s):
    from .geom import compile_scene

    ref = compile_scene(
        json.loads(Path(__file__).with_name("tea.json").read_text("utf-8"))
    )
    a, b = index(ref), index(s)
    if not {"DEMO_BASE", "DEMO_WEST", "DEMO_EAST", "DEMO_NORTH"} <= set(b):
        return {}
    tables = {}
    for id in ["T2_V1", "T2_V2"]:
        if id not in b:
            raise ValueError("茶桌 ID 缺失，需重新确认深化范围")
        lo, hi = bounds(b[id])
        w, d, h = [y - x for x, y in zip(lo, hi)]
        if (
            b[id]["kind"] != "box"
            or b[id]["material"] != "wood"
            or set(map(tuple, b[id]["v"])) != set(itertools.product(*zip(lo, hi)))
            or lo[:2] != bounds(a[id])[0][:2]
            or lo[2] != 3300
            or w != 1350
            or d != 800
            or not 660 <= h <= 880
        ):
            raise ValueError("茶席位置、轮廓或高度超出已核范围，需重新核对椅子和通道")
        tables[id] = h / 1000
    extra = [r["id"] for r in delta(ref, s) if r["id"] not in tables]
    if extra:
        raise ValueError("保留原深化，未自动套用通用场景。请复核改动 " + str(extra))
    return tables
