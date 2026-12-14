from .adapters import token, mesh_faces
from .geom import dump
import base64, hashlib, os, json
from pathlib import Path
import time
from ..desktop.sketchup import _res, _mesh_groups
from ..desktop.bridge import RPC

BuildError = RuntimeError


def _model_path(value):
    return (
        os.path.normcase(os.path.realpath(value))
        if isinstance(value, str) and value
        else None
    )


def _await_model_path(client, path, *, timeout=12.0):
    target = _model_path(path)
    deadline = time.monotonic() + timeout
    while True:
        info = _res(client.call("lifecycle.model_info"))
        if (
            isinstance(info, dict)
            and isinstance(info.get("path"), str)
            and _model_path(info["path"]) == target
            and info.get("modified") is False
        ):
            return info
        if time.monotonic() >= deadline:
            raise BuildError(f"活动模型未切换到 {path or '空白模型'}：{info!r}")
        time.sleep(0.2)


def _verify_reopened_model(client, skp, expected):
    status = _res(client.call("lifecycle.new", {}))
    if not isinstance(status, dict) or status.get("status") != "new_file_created":
        raise BuildError(f"保存后未确认切换到空白模型：{status!r}")
    _await_model_path(client, None)
    status = _res(client.call("lifecycle.open", {"path": skp.as_posix()}))
    if not isinstance(status, dict) or status.get("status") != "opened":
        raise BuildError(f"未确认从磁盘打开 {skp}：{status!r}")
    info = _await_model_path(client, str(skp))
    verify = _res(client.call("query.verify", {"expected_ids": expected}))
    found = verify.get("found") if isinstance(verify, dict) else None
    missing = verify.get("missing") if isinstance(verify, dict) else None
    if (
        not isinstance(found, list)
        or any(not isinstance(x, str) for x in found)
        or missing != []
        or sorted(found) != sorted(expected)
    ):
        raise BuildError(f"重开后预期对象核对失败：{verify!r}")
    return {
        "verified": True,
        "path": info["path"],
        "title": info.get("title"),
        "expected_ids_found": len(found),
        "scope": "对象 ID 与墙体洞口元数据",
    }


def su_read(client):
    # Only the top-level groups of linked models are accepted. No arbitrary executable metadata.
    rb = """
    require 'json'
    model=Sketchup.active_model
    raise 'Not an ArchFlow model' unless model.get_attribute('archflow','schema')=='archflow.mesh/1'
    results=model.entities.map do |g|
      raise 'Unlinked or hidden geometry' unless g.is_a?(Sketchup::Group) && g.visible? && g.layer.visible?
      raise 'Non-solid group' unless g.manifold?
      id=WishSuiteBridge::AI_ID.get(g)
      raise 'Missing id' unless id && g.get_attribute('archflow','af_id')
      tr=g.transformation
      mirrored=tr.xaxis.cross(tr.yaxis).dot(tr.zaxis)<0
      tris=[]
      g.entities.grep(Sketchup::Face).each do |face|
        mesh=face.mesh(0)
        mesh.polygons.each do |row|
          pts=row.map{|j| mesh.point_at(j.abs)}
          raise 'Non-triangle from Face.mesh' unless pts.length==3
          normal=(pts[1]-pts[0]).cross(pts[2]-pts[0])
          pts.reverse! if (normal.dot(face.normal)<0) != mirrored
          tris << pts.map{|pt| pt.transform(tr).to_a.map{|v| (v.to_f*25.4).round(6)}}
        end
      end
      [g.get_attribute('archflow','af_id'),g.get_attribute('archflow','kind'),g.get_attribute('archflow','material'),id,tris]
    end
    [JSON.generate(results)].pack('m0')
    """
    rows = client.ruby(rb)
    rows = json.loads(base64.b64decode(json.loads(rows)))
    parts = []
    for uid, kind, mat, code, tris in rows:
        if token(uid) != code:
            raise ValueError("SU 编号不匹配 " + uid)
        v, f = mesh_faces(tris)
        parts.append(dict(id=uid, kind=kind, material=mat, v=v, f=f))
    return parts


def sketchup(scene, out, expected, read_only=False):

    if not expected:
        raise ValueError("SU 需要明确指定已保存的当前 SKP 路径")
    with RPC() as c:
        current = _res(c.call("lifecycle.model_info"))
        if (
            not current.get("path")
            or Path(current["path"]).resolve() != Path(expected).resolve()
            or current.get("modified") is not False
        ):
            raise ValueError("当前 SU 路径不是预期文件或存在未保存修改，停止操作")
        if read_only:
            return su_read(c)
        reply = _res(c.call("lifecycle.new", {"discard_current": False}))
        if reply.get("status") != "new_file_created":
            raise RuntimeError("未建立新模型")
        _await_model_path(c, None)
        c.ruby(
            'm=Sketchup.active_model; m.entities.clear!; m.set_attribute("archflow","schema","archflow.mesh/1"); WishSuiteBridge::AI_ID.reset; true'
        )
        items = []
        props = []
        for p in scene["parts"]:
            key = token(p["id"])
            items.append((key, p["v"], p["f"], {"type": "af_part"}))
            props.append([key, p["id"], p["kind"], p["material"], p["color"]])
        for i in range(0, len(items), 16):
            batch = items[i : i + 16]
            results = _mesh_groups(c, batch, 34)
            if len(batch) != len(results) or any(
                not r["manifold"] or r["open_edges"] for r in results
            ):
                raise ValueError(
                    "SU 未闭合 "
                    + str(
                        [(a[0], b) for a, b in zip(batch, results) if not b["manifold"]]
                    )
                )
        data = base64.b64encode(json.dumps(props, ensure_ascii=False).encode()).decode()
        rb = (
            """
        require 'json'
        m=Sketchup.active_model
        rows=JSON.parse('%s'.unpack1('m').force_encoding('UTF-8'))
        rows.each do |key,uid,kind,mat,color|
          g=WishSuiteBridge::AI_ID.find(key)
          g.name=uid
          g.set_attribute('archflow','af_id',uid)
          g.set_attribute('archflow','kind',kind)
          g.set_attribute('archflow','material',mat)
          g.layer=m.layers.add('AF_'+kind)
          material=m.materials['AF_'+mat] || m.materials.add('AF_'+mat)
          material.color=Sketchup::Color.new(*color[1..-1].scan(/../).map{|h| h.hex})
          g.material=material
        end
        m.definitions.purge_unused
        m.materials.purge_unused
        m.layers.purge_unused
        m.active_view.zoom_extents
        true
        """
            % data
        )
        c.ruby(rb)
        skp = out / "model.skp"
        (out / "receipts").mkdir()
        job = _res(
            c.call(
                "quality.save.start",
                dict(path=skp.as_posix(), output_dir=(out / "receipts").as_posix()),
            )
        )
        saved = c.wait_job(job, timeout=180)
        if (
            saved.get("status") != "saved_requires_reopen_validation"
            or saved["sha256"] != hashlib.sha256(skp.read_bytes()).hexdigest()
        ):
            raise RuntimeError("SU 保存与回执不符")
        receipt = _verify_reopened_model(c, skp, [p[0] for p in props])
        receipt["sha256"] = saved["sha256"]
        dump(out / "sketchup.status.json", receipt)
        return su_read(c)
