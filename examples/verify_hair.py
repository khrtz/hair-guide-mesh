"""Open the saved Iris workbook, then run this smoke test in background mode."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
sys.path.insert(0, args[0] if args else str(Path(__file__).resolve().parents[1] / "src"))
from hair_guide_mesh import register, unregister  # noqa: E402
from hair_guide_mesh.blender_addon import pick_guide, update_preview  # noqa: E402

register()
ctx = bpy.context
curves = [o for o in ctx.scene.objects if o.get("hgm_local")]
assert len(curves) == 87
initial = ctx.scene.hgm_settings.palette
assert initial in {"iris", "moon"}
assert ctx.scene.objects["Head"].data.color_attributes["Pigment"].domain == "POINT"
assert len([o for o in ctx.scene.objects if o.name.startswith("Iris · tidal glass")]) == 2
assert all(not img.filepath or img.packed_file for img in bpy.data.images if img.source == "FILE")


def check_intersections(data):
    vertices = [tuple(v.co) for v in data.vertices]
    faces = [tuple(f.vertices) for f in data.polygons]
    tree = BVHTree.FromPolygons(vertices, faces)
    overlaps = [(a, b) for a, b in tree.overlap(tree) if a < b and set(faces[a]).isdisjoint(faces[b])]
    assert not overlaps, (data.name, len(overlaps), overlaps[:3])


head = ctx.scene.objects["Head"]
assert all(len(f.vertices) == 4 for f in head.data.polygons)
check_intersections(head.data)
check_intersections(ctx.scene.objects["Mantle"].data)
keys = head.data.shape_keys.key_blocks
head.modifiers["Contour"].show_viewport = False
# Check the skin itself, excluding the backface outline shell.
for smile, blink in ((0, 0), (1, 0), (0, 0.5), (0, 1), (1, 1)):
    keys["Smile"].value = smile
    keys["Blink"].value = blink
    ctx.view_layer.update()
    evaluated = head.evaluated_get(ctx.evaluated_depsgraph_get())
    check_intersections(evaluated.data)
keys["Smile"].value = 0.28
keys["Blink"].value = 0
head.modifiers["Contour"].show_viewport = True
ctx.view_layer.update()
print("Cage and five subdivided expressions checked")


def first_hit(start, direction):
    hit, _, _, _, item, _ = ctx.scene.ray_cast(
        ctx.evaluated_depsgraph_get(), Vector(start), Vector(direction)
    )
    assert hit, start
    return item.original


# Probe the saved composition before changing any of the guides.
for dx in (-0.02, 0, 0.02):
    for dy in (-0.02, 0, 0.02):
        assert first_hit((dx, 0.1 + dy, 3), (0, 0, -1)).get("hgm_guide")
    assert first_hit((dx, 3, -0.99), (0, -1, 0)).name == "Mantle"
    assert first_hit((3, dx, -0.16), (-1, 0, 0)) == head
for tag in ("L", "R"):
    for group in ("Helix", "Antihelix", "Concha", "Floor"):
        assert head.vertex_groups.get(f"Ear {tag} · {group}") is not None
mantle = ctx.scene.objects["Mantle"].data
uv = mantle.uv_layers["Mantle · Back seam"].uv
assert bpy.data.images["Iris · Celestial embroidery"].packed_file
assert sum(edge.use_seam for edge in mantle.edges) == 20
for tri in mantle.loop_triangles:
    a, b, c = (uv[i].vector for i in tri.loops)
    assert abs((b - a).cross(c - a)) > 1e-9, tri.index
print("Crown, collar, tucked side and packed mantle UV checked")
for guide in curves:
    cfg = guide.hgm_style
    preview = guide["hgm_preview"]
    assert preview.parent == guide and cfg.samples == 48 and cfg.sides == 16
    data = preview.data
    assert data.materials[0]["hgm_palette"] == initial
    assert len(data.vertices) == cfg.samples * cfg.sides
    assert len(data.polygons) == (cfg.samples - 1) * cfg.sides + 2
    assert len(data.edges) == len(data.vertices) + len(data.polygons) - 2
    assert all(len(p.vertices) == 4 for p in list(data.polygons)[:-2])
    assert not data.validate(verbose=True)
    assert len(data.uv_layers[0].uv) == len(data.loops)
guide = pick_guide(ctx, Vector((0, -4, 0.52)), Vector((0, 1, 0)))
assert guide and guide == ctx.object
other = next(c for c in curves if c != guide)
width = other.hgm_style.middle
guide.hgm_style.middle *= 1.2
preview = guide["hgm_preview"]
mat = preview.data.materials[0]
assert update_preview(ctx, guide)[0] == preview
assert preview.data.materials[0] == mat and other.hgm_style.middle == width
for palette in ["moon", "iris", "ember"]:
    ctx.scene.hgm_settings.palette = palette
    assert bpy.ops.hgm.recolor() == {"FINISHED"}
    assert all(c["hgm_preview"].data.materials[0]["hgm_palette"] == palette for c in curves)
assert bpy.ops.hgm.editable_copy() == {"FINISHED"}
assert ctx.object.data != preview.data and preview.hide_render
assert bpy.ops.hgm.bob() == {"FINISHED"} and len(ctx.object.children) == 87
print("Hair workbook OK: 87 guides, UV, quad rings, ray pick, rebuild, palette, mesh copy and preset")
unregister()
