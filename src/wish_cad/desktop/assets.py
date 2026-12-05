"""Place packaged textures and reusable SketchUp components through the suite bridge."""

from base64 import b64encode
import json

from ..assets import DIRECTORY, FURNITURE


def _run(bridge, payload, operation):
    encoded = b64encode(json.dumps(payload, ensure_ascii=False).encode()).decode("ascii")
    data = f'require "base64"; p = JSON.parse(Base64.strict_decode64("{encoded}").force_encoding("UTF-8"))'
    return bridge.ruby(data + "\n" + operation)


def texture(bridge, name, entry):
    filename, _, tile = entry
    _run(bridge, {"name": name, "path": str(DIRECTORY / filename), "tile": tile}, """
mat = Sketchup.active_model.materials[p.fetch('name')]
mat.texture = p.fetch('path')
mat.texture.size = p.fetch('tile').map { |distance| distance.mm }
true
""")


def place(bridge, box):
    filename, title, _ = FURNITURE[box.asset]
    _run(bridge, {"asset": box.asset, "path": str(DIRECTORY / filename), "id": box.id,
                  "title": title, "name": box.name, "origin": box.origin(),
                  "size": box.size, "rotation": box.rotation}, """
model = Sketchup.active_model
definitions = model.definitions
definition = definitions.find { |d| d.get_attribute('wish_assets', 'asset') == p.fetch('asset') }
unless definition
  definition = definitions.load(p.fetch('path'))
  definition.name = p.fetch('title')
  definition.set_attribute('wish_assets', 'asset', p.fetch('asset'))
end
bounds = definition.bounds
widths = [bounds.width, bounds.height, bounds.depth]
raise 'Furniture component has empty bounds' unless widths.all? { |width| width > 0 }
scale = p.fetch('size').zip(widths).map { |limit, width| limit.mm / width }.min
origin = Geom::Point3d.new(*p.fetch('origin').map { |distance| distance.mm })
translation = Geom::Transformation.translation(origin.to_a)
rotation = Geom::Transformation.rotation(ORIGIN, Z_AXIS, p.fetch('rotation').degrees)
scaling = Geom::Transformation.scaling(scale)
normalize = Geom::Transformation.translation(bounds.min.vector_to(ORIGIN))
instance = model.entities.add_instance(definition, translation * rotation * scaling * normalize)
instance.name = p.fetch('name')
WishSuiteBridge::AI_ID.set(instance, p.fetch('id'))
true
""")


def verify(bridge, furniture, textures):
    counts = _run(bridge, {"furniture": furniture, "textures": textures}, """
model = Sketchup.active_model
furniture = p.fetch('furniture')
textures = p.fetch('textures')
missing = furniture.reject { |id| WishSuiteBridge::AI_ID.find(id).is_a?(Sketchup::ComponentInstance) }
missing += textures.reject { |name| model.materials[name]&.texture }
raise "Missing furniture components or textures after reopen: #{missing.join(', ')}" unless missing.empty?
[furniture.size, textures.size]
""")
    component_count, texture_count = json.loads(counts)
    return {"furniture_components": component_count, "textures": texture_count}
