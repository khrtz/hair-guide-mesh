"""Render unadorned forms and the actual control edges in a temporary Blender session."""

import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
root.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
camera = scene.camera
head = scene.objects["Head"]
scene.render.resolution_x = scene.render.resolution_y = 960
scene.eevee.taa_render_samples = 32


def render(name, angle, scale=2.26, z=0.015):
    camera.data.ortho_scale = scale
    camera.location = (8 * sin(angle), -8 * cos(angle), z)
    camera.rotation_euler = (Vector((0, 0, z)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(root / (name + ".png"))
    bpy.ops.render.render(write_still=True)


camera.data.ortho_scale = 2.85
camera.location = (0, 0, 8)
camera.rotation_euler = (0, 0, 0)
scene.render.filepath = str(root / "above.png")
bpy.ops.render.render(write_still=True)
render("reverse", -0.67, 3.36, -0.252)
keys = head.data.shape_keys.key_blocks
for name in ("Smile", "Blink"):
    keys[name].value = 1
    render(name.lower(), 0.16, 2.53, -0.124)
    keys[name].value = 0
bpy.data.collections["Iris · Hair"].hide_render = True
render("face", 0.32, 1.93, -0.066)
render("ear", 1.19, 1.82, -0.13)
for item in scene.objects:
    if item != head and item.type in {"CURVE", "MESH"}:
        item.hide_render = True
head.modifiers["Contour"].show_render = False
bg = scene.world.node_tree.nodes.get("Background")
scene.world.node_tree.links.remove(bg.inputs[1].links[0])
bg.inputs[1].default_value = 0.61
clay = bpy.data.materials.new("Warm clay")
clay.use_nodes = True
bsdf = clay.node_tree.nodes.get("Principled BSDF")
bsdf.inputs[0].default_value = (0.735, 0.68, 0.63, 1)
bsdf.inputs["Roughness"].default_value = 0.72
for i in range(len(head.data.materials)):
    head.data.materials[i] = clay
render("clay", 0.59)
render("section", pi / 2)
render("plain", 0)
head.modifiers["Skin · Catmull-Clark"].show_render = False
# Draw straight, unmodified cage edges. Colored loops exactly match vertex groups.
palette = [
    ("Grid", (0.026, 0.042, 0.079, 1)),
    ("Lid", (0.009, 0.285, 0.342, 1)),
    ("Lip", (0.76, 0.077, 0.038, 1)),
    ("Jaw", (0.677, 0.273, 0.014, 1)),
]
lines = []
for label, col in palette:
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    tree = mat.node_tree
    em = tree.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = col
    tree.links.new(em.outputs[0], tree.nodes.get("Material Output").inputs[0])
    path = bpy.data.curves.new(label, "CURVE")
    path.dimensions = "3D"
    path.bevel_depth = 0.00108 if label == "Grid" else 0.00235
    path.bevel_resolution = 1
    path.materials.append(mat)
    scene.collection.objects.link(bpy.data.objects.new(label, path))
    lines.append(path)
data = head.data
for edge in data.edges:
    a, b = (data.vertices[i] for i in edge.vertices)
    common = {g.group for g in a.groups} & {g.group for g in b.groups}
    index = 0
    for g in common:
        name = head.vertex_groups[g].name
        if name.startswith("Lid") and name.endswith(("1", "3")):
            index = 1
        elif name.startswith("Lip") and name.endswith(("1", "3")):
            index = 2
        elif name.startswith("Jaw") and name.endswith(("5", "6", "7")):
            index = 3
    spline = lines[index].splines.new("POLY")
    spline.points.add(1)
    for pt, v in zip(spline.points, (a, b)):
        pt.co = (*(v.co + v.normal * 0.00125), 1)
render("cage", 0.37, 1.93, -0.127)
render("loops", 0, 1.66, -0.195)
