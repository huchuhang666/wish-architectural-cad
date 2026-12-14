from pathlib import Path
import json
from . import geom as flow, adapters as ad, review
from .common import need, sha, digest, atomic, load, runblend, readblend
from .increment import index, delta, tea_profile


def compiled(path):
    return ad.colors(flow.compile_scene(load(path)))


def check(scene, parts, w, name):
    r = review.compare(scene, dict(scene, parts=parts), w, name)
    need(r["ok"], name + " mismatch " + str(r["issues"])[:250])
    return r


def native(w, p):
    src = Path(p["input"]).resolve()
    need(src.is_file() and src.suffix.lower() == ".blend", "blend needed")
    h = sha(src)
    steps = p["steps"]
    need(
        1 <= len(steps) <= 20
        and all(
            x
            and len(set(a["id"] for a in x)) == len(x)
            and all(a["action"] in ("translate", "light") for a in x)
            for x in steps
        ),
        "native plan invalid",
    )
    proof = runblend(w, dict(input=str(src), steps=steps))
    need(sha(src) == h, "source changed")
    return dict(
        source=h,
        history=proof,
        review="native proof only, check audit and images before release",
    )


def su(w, src, a, b, ops):
    from .su_io import su_read, _res, _verify_reopened_model
    from ..desktop.bridge import RPC

    import base64

    with RPC() as c:
        info = _res(c.call("lifecycle.model_info"))
        need(
            info.get("modified") is False and Path(info["path"]).resolve() == src,
            "SU active model mismatch / unsaved",
        )
        check(a, su_read(c), w, "su-in")
        pp = w / "model.skp"
        code = base64.b64encode(
            json.dumps(
                [
                    src.as_posix(),
                    pp.as_posix(),
                    [
                        [ad.token(o["id"]), o["origin"], o["scale"], o["move"]]
                        for o in ops
                    ],
                ]
            ).encode()
        ).decode()
        rb = (
            """require 'json'
  m=Sketchup.active_model
  src,dst,rows=JSON.parse('%s'.unpack1('m').force_encoding('UTF-8'))
  raise 'active path changed' unless File.expand_path(m.path).downcase==File.expand_path(src).downcase && !m.modified? && !File.exist?(dst)
  m.start_operation('P4 selective revision',true)
  begin
   rows.each do |key,origin,scale,move|
    g=WishSuiteBridge::AI_ID.find(key)
    raise 'ID or group locked' unless g && !g.locked?
    tr=Geom::Transformation.translation(move.map{|t| t.mm})*Geom::Transformation.scaling(Geom::Point3d.new(origin.map{|t| t.mm}),*scale)
    g.transform!(tr)
   end
   m.commit_operation
  rescue Exception
   m.abort_operation
   raise
  end
  raise 'save as failed' unless m.save(dst)
  true"""
            % code
        )
        c.ruby(rb)
        receipt = _verify_reopened_model(c, pp, [ad.token(uid) for uid in index(b)])
        atomic(w / "su-reopen.json", receipt)
        return check(b, su_read(c), w, "su-out")


def revise(w, p, dry):
    a, b = compiled(p["before"]), compiled(p["after"])
    ops = delta(a, b)
    ids = [i["id"] for i in ops]
    out = dict(
        changes=ops,
        kept=len(set(index(a)) & set(index(b)) - set(ids)),
        before=digest(a),
        after=digest(b),
    )
    if dry:
        return out
    need(ops and set(p.get("ids", [])) == set(ids), "explicit IDs must match the diff")
    need(
        all(x["action"] == "affine" for x in ops),
        "topology or material changed, inspect before rebuild",
    )
    need(
        p.get("files") and not set(p["files"]) - {"cad", "blend", "presentation", "su"},
        "choose native files",
    )
    for row in ops:
        row["props"] = index(b)[row["id"]].get("props", {})
    atomic(w / "scene.json", b)
    review.compare(a, b, w, "delta")
    for k in ["cad", "blend", "presentation", "su"]:
        if k not in p["files"]:
            continue
        src = Path(p["files"][k]).resolve()
        h = sha(src)
        d = w / k
        d.mkdir()
        if k == "cad":
            import ezdxf

            need(src.suffix.lower() == ".dxf", "CAD format mismatch")
            check(a, ad.read_cad(src, d), d, "in")
            doc = ezdxf.readfile(src)
            table = {e.dxf.name: e for e in doc.modelspace()}
            for op in ops:
                e = table[ad.token(op["id"])]
                need(
                    abs(e.dxf.rotation) < 1e-7,
                    "rotated selection requires local-axis review",
                )
                e.dxf.insert = op["new"][0]
                for axis, scale in zip("xyz", op["scale"]):
                    setattr(
                        e.dxf, axis + "scale", getattr(e.dxf, axis + "scale") * scale
                    )
            target = d / "model.dxf"
            doc.saveas(target)
            rd = d / "verify"
            rd.mkdir()
            out[k] = check(b, ad.read_cad(target, rd), d, "out")
            out[k]["cuts"] = ad.write_cuts(b, d)
        elif k == "su":
            from ..desktop.bridge import desktop_lock

            with desktop_lock():
                out[k] = su(d, src, a, b, ops)
        else:
            if k == "presentation":
                need(
                    tea_profile(a) and tea_profile(b),
                    "only the bundled tea setting has a detail-preserving mapping",
                )
            if k == "blend":
                inp = d / "in"
                inp.mkdir()
                check(a, readblend(inp, src), d, "in")
            proof = runblend(
                d,
                dict(
                    input=str(src),
                    steps=[ops],
                    before=digest(a),
                    after=digest(b),
                    tea_profile=tea_profile(b) if k == "presentation" else {},
                ),
            )
            out[k] = proof
            if k == "blend":
                rd = d / "verify"
                rd.mkdir()
                out["mesh_check"] = check(b, readblend(rd, d / "model.blend"), d, "out")
                need(load(rd / "blender.status.json")["ok"], "Blender audit failed")
        need(sha(src) == h, "source modified " + k)
    return out
