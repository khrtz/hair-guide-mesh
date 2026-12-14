"""Render the Iris haircut on an original stylized bust and save all editable curves."""

import sys
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))
from embroidery import lay_pattern  # noqa: E402
from head_cage import Cage, bell, cornea, eye_point, perimeter, sheet  # noqa: E402
from head_cage import build as build_cage  # noqa: E402

from hair_guide_mesh.blender_addon import register  # noqa: E402
from hair_guide_mesh.styles import Paint, bob, flat, outline, recolor, rgba, toon  # noqa: E402

layer = None


def section(name):
    global layer
    layer = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(layer)


def obj(name, data):
    o = bpy.data.objects.new(name, data)
    layer.objects.link(o)
    return o


def surface(name, points, faces, mat, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    out = obj(name, data)
    data.materials.append(mat)
    for f in data.polygons:
        f.use_smooth = smooth
    return out


def grid(name, coords, mat):
    n = len(coords[0])
    return surface(
        name,
        [p for row in coords for p in row],
        [
            (j * n + i, j * n + i + 1, j * n + n + i + 1, j * n + n + i)
            for j in range(len(coords) - 1)
            for i in range(n - 1)
        ],
        mat,
    )


@lru_cache(None)
def pigment(name, base, shadow=False):
    p = Paint(name, base)
    vertex = p.node("VertexColor", -4, 1)
    vertex.layer_name = "Pigment"
    col = vertex.outputs["Color"]
    if shadow:
        light = p.node("BsdfDiffuse", -6, -1)
        rgb = p.node("ShaderToRGB", -5, -1)
        p.connect(rgb.inputs[0], light.outputs[0])
        tint = p.ramp(-3, -1, rgb.outputs[0], [(0, "ffe5dd"), (0.055, "ffe8e0"), (0.085, "ffffff")])
        col = p.mix(-1, 0, 1, col, tint)
        col.node.blend_type = "MULTIPLY"
    return p.finish(col)


def paint(o, rgb):
    attr = o.data.color_attributes.new(name="Pigment", type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", np.column_stack((rgb, np.ones(len(rgb)))).astype("f").ravel())
    return o


@lru_cache(None)
def color(code):
    return np.array(rgba(code)[:3])


def tint(base, code, f):
    return base + (color(code) - base) * min(max(f, 0), 1)


def complexion(x, z):
    a = abs(x)
    base = tint(color("fff0df"), "ffcbb8", 0.09 + 0.17 * a + 0.15 * abs(z))
    base = tint(base, "ff7c88", 0.39 * bell(a - 0.436, z + 0.260, 0.157, 0.075))
    base = tint(base, "ff8a92", 0.34 * bell(x, z + 0.323, 0.078, 0.039))
    base = tint(base, "d45365", 0.40 * bell(x, z + 0.494, 0.129, 0.041))
    base = tint(base, "ffa1a7", 0.34 * bell(a - 0.37, z + 0.16, 0.208, 0.060))
    base = tint(base, "c45471", 0.45 * bell(a - 0.401, z - 0.013, 0.187, 0.068))
    base = tint(base, "ffae99", 0.45 * max(0, z + 0.014))
    return tint(base, "f79085", 0.59 * max(0, (x - 0.44) * 5))


def head():
    section("01 · Head & skin")
    cage = build_cage()
    skin = pigment("Porcelain", "ffe5d9", True)
    colors = []
    for x, y, z in cage.points:
        tone = complexion(x, z) if y < -0.27 else color("ffcebc")
        if z < -0.55:
            tone = tint(
                tone,
                "eb887c",
                min(1, (-z - 0.55) * 6) * min(1, (y + 0.448) * 3.8) * (0.68 + 0.27 * sin(8 * x)),
            )
        if abs(x) > 0.68 and z < 0:
            tone = tint(tone, "f79187", 0.45)
        if y < -0.69:
            tone = tint(tone, "d57469", 0.48 * bell(x - 0.009, z + 0.323, 0.037, 0.02))
            tone = tint(tone, "ffffff", 0.62 * bell(x + 0.01, z + 0.273, 0.036, 0.028))
        colors.append(tone)
    for group, code in (
        ("Scapha", "ed9385"),
        ("Antihelix", "ffd5b8"),
        ("Concha", "eb8d82"),
        ("Bowl", "ca5d65"),
        ("Floor", "ae4956"),
    ):
        for tag in ("L", "R"):
            for index in cage.groups[f"Ear {tag} · {group}"]:
                _, y, z = cage.points[index]
                strength = 1 if group in {"Floor", "Bowl"} else min(1, max(0.09, (z + 0.273) * 9.5))
                colors[index] = tint(colors[index], code, strength)
    for k in cage.groups["Lip · 3"]:
        colors[k] = color("f8a79b")
    face = paint(surface("Head", cage.points, cage.faces, skin), colors)
    for code in ("28182c", "b87073", "702440", "bc6868"):
        face.data.materials.append(flat(code))
    for poly, index in zip(face.data.polygons, cage.material, strict=True):
        poly.material_index = index
    for name, group in cage.groups.items():
        face.vertex_groups.new(name=name).add(group, 1, "REPLACE")
    face.shape_key_add(name="Basis")
    for name, displacements in (("Smile", cage.smile), ("Blink", cage.blink)):
        key = face.shape_key_add(name=name, from_mix=False)
        key.value = 0
        for i, delta in displacements.items():
            key.data[i].co += Vector(delta)
    mod = face.modifiers.new("Skin · Catmull-Clark", "SUBSURF")
    mod.levels = 2
    mod.render_levels = 2
    outline(face, flat("512338"), 0.004)
    face.modifiers[-1].material_offset = 5
    face.data.shape_keys.key_blocks["Smile"].value = 0.28
    return face


def iris_atlas(side):
    """Paint both corneas in eye space. Highlights share a world-space key."""
    w, h = 768, 448
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    x = 0.099 + 0.494 * u
    z = -0.223 + 0.281 * v
    t = np.clip((x - 0.128) / 0.424, 0, 1)
    f = np.sin(np.pi * t)
    mid = -0.121 + 0.059 * t
    top = mid + 0.074 * f**0.75
    bottom = mid - 0.09 * f**0.91
    height = (top - z) / np.maximum(top - bottom, 0.001)
    a = (x - 0.322) / 0.107
    b = (z + 0.094) / 0.120
    r = np.hypot(a, b)
    phi = np.arctan2(b, a)

    def smooth(value):
        value = np.clip(value, 0, 1)
        return value * value * (3 - 2 * value)

    def mix(base, col, amt):
        target = color(col) if isinstance(col, str) else col
        return base + (target - base) * np.clip(amt, 0, 1)[..., None]

    def oval(dx, dz, rx, rz):
        return ((a - side * dx) / rx) ** 2 + ((b - dz) / rz) ** 2

    def dab(dx, dz, rx, rz):
        return smooth((1 - oval(dx, dz, rx, rz)) * 8)

    sclera = mix(color("fffcf6"), "edb0b1", abs((x - 0.337) * 4.76) ** 3)
    sclera = mix(sclera, "887290", 0.67 * smooth((0.25 - height) * 35))
    spokes = (
        0.45 + 0.23 * np.cos(44 * phi + 2 * r) + 0.19 * np.cos(71 * phi - 7 * r) + 0.13 * np.sin(123 * phi)
    )
    iris = mix(color("271736"), "30478a", smooth((0.535 - b) * 1.75))
    iris = mix(iris, "00cfc5", smooth((0.218 - b) * 1.47))
    iris = mix(iris, "9effe2", np.exp(-(((r - 0.698) / 0.144) ** 2)) * spokes * smooth(0.68 - b))
    iris = mix(iris, "fdffa9", np.exp(-oval(0.014, -0.71, 0.72, 0.171)) * (0.47 + 0.65 * spokes))
    iris = mix(iris, "227492", smooth((r - 0.741) * 11) * 0.72)
    iris = mix(iris, "1d1736", smooth((r - 0.821) * 9))
    pupil = np.hypot(a / 0.298, (b - 0.045) / 0.526)
    iris = mix(iris, "baefdf", np.exp(-(((pupil - 1.085) / 0.081) ** 2)) * smooth(0.32 - b))
    iris = mix(iris, "1e112e", smooth((1.06 - pupil) * 8))
    iris = mix(iris, "7954ca", np.exp(-oval(0, -0.309, 0.26, 0.185)) * 0.62)
    iris = mix(iris, "221632", smooth((0.24 - height) * 14) * 0.70)
    iris = mix(iris, "9d90e1", dab(0.27, 0.335, 0.29, 0.063) * 0.85)
    iris = mix(iris, "b6efff", np.exp(-oval(-0.5, 0.155, 0.33, 0.29)) * 0.33)
    iris = mix(iris, "ffffff", dab(-0.482, 0.155, 0.18, 0.135) + dab(-0.279, 0.011, 0.055, 0.043))
    star = np.sqrt(abs((a - side * 0.483) / 0.179)) + np.sqrt(abs((b + 0.354) / 0.244))
    iris = mix(iris, "ffffde", smooth((1.1 - star) * 8) + dab(0.48, -0.355, 0.061, 0.055))
    iris = mix(iris, "fff5b1", dab(-0.36, -0.545, 0.102, 0.034) + dab(0.661, -0.267, 0.057, 0.047))
    rgb = mix(sclera, iris, smooth((1 - r) * 54))
    img = bpy.data.images.new("Lagoon " + str(side), width=w, height=h, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.dstack((rgb, np.ones((h, w)))).astype("f").ravel())
    img.pack()
    return img


def eye(s, face):
    section("02 · Eye " + ("L" if s > 0 else "R"))
    # A single UV patch behind the eyelids with a packed procedural texture.
    rows = []
    for z in np.linspace(-0.223, 0.058, 15):
        row = []
        for x in np.linspace(0.099, 0.593, 25):
            t = min(1, max(0, (x - 0.128) / 0.424))
            hi, lo = eye_point(t, True)[1], eye_point(t, False)[1]
            inset = max(z - hi, lo - z, 0) * 0.69 + max(0.128 - x, x - 0.552, 0) * 2.1
            row.append((s * x, cornea(x, z) + inset, z))

        rows.append(row)
    tex = Paint("Lagoon", "21cfd1")
    node = tex.node("TexImage", -1, 0)
    node.image = iris_atlas(s)
    node.extension = "EXTEND"
    globe = grid("Iris · tidal glass", rows, tex.finish(node.outputs[0]))
    if s < 0:
        globe.data.flip_normals()
    uv = globe.data.uv_layers.new()
    for corner in globe.data.loops:
        row, col = divmod(corner.vertex_index, 25)
        uv.uv[corner.index].vector = (col / 24, row / 14)
    globe.modifiers.new("Cornea", "SUBSURF").levels = 1
    # The wing grows from the outer canthus, shared by both eyelids.
    # This end of the seam stays fixed through the blink.
    tag = "L" if s > 0 else "R"
    root = face.vertex_groups[f"Lid {tag} · 2"]
    edge = [v.co for v in face.data.vertices if any(g.group == root.index for g in v.groups)]
    anchor = edge[12]
    wing = grid(
        "Outer lash",
        [
            [anchor + Vector((s * x, y, z)) for x, y, z in row]
            for row in (
                [
                    (-0.079, -0.06, 0.015),
                    (-0.029, -0.018, -0.002),
                    (0.005, 0.002, 0.015),
                    (0.044, 0.028, 0.048),
                ],
                [
                    (-0.065, -0.049, 0.001),
                    (-0.029, -0.029, -0.017),
                    (0.001, -0.009, -0.005),
                    (0.045, 0.027, 0.047),
                ],
                [
                    (-0.052, -0.045, -0.007),
                    (-0.023, -0.024, -0.023),
                    (0.009, -0.001, -0.011),
                    (0.046, 0.026, 0.046),
                ],
            )
        ],
        flat("28182c"),
    )
    if s > 0:
        wing.data.flip_normals()
    wing.modifiers.new("Taper", "SUBSURF").levels = 2
    # Fit a brow ribbon to the evaluated skin, including sculpt edits.
    rows = []
    for d in [-1, 1]:
        row = []
        for t in np.linspace(0, 1, 18):
            x = s * (0.151 + 0.392 * t)
            z = 0.116 + 0.035 * sin(pi * t) - 0.029 * t + d * 0.012 * (0.09 + sin(pi * t) ** 0.67)
            row.append((x, sheet(x, z) - 0.012, z))
        rows.append(row)
    brow = grid("Brow", rows, flat("57324b"))
    if s < 0:
        brow.data.flip_normals()
    wrap = brow.modifiers.new("Brow follows skin", "SHRINKWRAP")
    wrap.target = face
    wrap.wrap_mode = "ON_SURFACE"
    wrap.offset = 0.004


def outfit():
    """The collar, piping, contrast panels and inset clasp share one skin."""
    section("03 · Observatory uniform")
    cloth = toon("Midnight twill", [(0, "161328"), (0.21, "252240"), (0.43, "332e54"), (0.913, "47456e")])
    ivory = toon("Lunar satin", [(0, "646589"), (0.28, "b1b7d1"), (0.51, "ece8f4"), (0.8, "fff9eb")])
    seam = toon("Binding", [(0, "0d1325"), (0.38, "191933"), (0.7, "262340")])
    gold = toon("Brushed brass", [(0, "884253"), (0.185, "d49665"), (0.48, "ffd48c"), (0.78, "fff2c5")])
    sea = toon("Lining", [(0, "0b3352"), (0.26, "195d7a"), (0.55, "159799"), (0.85, "46e2c3")])
    glass = toon("Lagoon inlay", [(0, "152455"), (0.24, "1d6994"), (0.43, "39cdc6"), (0.82, "deffdd")])
    # Height, width, depth, chest relief and dip along the front opening.
    rows = [
        (-2.34, 1.268, 0.651, 0.104, 0),
        (-2.31, 1.269, 0.651, 0.106, 0),
        (-2.118, 1.27, 0.63, 0.11, 0),
        (-1.922, 1.25, 0.589, 0.085, 0),
        (-1.74, 1.226, 0.549, 0.062, -0.028),
        (-1.627, 1.206, 0.516, 0.04, -0.035),
        (-1.532, 1.174, 0.476, 0.021, -0.048),
        (-1.443, 1.111, 0.446, 0.013, -0.053),
        (-1.373, 1.012, 0.421, 0.009, -0.044),
        (-1.311, 0.877, 0.397, 0.008, -0.054),
        (-1.269, 0.627, 0.377, 0.004, -0.059),
        (-1.22, 0.436, 0.345, 0, -0.06),
        (-1.17, 0.336, 0.313, 0, -0.053),
        (-1.149, 0.311, 0.289, 0, -0.048),
        (-1.131, 0.309, 0.287, 0, -0.048),
        (-1.114, 0.296, 0.275, 0, -0.041),
        (-1.05, 0.269, 0.248, 0, -0.027),
        (-0.965, 0.259, 0.229, 0, -0.018),
        (-0.948, 0.266, 0.238, 0, -0.018),
        (-0.932, 0.264, 0.237, 0, -0.018),
        (-0.925, 0.257, 0.229, 0, -0.018),
    ]
    # Tight paired strips carry the piping over the shoulder without
    # separate overlapping ribbons. Change panel angles to tailor the cut.
    angles = [
        0,
        0.082,
        0.168,
        0.217,
        0.239,
        0.266,
        0.281,
        0.524,
        0.559,
        0.577,
        0.598,
        0.72,
        1.026,
        1.174,
        1.2,
        1.21,
        1.38,
        1.59,
        1.79,
        2.03,
        2.25,
        2.48,
        2.73,
        2.96,
        pi,
    ]
    shell = Cage()
    ids = {}

    def vertex(i, j):
        if i == 24:
            i = -24
        if (i, j) not in ids:
            z, w, d, full, dip = rows[j]
            f = abs(i)
            a = angles[f]
            roll = sin(pi * min(1, j / 13)) ** 2
            a += roll * 0.174 * bell(a - 0.68, 0, 0.458, 1)
            a += 0.103 * (1 - min(1, j / 13)) * sin(2 * a)
            a += 0.24 * max(0, (j - 11) / 9) * sin(2 * a)
            ridge = (0.018 if f in (4, 5, 9, 10, 14, 15) else 0) * min(1, (20 - j) * 0.21)
            z += dip * max(0, cos(a)) ** 4 + 0.029 * roll * sin(a) ** 4
            y = 0.07 - (d + ridge) * cos(a) - full * bell(a - 0.448, 0, 0.39, 1)
            y += 0.044 * max(0, -cos(a)) ** 3 * min(1, j / 14)
            x = (w + ridge) * sin(a) * (-1 if i < 0 else 1)
            ids[i, j] = shell.point((x, y, z))
        return ids[i, j]

    for j in range(len(rows) - 1):
        for i in range(-24, 24):
            f = i if i >= 0 else -i - 1
            if 4 <= j < 8 and f < 2:
                continue
            slot = 0
            if j < 13:
                if f in (3, 5, 8, 14):
                    slot = 2
                if f in (4, 9):
                    slot = 3
                if f == 7:
                    slot = 4
                if f in (6,):
                    slot = 1
                if f == 13 or f == 15:
                    slot = 4
                if j == 9 and f >= 10:
                    slot = 4
                if j == 8 and f >= 10:
                    slot = 2
            elif j in (13, 18):
                slot = 3
            elif j == 14:
                slot = 4
            elif f in (2, 3):
                slot = 2
            shell.quad((vertex(i, j), vertex(i + 1, j), vertex(i + 1, j + 1), vertex(i, j + 1)), slot)

    outer = [vertex(i, j) for i, j in perimeter(-2, 2, 6)]
    border = outer
    first = len(shell.points)
    for w, h, d, slot in [
        (0.151, 0.143, 0.002, 2),
        (0.126, 0.141, 0.01, 2),
        (0.113, 0.134, 0.049, 3),
        (0.097, 0.125, 0.061, 3),
        (0.081, 0.112, 0.05, 2),
        (0.077, 0.103, 0.069, 5),
        (0.036, 0.061, 0.115, 5),
    ]:
        rim = []
        for k in range(16):
            a = k * pi / 8
            f = 1 - 0.292 * abs(sin(2 * a))
            x, z = -w * f * cos(a), -h * f * sin(a)
            rim.append(shell.point((x, -0.431 + 0.524 * z - d + 0.065 * x * x, -1.573 + z)))
        shell.bridge(outer, rim, slot)
        outer = rim
    shell.cap(outer[2:] + outer[:2], 5)
    coat = surface("Mantle", shell.points, shell.faces, cloth)
    for mat in (ivory, seam, gold, sea, glass):
        coat.data.materials.append(mat)
    for poly, index in zip(coat.data.polygons, shell.material, strict=True):
        poly.material_index = index
    lay_pattern(coat, ids, border, range(first, len(shell.points)), (ivory, cloth, seam))
    coat.modifiers.new("Tailoring", "SUBSURF").levels = 2
    hem = coat.modifiers.new("Turned edges", "SOLIDIFY")
    hem.thickness = 0.009
    hem.offset = -1
    hem.material_offset_rim = 2
    return coat


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    register()
    pigment.cache_clear()
    face = head()
    eye(-1, face)
    eye(1, face)
    outfit()
    section("05 · Studio")
    key = obj("Window", bpy.data.lights.new("Key", "SUN"))
    key.rotation_euler = Vector((0.42, 1, -0.68)).to_track_quat("-Z", "Y").to_euler()
    key.data.energy = 3
    key.data.angle = 0.078
    guides = bob(bpy.context)
    # Visibility switches for the three shapes to judge before adding details.
    parent = guides[0].parent.users_collection[0]
    layers = {}
    for label in ("A · Foundation", "B · Silhouette", "C · Accents"):
        layers[label[0]] = bpy.data.collections.new(label)
        parent.children.link(layers[label[0]])
    for curve in guides:
        role = curve.name.split(" · ")[1]
        if role in {"Nape", "Underlayer", "Parting"}:
            target = layers["A"]
        elif role in {"Crown", "Cheek", "Temple", "Ribbon", "Outer flick", "Countercurve", "Fringe"}:
            target = layers["B"]
        else:
            target = layers["C"]
        for item in (curve, curve["hgm_preview"]):
            target.objects.link(item)
            parent.objects.unlink(item)
    scene = bpy.context.scene
    for o in bpy.context.selected_objects:
        o.select_set(False)
    guides[-6].select_set(True)
    bpy.context.view_layer.objects.active = guides[-6]
    camera = obj("Studio", bpy.data.cameras.new("Studio"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.36
    scene.camera = camera
    scene.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) else "BLENDER_EEVEE_NEXT"
    scene.view_settings.view_transform = "Standard"
    scene.eevee.taa_render_samples = 48
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 1536
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("Paper")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    bg = tree.nodes.get("Background")
    path = tree.nodes.new("ShaderNodeLightPath")
    path.location = (-740, 0)
    tree.links.new(path.outputs["Is Camera Ray"], bg.inputs[1])
    tex = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    tex.location = (-920, 410)
    split.location = (-680, 410)
    ramp.location = (-447, 410)
    ramp.color_ramp.elements[0].color = rgba("f4edf3")
    ramp.color_ramp.elements[1].color = rgba("8eabc9")
    tree.links.new(tex.outputs["Window"], split.inputs[0])
    tree.links.new(split.outputs["Y"], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], bg.inputs[0])
    print("Built", len(guides), "guides")
    return scene, guides


def build(out):
    out.mkdir(exist_ok=True, parents=True)
    scene, guides = setup()
    camera = scene.camera
    for name, a in [("back", pi), ("side", 1.48), ("turn", 0.60), ("front", 0)]:
        camera.location = (8 * sin(a), -8 * cos(a), 0.21)
        camera.rotation_euler = (Vector((0, 0, -0.252)) - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
            space.region_3d.view_location = (0, 0, -0.252)
            space.region_3d.view_distance = 5.7
            space.region_3d.view_perspective = "ORTHO"
            space.show_region_ui = True
            space.shading.color_type = "MATERIAL"
            space.shading.type = "RENDERED"
            space.overlay.show_overlays = False
            space.overlay.show_floor = False
            space.overlay.show_extras = False
    scene.render.filepath = "//renders/iris_"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "hair-workshop.blend"), compress=True)
    assert recolor(guides[0], "moon") == len(guides)
    camera.location = (2.55, -7.55, 0.75)
    camera.rotation_euler = (Vector((0, 0, -0.195)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out / "moon.png")
    bpy.ops.render.render(write_still=True)
    scene.hgm_settings.palette = "moon"
    camera.data.ortho_scale = 2.84
    camera.location = (1.955, -8, 0.343)
    camera.rotation_euler = (Vector((-0.076, 0, -0.23)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.rotation_euler.rotate_axis("Z", -0.075)
    scene.render.filepath = str(out / "portrait.png")
    bpy.ops.render.render(write_still=True)
    scene.render.filepath = "//renders/moon_"
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "hair-moon.blend"), compress=True)
    camera.data.ortho_scale = 3.59
    assert recolor(guides[0], "ember") == len(guides)
    camera.location = (-3.2, -7.45, 0.15)
    camera.rotation_euler = (Vector((0, 0, -0.252)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out / "ember.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
