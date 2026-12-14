"""Open the saved Iris workbook, then run this smoke test in background mode."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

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
