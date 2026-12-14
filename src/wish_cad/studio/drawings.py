"""Projection studies for P1 schemes. Preserve component IDs, external site boundary is explicit."""

import ezdxf
from shapely.geometry import Polygon
from shapely.ops import unary_union
from .common import need, load, atomic, digest
from . import geom as flow
from . import adapters as ad


def rings(g):
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        yield list(g.exterior.coords)[:-1]
        for p in g.interiors:
            yield list(p.coords)[:-1]
    elif hasattr(g, "geoms"):
        for x in g.geoms:
            yield from rings(x)


def generate(w, req):
    s = ad.colors(flow.compile_scene(load(req["scene"])))
    cuts = ad.write_cuts(s, w)
    roles = {k: [str(w / (k + ".dxf"))] for k, v in cuts.items() if "objects" in v}
    spec = [
        ("south", 0, 2, 1, 1, 1),
        ("east", 1, 2, 0, 1, -1),
        ("north", 0, 2, 1, -1, -1),
        ("west", 1, 2, 0, -1, 1),
        ("roof-plan", 0, 1, 2, 1, -1),
        ("zones", 0, 1, 2, 1, -1),
    ]
    if "boundary_mm" in req:
        spec.append(("site", 0, 1, 2, 1, -1))
    summary = {}
    for title, i, j, k, sign, depth in spec:
        doc = ezdxf.new("R2018", units=4, setup=True)
        doc.appids.add("ARCHFLOW")
        space = doc.modelspace()
        parts = []
        zone = title == "zones"
        for p in s["parts"]:
            tris = [
                Polygon([(p["v"][a][i] * sign, p["v"][a][j]) for a in f])
                for f in p["f"]
            ]
            surface = unary_union([q for q in tris if q.area > 0.0001])
            if surface.is_empty:
                continue
            parts.append(
                (min(q[k] * depth for q in p["v"]), p["id"], p["kind"], surface)
            )

        def write(poly, uid, layer, c):
            if layer not in doc.layers:
                doc.layers.add(layer, color=c)
            for ring in rings(poly):
                if len(ring) < 3:
                    continue
                e = space.add_lwpolyline(ring, close=True, dxfattribs={"layer": layer})
                e.set_xdata("ARCHFLOW", [(1000, uid)])

        mask = Polygon()
        for z, uid, kind, poly in sorted(parts):
            if zone and kind in ("roof", "slab", "beam"):
                continue
            show = poly if zone else poly.difference(mask)
            if show.area > 0.01:
                write(
                    show,
                    uid,
                    "AF-" + kind.upper(),
                    1 + sum(map(ord, kind)) % 6 if zone else 7,
                )
            mask = mask.union(poly)
        if title == "site":
            border = Polygon(req["boundary_mm"])
            need(border.is_valid and border.area > 0, "invalid site boundary")
            need(border.covers(mask), "site boundary does not enclose model")
            write(border, "SITE", "SITE", 3)
        need(not mask.is_empty, "empty projection " + title)
        path = w / (title + ".dxf")
        doc.saveas(path)
        rd = ezdxf.readfile(path)
        need(
            rd.units == 4
            and len(space) == len(rd.modelspace())
            and not rd.audit().errors,
            "projection reopen failed",
        )
        summary[title] = dict(bounds_mm=mask.bounds, polylines=len(space))
        role = (
            "elevations"
            if title in ("south", "east", "north", "west")
            else "diagrams"
            if zone
            else title
        )
        roles.setdefault(role, []).append(str(path))
    out = w / "geometry-report.json"
    atomic(
        out,
        dict(
            scene=digest(s),
            parts=len(s["parts"]),
            cuts=cuts,
            projections=summary,
            notice="方案投影仅按构件前缘排序遮挡，交错或曲面须人工复核。构件分类图不是功能分区结论。场地边界由输入提供。",
        ),
    )
    roles["geometry-report"] = [str(out)]
    return roles
