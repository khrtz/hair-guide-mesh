"""Render the Iris haircut on an original stylized bust and save all editable curves."""

import sys
from math import cos, exp, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from hair_guide_mesh.blender_addon import register  # noqa: E402
from hair_guide_mesh.styles import Paint, bob, flat, outline, recolor, toon  # noqa: E402


def obj(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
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


def stroke(name, coords, mat, r=0.01, widths=None, closed=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = r
    data.resolution_u = 8
    data.bevel_resolution = 2
    data.use_fill_caps = True
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(coords) - 1)
    spline.use_cyclic_u = closed
    for i, (pt, xyz) in enumerate(zip(spline.bezier_points, coords)):
        pt.co = xyz
        pt.handle_left_type = pt.handle_right_type = "AUTO"
        pt.radius = widths[i] if widths else 1
    data.materials.append(mat)
    return obj(name, data)


def rings(name, profile, mat, n=64, nose=False):
    points = []
    for z, w, d, y in profile:
        for i in range(n):
            a = i * tau / n
            x = w * sin(a)
            bump = 0
            if nose and cos(a) > 0:
                bump = 0.075 * exp(-(((z + 0.29) / 0.096) ** 2) - (x / 0.085) ** 2)
            points.append((x, y - d * cos(a) - bump, z))
    faces = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(len(profile) - 1)
        for i in range(n)
    ]
    faces.extend([tuple(reversed(range(n))), tuple(range(len(points) - n, len(points)))])
    return surface(name, points, faces, mat)


def orb(name, x, y, z, w, d, h, mat):
    return (
        rings(
            name,
            [(z + h * sin(a), w * cos(a), d * cos(a), y) for a in [(j - 10) * pi / 20.1 for j in range(21)]],
            mat,
            32,
        )
        if x == 0
        else displaced(orb(name, 0, y, z, w, d, h, mat), x)
    )


def displaced(item, x):
    item.location.x = x
    return item


def star(x, y, z, r, mat, tilt=0):
    pts = [
        (x + r * k * cos(a), y, z + 1.36 * r * k * sin(a))
        for i in range(8)
        for a, k in [(tilt + i * pi / 4, 1 if i % 2 == 0 else 0.32)]
    ]
    return surface("Star", pts, [tuple(range(8))], mat, False)


def portrait():
    ink, deep = flat("221830"), flat("2a193a")
    clear = flat("fffaf0")
    skin = Paint("Apricot", "ffe1c6")
    sep = skin.node("SeparateXYZ", -3, 0)
    skin.connect(sep.inputs[0], skin.node("TexCoord", -4, 0).outputs["Object"])
    mask = skin.math(
        "ADD", -1.9, 0, sep.outputs["X"], skin.math("MULTIPLY", -2, -1.15, sep.outputs["Z"], -0.27)
    )
    peach = skin.finish(
        skin.ramp(-0.65, 0, mask, [(0, "ffe4cc"), (0.60, "ffdec0"), (0.607, "faaf99"), (0.65, "ee8c84")])
    )
    gold = toon("Sunlight", [(0, "b3533e"), (0.16, "f69752"), (0.44, "ffdc80"), (0.81, "fff4c6")])
    fabric = toon("Twill", [(0, "181530"), (0.20, "29264b"), (0.60, "494270")])
    trim = flat("ffc469")
    rose = flat("cf646c")
    mint = flat("3ae6c5")
    head = rings(
        "Head",
        [
            (-0.783, 0.045, 0.10, -0.28),
            (-0.755, 0.135, 0.214, -0.244),
            (-0.692, 0.247, 0.35, -0.184),
            (-0.59, 0.417, 0.452, -0.121),
            (-0.475, 0.548, 0.54, -0.071),
            (-0.390, 0.623, 0.61, -0.026),
            (-0.338, 0.65, 0.65, -0.01),
            (-0.298, 0.67, 0.66, -0.005),
            (-0.245, 0.693, 0.67, 0),
            (-0.16, 0.716, 0.68, 0),
            (-0.04, 0.73, 0.70, 0),
            (0.13, 0.75, 0.71, 0),
            (0.31, 0.766, 0.72, 0),
            (0.55, 0.725, 0.69, 0.02),
            (0.86, 0.535, 0.52, 0.025),
            (1.03, 0.19, 0.26, 0.02),
        ],
        peach,
        96,
        True,
    )
    outline(head, ink, 0.008)
    rings(
        "Neck",
        [(-1.24, 0.33, 0.25, 0.10), (-0.91, 0.249, 0.24, 0.092), (-0.51, 0.235, 0.24, 0.09)],
        flat("ed937e"),
    )
    bust = rings(
        "Mantle",
        [
            (-1.61, 1.24, 0.59, 0.13),
            (-1.44, 1.15, 0.555, 0.12),
            (-1.36, 1.04, 0.51, 0.11),
            (-1.25, 0.63, 0.44, 0.105),
            (-1.16, 0.38, 0.36, 0.10),
            (-0.98, 0.345, 0.34, 0.10),
        ],
        fabric,
    )
    outline(bust, ink, 0.014)
    for h, w in [(-1.028, 0.35), (-1.084, 0.363)]:
        stroke(
            "Gold edge",
            [(w * sin(a), 0.10 - w * cos(a), h) for a in [i * tau / 24 for i in range(24)]],
            gold,
            0.009,
            closed=True,
        )
    gem = orb("Gem", 0, -0.479, -1.297, 0.153, 0.087, 0.156, gold)
    outline(gem, ink, 0.012)
    orb("Opal", 0, -0.54, -1.297, 0.10, 0.046, 0.11, deep)
    star(0, -0.59, -1.297, 0.066, mint)
    for s in [-1, 1]:
        stroke("Seam", [(0, -0.459, -1.31), (s * 0.45, -0.44, -1.47), (s * 0.85, -0.325, -1.60)], trim, 0.012)
        orb("Ear", 0.716 * s, 0, -0.24, 0.125, 0.085, 0.197, flat("ec9984"))

        # Eye patches are laid on the front of the cheek instead of floating flat cards.
        def pt(a, b, offset=0.0, sign=s):
            x = sign * a
            return (x, -0.697 * sqrt(max(0.01, 1 - (x / 0.736) ** 2)) - 0.016 - offset, b)

        top = [(0.142, -0.131), (0.228, -0.038), (0.355, 0.001), (0.467, -0.002), (0.546, -0.047)]
        bottom = [(0.142, -0.133), (0.239, -0.203), (0.346, -0.226), (0.467, -0.195), (0.546, -0.047)]
        # Loft the sclera between the eyelids.
        white = [pt(x, z, 0.008) for row in (top, bottom) for x, z in row]
        surface("White", white, [(i, i + 1, i + 6, i + 5) for i in range(4)], clear)

        def disc(name, cx, cz, w, h, offset, mat, point=pt):
            vertices = [point(cx, cz, offset)]
            for j in range(1, 5):
                for i in range(36):
                    a = tau * i / 36
                    vertices.append(point(cx + cos(a) * w * j / 4, cz + sin(a) * h * j / 4, offset))
            fs = [(0, i + 1, (i + 1) % 36 + 1) for i in range(36)]
            for j in range(3):
                for i in range(36):
                    v = 1 + j * 36 + i
                    k = 1 + j * 36 + (i + 1) % 36
                    fs.append((v, k, k + 36, v + 36))
            surface(name, vertices, fs, mat)

        disc("Iris", 0.345, -0.105, 0.112, 0.127, 0.033, deep)
        disc("Iris", 0.345, -0.123, 0.095, 0.092, 0.038, flat("116a88"))
        disc("Iris", 0.345, -0.162, 0.078, 0.044, 0.041, mint)
        disc("Pupil", 0.345, -0.095, 0.048, 0.066, 0.047, ink)
        disc("Light", 0.345 - 0.048 * s, -0.068, 0.028, 0.026, 0.056, clear)
        disc("Light", 0.345 + 0.046 * s, -0.164, 0.013, 0.014, 0.055, clear)
        stroke(
            "Lash",
            [pt(a, b, 0.065) for a, b in top + [(0.588, 0.016)]],
            ink,
            0.026,
            [0.04, 0.45, 0.91, 1.29, 1.04, 0.02],
        )
        stroke(
            "Corner",
            [pt(a, b, 0.044) for a, b in [(0.475, -0.013), (0.555, 0.029), (0.57, 0.078)]],
            ink,
            0.020,
            [1.1, 0.60, 0.02],
        )
        stroke("Lower lid", [pt(a, b, 0.02) for a, b in bottom[2:]], ink, 0.009, [0.01, 0.95, 0.1])
        stroke(
            "Brow",
            [pt(a, b, 0.025) for a, b in [(0.154, 0.125), (0.32, 0.174), (0.529, 0.124)]],
            deep,
            0.019,
            [0.35, 1, 0.04],
        )
        for i in range(3):
            a = 0.41 + 0.041 * i
            stroke("Blush", [pt(a, -0.293, 0.006), pt(a + 0.03, -0.251, 0.006)], rose, 0.006)
        star(s * 0.839, -0.609, -0.565, 0.065, trim)
        stroke(
            "Chain",
            [(s * 0.793, -0.38, -0.23), (s * 0.832, -0.608, -0.39), (s * 0.839, -0.609, -0.51)],
            gold,
            0.009,
        )
    stroke(
        "Smile",
        [(-0.144, -0.596, -0.498), (-0.062, -0.608, -0.515), (0.067, -0.608, -0.51), (0.14, -0.604, -0.473)],
        flat("a44655"),
        0.010,
        [0.05, 0.95, 1, 0.04],
    )
    stroke(
        "Nose",
        [(-0.019, -0.744, -0.292), (-0.007, -0.741, -0.312), (0.024, -0.729, -0.328)],
        rose,
        0.007,
        [0.1, 0.96, 0.05],
    )
    star(0.683, -0.887, 0.426, 0.122, trim, -0.27)
    star(0.683, -0.895, 0.426, 0.056, clear, -0.27)
    star(0.82, -0.805, 0.58, 0.055, trim, 0.06)
    stroke("Barrette", [(0.54, -0.920, 0.376), (0.83, -0.808, 0.25)], gold, 0.014)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    register()
    portrait()
    guides = bob(bpy.context)
    scene = bpy.context.scene
    for o in bpy.context.selected_objects:
        o.select_set(False)
    guides[-6].select_set(True)
    bpy.context.view_layer.objects.active = guides[-6]
    camera = obj("Studio", bpy.data.cameras.new("Studio"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.62
    scene.camera = camera
    scene.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) else "BLENDER_EEVEE_NEXT"
    scene.view_settings.view_transform = "Standard"
    scene.eevee.taa_render_samples = 9
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 960
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("Paper")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.85, 0.86, 0.93, 1)
    print("Built", len(guides), "guides")
    return scene, guides


def build(out):
    out.mkdir(exist_ok=True, parents=True)
    scene, guides = setup()
    camera = scene.camera
    for name, a in [("back", pi), ("side", 1.38), ("turn", 0.60), ("front", 0)]:
        camera.location = (8 * sin(a), -8 * cos(a), 0.21)
        camera.rotation_euler = (Vector((0, 0, -0.085)) - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
            space.region_3d.view_location = (0, 0, -0.08)
            space.region_3d.view_distance = 5.7
            space.region_3d.view_perspective = "ORTHO"
            space.show_region_ui = True
            space.shading.color_type = "MATERIAL"
            space.shading.type = "RENDERED"
            space.overlay.show_floor = False
            space.overlay.show_extras = False
    scene.render.filepath = "//renders/iris_"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "hair-workshop.blend"), compress=True)
    assert recolor(guides[0], "ember") == len(guides)
    camera.location = (-3.2, -7.45, 0.15)
    camera.rotation_euler = (Vector((0, 0, -0.085)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out / "ember.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
