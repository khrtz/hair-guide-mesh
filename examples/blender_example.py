"""Create an original stylized head and editable guide curves in Blender 5.1."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from hair_guide_mesh.blender_addon import create_guide, register, update_preview  # noqa: E402


def material(name, color):
    shader = bpy.data.materials.new(name)
    shader.diffuse_color = (*color, 1)
    shader.use_nodes = True
    shader.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (*color, 1)
    return shader


def sphere(name, location, scale, shader):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(shader)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def build(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    register()
    skin = material("Porcelain", (0.74, 0.45, 0.39))
    sweater = material("Ocean knit", (0.045, 0.21, 0.22))
    dark = material("Eye ink", (0.065, 0.028, 0.023))
    hair = material("Chestnut", (0.19, 0.065, 0.047))
    hair_alt = material("Copper", (0.30, 0.105, 0.064))
    sphere("Head", (0, 0, 0.14), (0.36, 0.32, 0.51), skin)
    sphere("Neck", (0, 0.015, -0.38), (0.15, 0.14, 0.22), skin)
    sphere("Bust", (0, 0.044, -0.70), (0.52, 0.30, 0.31), sweater)
    sphere("Hair cap", (0, 0.08, 0.38), (0.365, 0.32, 0.38), hair)
    for side in (-1, 1):
        sphere("Ear", (side * 0.33, -0.022, 0.12), (0.085, 0.055, 0.125), skin)
        sphere("Eye", (side * 0.13, -0.302, 0.16), (0.050, 0.023, 0.082), dark)
    sphere("Nose", (0, -0.31, 0.045), (0.044, 0.037, 0.044), skin)
    sphere("Mouth", (0, -0.27, -0.12), (0.053, 0.014, 0.015), dark)

    specs = json.loads((HERE / "guides.json").read_text(encoding="utf-8"))["guides"]
    scene = bpy.context.scene
    guide_collection = bpy.data.collections.new("Editable Guide Curves")
    scene.collection.children.link(guide_collection)
    guides = []
    for i, spec in enumerate(specs):
        curve = create_guide(bpy.context, spec["points"])
        curve.name = f"Editable Guide {i + 1:02d}"
        guide_collection.objects.link(curve)
        for collection in list(curve.users_collection):
            if collection != guide_collection:
                collection.objects.unlink(curve)
        config = scene.hgm_settings
        config.root, config.middle, config.tip = spec["widths"]
        config.twist = spec["twist_degrees"]
        mesh, count = update_preview(bpy.context, curve)
        mesh.data.materials.append(hair_alt if i in (1, 3, 5) else hair)
        if i == 0:
            # A second build must replace the existing mesh and keep its material.
            config.middle *= 1.12
            rebuilt, faces = update_preview(bpy.context, curve)
            assert mesh is rebuilt and faces == count and rebuilt.data.materials[0] == hair
        guides.append(curve)

    assert len(guides) == 6
    bpy.ops.object.select_all(action="DESELECT")
    guides[0].select_set(True)
    bpy.context.view_layer.objects.active = guides[0]
    config = scene.hgm_settings
    config.root, config.middle, config.tip = specs[0]["widths"]
    config.middle *= 1.12
    config.twist = specs[0]["twist_degrees"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_rotation = Vector((0, 1, 0)).to_track_quat("-Z", "Y")
                space.region_3d.view_location = (0, 0, -0.1)
                space.region_3d.view_distance = 3.3
                space.region_3d.view_perspective = "ORTHO"
                space.show_region_ui = True
                space.shading.color_type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(output.with_suffix(".blend")))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.hide_select = False
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(output.with_suffix(".glb")), export_format="GLB", export_apply=True, use_selection=True
    )


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(arguments) != 1:
        raise SystemExit("provide an output basename after --")
    build(Path(arguments[0]).resolve())
