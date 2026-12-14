"""Render the Iris haircut on an original stylized bust and save all editable curves."""

import sys
from functools import lru_cache
from math import atan2, cos, exp, pi, sin, sqrt, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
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


def rings(name, profile, mat, n=64):
    points = []
    for z, w, d, y in profile:
        for i in range(n):
            a = i * tau / n
            x = w * sin(a)
            points.append((x, y - d * cos(a), z))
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


# Height, half-width, front and back contours. Smooth the longitudinal
# section before evaluating both the face and its fitted line work.
profile = [
    (-0.811, 0.008, -0.453, -0.416),
    (-0.80, 0.051, -0.502, -0.36),
    (-0.764, 0.121, -0.552, -0.19),
    (-0.69, 0.235, -0.59, 0.035),
    (-0.58, 0.391, -0.623, 0.22),
    (-0.50, 0.489, -0.649, 0.341),
    (-0.438, 0.562, -0.649, 0.412),
    (-0.382, 0.60, -0.652, 0.50),
    (-0.31, 0.635, -0.667, 0.57),
    (-0.23, 0.665, -0.672, 0.63),
    (-0.15, 0.684, -0.674, 0.69),
    (-0.045, 0.704, -0.695, 0.73),
    (0.13, 0.73, -0.711, 0.765),
    (0.34, 0.751, -0.71, 0.78),
    (0.62, 0.676, -0.62, 0.68),
    (0.86, 0.499, -0.46, 0.50),
    (1.04, 0.13, -0.11, 0.14),
]
levels = np.array(profile)
slope = np.gradient(levels[:, 1:], levels[:, 0], axis=0)


@lru_cache(4096)
def section_at(z):
    i = max(0, min(len(profile) - 2, np.searchsorted(levels[:, 0], z) - 1))
    step = levels[i + 1, 0] - levels[i, 0]
    t = (z - levels[i, 0]) / step
    return (
        levels[i, 1:] * (1 - t) ** 2 * (1 + 2 * t)
        + levels[i + 1, 1:] * (3 - 2 * t) * t * t
        + step * t * (1 - t) * ((1 - t) * slope[i] - t * slope[i + 1])
    )


def bell(x, z, w, h):
    return exp(-((x / w) ** 2) - (z / h) ** 2)


def plane(x, z):
    w, front, back = section_at(z)
    r = abs(x / w)
    # Flatten the cheek near the eye and round it sharply at the temple.
    y = (front + back) * 0.5 - (back - front) * 0.5 * sqrt(max(0, 1 - r**2)) * (1 + 0.225 * r**2)
    y -= 0.072 * bell(x, z + 0.303, 0.079, 0.078) + 0.046 * bell(x, z + 0.21, 0.074, 0.159)
    y -= 0.018 * bell(x, z + 0.511, 0.164, 0.064)
    y += 0.022 * bell(abs(x) - 0.337, z + 0.096, 0.165, 0.11)
    return y


def complexion(x, z):
    a = abs(x)
    base = tint(color("fff0df"), "ffcbb8", 0.09 + 0.17 * a + 0.15 * abs(z))
    base = tint(base, "ff7c88", 0.31 * bell(a - 0.436, z + 0.260, 0.157, 0.075))
    base = tint(base, "ff8a92", 0.34 * bell(x, z + 0.323, 0.078, 0.039))
    base = tint(base, "d45365", 0.40 * bell(x, z + 0.517, 0.129, 0.041))
    base = tint(base, "ffa1a7", 0.34 * bell(a - 0.37, z + 0.16, 0.208, 0.060))
    base = tint(base, "c45471", 0.45 * bell(a - 0.401, z - 0.013, 0.187, 0.068))
    base = tint(base, "ffae99", 0.45 * max(0, z + 0.014))
    return tint(base, "f79085", 0.59 * max(0, (x - 0.44) * 5))


def head():
    section("01 · Head & skin")
    pts, colors = [], []
    n = 160
    for j in range(len(profile) - 1):
        for t in range(8):
            z = levels[j, 0] + (levels[j + 1, 0] - levels[j, 0]) * t / 8
            w, front, back = section_at(z)
            for i in range(n):
                a = i * tau / n
                x = w * sin(a)
                y = plane(x, z) if cos(a) > 0 else (front + back) * 0.5 - (back - front) * 0.5 * cos(a)
                pts.append((x, y, z))
                colors.append(complexion(x, z) if cos(a) > 0 else color("f8b29e"))
    fs = [
        (k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i)
        for k in range(0, len(pts) - n, n)
        for i in range(n)
    ]
    fs.extend([tuple(reversed(range(n))), tuple(range(len(pts) - n, len(pts)))])
    face = paint(surface("Head", pts, fs, pigment("Porcelain", "ffe5d9", True)), colors)
    outline(face, flat("4b233b"), 0.006)
    for s in [-1, 1]:
        orb("Ear", 0.691 * s, -0.02, -0.244, 0.108, 0.086, 0.185, flat("ea9689"))
    rings(
        "Neck",
        [
            (-1.26, 0.324, 0.258, 0.078),
            (-1.01, 0.227, 0.198, 0.088),
            (-0.82, 0.217, 0.192, 0.085),
            (-0.53, 0.231, 0.227, 0.082),
        ],
        toon("Warm shadow", [(0, "c96571"), (0.22, "f89d8b"), (0.69, "ffb49b")]),
    )


def line(name, points, mat, radius, widths, depth=0.005):
    stroke(name, [(x, plane(x, z) - depth, z) for x, z in points], mat, radius, widths)


def expression():
    line(
        "Lip · vermilion",
        [
            (-0.12, -0.512),
            (-0.074, -0.517),
            (-0.024, -0.52),
            (0.051, -0.518),
            (0.091, -0.514),
            (0.126, -0.503),
        ],
        flat("b76265"),
        0.0051,
        [0.03, 0.75, 1, 0.88, 0.7, 0.03],
    )
    line(
        "Lip · gloss",
        [(-0.046, -0.543), (-0.011, -0.546), (0.021, -0.544)],
        flat("fff6ee"),
        0.0049,
        [0.02, 1, 0.05],
    )
    line(
        "Tip · shade",
        [(-0.018, -0.314), (-0.002, -0.333), (0.025, -0.336)],
        flat("c7666c"),
        0.005,
        [0.05, 1, 0.04],
    )
    line(
        "Tip · glint",
        [(-0.026, -0.297), (-0.018, -0.286), (-0.015, -0.276)],
        flat("fffef3"),
        0.006,
        [0.05, 1, 0.07],
        0.009,
    )
    for s in [-1, 1]:
        for i in range(3):
            x = 0.399 + 0.034 * i
            z = -0.292 + i * 0.007
            line(
                "Flush",
                [(s * x, z), (s * (x + 0.013), z + 0.016), (s * (x + 0.022), z + 0.030)],
                flat("f69691"),
                0.0028,
                [0.06, 1, 0.07],
            )


def eye(s):
    section("02 · Eye " + ("L" if s > 0 else "R"))
    ink = flat("27172f")
    plum = flat("60223f")
    white = flat("fffdf7")

    def lids(t):
        f = sin(pi * t)
        center = -0.112 + 0.062 * t
        return center + 0.076 * f**0.74, center - 0.101 * f**0.78

    def project(x, z, d=0.003):
        t = (x - 0.133) / 0.424
        a, b = lids(min(1, max(0, t)))
        dome = max(0, (a - z) * (z - b)) * 2.9
        return (s * x, plane(x, z) - d - dome, z)

    def mark(name, coords, mat, r, widths, d=0.012):
        stroke(name, [project(x, z, d) for x, z in coords], mat, r, widths)

    def patch(name, begin, end, rows, cols, limits, fn, d, mat):
        positions, colors = [], []
        for i in range(cols + 1):
            x = begin + (end - begin) * i / cols
            top, bot = limits(x)
            row = []
            for j in range(rows + 1):
                v = j / rows
                z = top * (1 - v) + bot * v
                row.append(project(x, z, d))
                colors.append(fn(x, z, v))
            positions.append(row)
        patch = grid(name, positions, mat)
        if s < 0:
            patch.data.flip_normals()
        paint(patch, colors)

    def sclera(x, z, v):
        base = tint(color("fffdf8"), "f4b5b4", abs((x - 0.337) * 4.57) ** 3)
        return tint(base, "8a7095", 0.61 * max(0, min(1, (0.28 - v) * 22)))

    patch(
        "Sclera",
        0.1331,
        0.5569,
        26,
        64,
        lambda x: lids((x - 0.133) / 0.424),
        sclera,
        0.003,
        pigment("Sclera · lid shadow", "fffaf9"),
    )

    cx, cz = 0.336, -0.093
    rx, rz = 0.103, 0.121

    def aperture(x):
        h = rz * sqrt(max(0, 1 - ((x - cx) / rx) ** 2))
        a, b = lids((x - 0.133) / 0.424)
        return min(a, cz + h), max(b, cz - h)

    def iris(x, z, v):
        u, h = (x - cx) / rx, (z - cz) / rz
        r = sqrt(u * u + h * h)
        a = atan2(h, u)
        caustics = 0.50 + 0.24 * cos(29 * a + r * 3) + 0.17 * cos(47 * a - r * 6) + 0.09 * sin(71 * a)
        base = tint(color("211737"), "37518e", 0.86 - 1.22 * h)
        base = tint(base, "00dfd9", 0.49 - 0.80 * h)
        base = tint(base, "e6ffb1", bell(u, h + 0.72, 0.65, 0.24) * (0.64 + 0.33 * caustics))
        base = tint(base, "d9fffe", (0.26 - 0.23 * h) * caustics * exp(-(((r - 0.70) / 0.19) ** 2)))
        base = tint(base, "433775", 0.65 * exp(-(((r - 0.81) / 0.074) ** 2)))
        base = tint(base, "21162f", (r - 0.82) * 10)
        pupil = sqrt((u / 0.32) ** 2 + ((h - 0.048) / 0.56) ** 2)
        base = tint(base, "9efaea", 0.82 * exp(-(((pupil - 1.07) / 0.12) ** 2)) * max(0, -h + 0.13))
        base = tint(base, "201437", (1.04 - pupil) * 13)
        base = tint(base, "9f65eb", 0.55 * bell(u, h + 0.24, 0.27, 0.18))
        return tint(base, "1c1432", 0.78 * max(0, min(1, (0.28 - v) * 6)))

    patch(
        "Iris · tidal glass",
        cx - rx + 0.00001,
        cx + rx - 0.00001,
        70,
        80,
        aperture,
        iris,
        0.006,
        pigment("Tidal glass", "21cfd1"),
    )

    def glint(x, z, w, h, mat, diamond=False):
        rim = [
            project(x + w * cos(a) * f, z + h * sin(a) * f, 0.009)
            for i in range(24)
            for a in [tau * i / 24]
            for f in [1 / (1 + 2 * abs(sin(2 * a))) if diamond else 1]
        ]
        surface(
            "Catchlight", [project(x, z, 0.009)] + rim, [(0, i + 1, (i + 1) % 24 + 1) for i in range(24)], mat
        )

    glint(cx - s * 0.062, -0.068, 0.025, 0.019, white)
    glint(cx - s * 0.032, -0.083, 0.007, 0.007, white)
    glint(cx + s * 0.055, -0.132, 0.016, 0.022, white, True)
    glint(cx + s * 0.080, -0.117, 0.007, 0.006, flat("ffdd88"))
    glint(cx - s * 0.038, -0.151, 0.011, 0.005, flat("f9ffd6"))
    glint(cx + s * 0.027, -0.049, 0.024, 0.007, flat("9590eb"))

    edge = [(0.133 + 0.424 * t, lids(t)[0]) for t in [0, 0.11, 0.25, 0.45, 0.66, 0.82, 0.94, 1]]
    mark(
        "Liner",
        edge + [(0.579, -0.005), (0.59, 0.027)],
        ink,
        0.020,
        [0.04, 0.41, 0.72, 0.87, 1, 1.25, 1.27, 1, 0.54, 0.015],
        0.016,
    )
    mark("Wing", [(0.426, 0.002), (0.509, 0.002), (0.547, 0.037)], ink, 0.015, [0.92, 0.86, 0.02], 0.024)
    mark("Wing", [(0.476, -0.025), (0.547, -0.009), (0.584, 0.043)], ink, 0.014, [1, 0.81, 0.025], 0.025)
    mark("Wing", [(0.482, -0.098), (0.55, -0.058), (0.594, -0.022)], ink, 0.013, [0.02, 1, 0.025], 0.012)
    mark(
        "Velvet",
        [(0.194, -0.066), (0.255, -0.030), (0.329, -0.006), (0.38, -0.003)],
        plum,
        0.005,
        [0.03, 0.7, 1, 0.01],
        0.037,
    )
    mark(
        "Lower lid",
        [(0.133 + 0.424 * t, lids(t)[1]) for t in [0.11, 0.26, 0.42, 0.6, 0.75, 0.91, 1]],
        plum,
        0.005,
        [0.01, 0.4, 0.5, 0.73, 1, 0.88, 0.08],
    )
    for i in range(2):
        t = 0.775 + 0.072 * i
        x = 0.133 + 0.424 * t
        z = lids(t)[1]
        mark(
            "Lash", [(x, z), (x + 0.018, z - 0.008), (x + 0.028, z - 0.006)], plum, 0.005, [0.95, 0.57, 0.01]
        )
    mark(
        "Fold",
        [(0.189, -0.022), (0.263, 0.017), (0.344, 0.034), (0.423, 0.028)],
        flat("b6666e"),
        0.004,
        [0.04, 0.85, 0.82, 0.035],
        0.006,
    )
    mark(
        "Brow",
        [(0.148, 0.124), (0.207, 0.128), (0.345, 0.139), (0.445, 0.13), (0.532, 0.097)],
        flat("5b3955"),
        0.011,
        [0.06, 0.95, 1, 0.71, 0.02],
        0.006,
    )


def compass(name, origin, w, h, depth, mats, tilt=0, star=0.48, slant=0):
    x, y, z = origin
    outline_pts = []
    for i in range(8):
        a = i * pi / 4
        u = w * cos(a) * (star if i % 2 else 1)
        v = h * sin(a) * (star if i % 2 else 1)
        dx = u * cos(tilt) - v * sin(tilt)
        outline_pts.append((x + dx, y + slant * dx, z + u * sin(tilt) + v * cos(tilt)))
    pts = outline_pts + [(x, y - depth, z), (x, y + depth * 0.6, z)]
    fs = [(8, i, (i + 1) % 8) for i in range(8)] + [(9, (i + 1) % 8, i) for i in range(8)]
    o = surface(name, pts, fs, mats[0], False)
    for mat in mats[1:]:
        o.data.materials.append(mat)
    for f, k in zip(o.data.polygons, [1, 0, 1, 2, 3, 2, 3, 0, 2, 3, 3, 2, 3, 3, 2, 3]):
        f.material_index = k
    return o


def alloy():
    return [flat(c) for c in ["fff9dc", "f6d99f", "d49769", "8a4851"]]


def prism():
    return [flat(c) for c in ["c4fff6", "40e0dc", "277fb1", "27356a"]]


def fillet(x, y, z, rx, rz, r, mat, slant=0, tilt=0):
    pts = []
    for a in np.arange(32) * tau / 32:
        u, v = rx * cos(a), rz * sin(a)
        dx = u * cos(tilt) - v * sin(tilt)
        pts.append((x + dx, y + dx * slant, z + u * sin(tilt) + v * cos(tilt)))
    stroke("Fillet", pts, mat, r, closed=True)


def metal():
    return toon("Brushed brass", [(0, "91514c"), (0.12, "d69769"), (0.37, "f7ce8e"), (0.68, "fff7cf")])


def jewels():
    section("04 · Celestial ornaments")
    gilt, opal = alloy(), prism()
    gold = metal()
    # An asymmetric orbit follows the curvature of the fringe.
    for z in [0.329, 0.39]:
        stroke(
            "Barrette",
            [(0.514, -0.884, z + 0.066), (0.712, -0.827, z), (0.89, -0.69, z - 0.055)],
            gold,
            0.012,
        )
    fillet(0.726, -0.867, 0.409, 0.141, 0.134, 0.014, gold, 0.51)
    fillet(0.726, -0.884, 0.409, 0.207, 0.061, 0.009, gold, 0.43, 0.52)
    compass("North star", (0.726, -0.91, 0.409), 0.144, 0.211, 0.059, gilt, -0.215, slant=0.44)
    compass("Beryl", (0.726, -0.956, 0.409), 0.062, 0.094, 0.039, opal, -0.215, 0.69, 0.44)
    compass("Satellite", (0.896, -0.797, 0.576), 0.055, 0.086, 0.025, gilt, -0.215, slant=0.52)
    compass("Satellite", (0.516, -0.946, 0.306), 0.038, 0.065, 0.025, gilt, -0.215, slant=0.3)
    for s in [-1, 1]:
        x = 0.697 * s
        stroke(
            "Ear hook",
            [(s * 0.739, -0.048, -0.35), (s * 0.733, -0.4, -0.405), (x, -0.499, -0.451)],
            gold,
            0.012,
        )
        orb("Stud", x, -0.499, -0.452, 0.037, 0.026, 0.038, gold)
        fillet(x, -0.51, -0.494, 0.019, 0.034, 0.006, gold)
        stroke("Drop", [(x, -0.518, -0.515), (x, -0.535, -0.561), (x, -0.543, -0.618)], gold, 0.006)
        fillet(x, -0.548, -0.73, 0.062, 0.119, 0.008, gold, -0.32 * s)
        compass("Star drop", (x, -0.55, -0.73), 0.053, 0.092, 0.032, gilt, slant=-0.32 * s)
        compass("Aquamarine", (x, -0.577, -0.73), 0.031, 0.055, 0.019, opal, star=0.67, slant=-0.32 * s)
        orb("Pearl", x, -0.548, -0.865, 0.018, 0.021, 0.026, gilt[0])


def outfit():
    section("03 · Observatory uniform")
    gilt, stone = alloy(), prism()
    gold = metal()
    ink = flat("22182f")
    twill = toon("Ink velvet", [(0, "17142b"), (0.18, "23213e"), (0.53, "393859"), (0.84, "494668")])
    pearl = toon("Moon silk", [(0, "68698c"), (0.21, "afb6d6"), (0.48, "e3e8fa"), (0.83, "fffaf4")])
    teal = toon("Turquoise lining", [(0, "163153"), (0.25, "186480"), (0.56, "28adaf"), (0.80, "60e4d1")])
    # Sections of the torso, sampled again for piping, lapels and fasteners.
    rows = np.array(
        [
            (-2.32, 1.21, 0.63, 0.072),
            (-2.1, 1.208, 0.619, 0.067),
            (-1.91, 1.198, 0.583, 0.069),
            (-1.7, 1.17, 0.526, 0.074),
            (-1.55, 1.125, 0.478, 0.082),
            (-1.42, 1.034, 0.45, 0.078),
            (-1.371, 0.968, 0.431, 0.078),
            (-1.33, 0.883, 0.406, 0.073),
            (-1.281, 0.668, 0.365, 0.072),
            (-1.221, 0.44, 0.321, 0.071),
            (-1.151, 0.311, 0.283, 0.071),
            (-1.07, 0.272, 0.256, 0.07),
        ]
    )

    def at(a, z, d=0):
        w, h, y = (np.interp(z, rows[:, 0], col) for col in rows.T[1:])
        return (sin(a) * (w + d), y - cos(a) * (h + d), z)

    body = rings("Tunic", rows, twill, 96)
    outline(body, ink, 0.009)
    collar = rings(
        "High collar",
        [
            (-1.213, 0.375, 0.323, 0.067),
            (-1.133, 0.299, 0.287, 0.072),
            (-1.044, 0.262, 0.254, 0.074),
            (-0.94, 0.265, 0.243, 0.074),
            (-0.926, 0.271, 0.252, 0.074),
        ],
        twill,
    )
    outline(collar, ink, 0.008)
    for z, w, h, r, mat in [
        (-0.94, 0.269, 0.251, 0.009, gold),
        (-0.974, 0.266, 0.25, 0.005, gold),
        (-1.112, 0.291, 0.284, 0.021, teal),
        (-1.143, 0.315, 0.298, 0.007, gold),
    ]:
        stroke(
            "Braid",
            [(w * sin(a), 0.071 - h * cos(a), z) for a in np.arange(48) * tau / 48],
            mat,
            r,
            closed=True,
        )
    for s in [-1, 1]:
        # Coat panels wrap from the sternum, over the shoulders and down the back.
        def panel(t, v, sign=s):
            a = 0.16 + 0.85 * t + (0.42 - 0.28 * t) * v + 0.18 * sin(v * pi)
            z = -2.296 + 1.081 * v + 0.093 * sin(pi * v) * t - 0.12 * t**2
            d = 0.02 + 0.053 * v * t + 0.025 * sin(pi * t)
            return at(a * sign, z, d)

        def ribbon(name, func, start, end, mat, reverse=False):
            coords = [[func(x, v) for x in np.linspace(start, end, 10)] for v in np.linspace(0.015, 1, 32)]
            surf = grid(name, coords, mat)
            if reverse:
                surf.data.flip_normals()
            return surf

        for start, end, mat in [
            (0, 0.046, gold),
            (0.046, 0.128, teal),
            (0.128, 0.157, gold),
            (0.157, 0.96, pearl),
            (0.96, 1, twill),
        ]:
            ribbon("Facing", panel, start, end, mat, s < 0)
        for t in [0, 1]:
            stroke("Lapel edge", [panel(t, v) for v in np.linspace(0.015, 1, 14)], ink, 0.008)

        def cape(t, v, sign=s):
            a = 1.01 + 0.14 * v + (pi - 1.01 - 0.14 * v) * t
            z = -2.30 + 1.029 * v - 0.065 * v * cos(t * pi)
            d = 0.019 + 0.056 * v + 0.016 * sin(6 * pi * t)
            return at(sign * a, z, d)

        ribbon("Cape", cape, 0, 1, twill, s < 0)
        for v, mat, r in [(0.98, gold, 0.011), (0.922, teal, 0.026), (0.89, gold, 0.006)]:
            stroke("Yoke", [cape(t, v) for t in np.linspace(0, 1, 34)], mat, r)
        for t in [0.025, 0.11, 0.168, 0.42, 0.72]:
            stroke(
                "Piping",
                [cape(t, v) for v in np.linspace(0.015, 0.89, 15)],
                gold if t == 0.11 else ink,
                0.007,
            )
        for t, w in [(0.87, 0.018), (0.803, 0.012)]:
            stroke("Facing seam", [panel(t, v) for v in np.linspace(0.015, 0.994, 30)], twill, w)
        for v in [0.35, 0.48, 0.61]:
            stroke("Button loop", [panel(t, v) for t in np.linspace(0.165, 0.43, 7)], twill, 0.012)
            x, y, z = panel(0.414, v)
            orb("Button", x, y - 0.009, z, 0.023, 0.021, 0.023, gold)
        # Draped cords connect the brooch to the shoulders.
        for j in range(2):
            cord = []
            for t in np.linspace(0, 1, 17):
                x = 0.119 + 0.809 * t
                z = -1.41 - 0.087 * t - (0.236 + j * 0.089) * sin(t * pi)
                y = -0.422 + 0.149 * t**2 - 0.118 * sin(t * pi)
                cord.append((x * s, y, z))
            stroke("Aiguillette", cord, gold, 0.006 if j else 0.009)
            if j:
                for i, (x, y, z) in enumerate(cord):
                    if i % 2:
                        orb("Seed pearl", x, y, z, 0.015, 0.014, 0.015, gilt[0])
                compass("Charm", (0.527 * s, -0.511, -1.845), 0.038, 0.08, 0.022, gilt)
        fillet(0.928 * s, -0.281, -1.497, 0.075, 0.075, 0.013, gold, 0.4 * s)
        compass("Epaulette", (0.928 * s, -0.308, -1.497), 0.09, 0.13, 0.029, gilt, 0.11 * s, slant=0.4 * s)
        compass(
            "Enamel", (0.928 * s, -0.335, -1.497), 0.037, 0.061, 0.019, stone, 0.11 * s, 0.65, slant=0.4 * s
        )
        stroke(
            "Soutache",
            [
                at(s * a, z, 0.024)
                for a, z in [(0.76, -1.165), (0.513, -1.249), (0.247, -1.35), (0.108, -1.415)]
            ],
            gold,
            0.009,
        )
        for i in range(2):
            stroke(
                "Fitted seam",
                [at(s * (0.066 + i * 0.038), z, 0.007) for z in np.linspace(-2.3, -1.5, 15)],
                gold if not i else ink,
                0.006,
            )
        # Bridge the returned edge of each lapel into the coat.
        for t in [0, 1]:
            grid(
                "Lapel lining",
                [
                    [
                        panel(t, v),
                        at(
                            s * (0.16 + 0.85 * t + (0.42 - 0.28 * t) * v + 0.18 * sin(v * pi)),
                            panel(t, v)[2],
                            -0.009,
                        ),
                    ]
                    for v in np.linspace(0.015, 1, 32)
                ],
                twill,
            )
        grid(
            "Shoulder lining",
            [[panel(t, 1), at(s * (0.58 + 0.57 * t), panel(t, 1)[2], -0.007)] for t in np.linspace(0, 1, 36)],
            twill,
        )
    compass("Collar pin", (0, -0.225, -1.085), 0.065, 0.096, 0.028, gilt)
    compass("Enamel", (0, -0.249, -1.085), 0.027, 0.05, 0.015, stone, star=0.65)
    stroke("Pendant", [(0, -0.24, -1.14), (0, -0.33, -1.249), (0, -0.416, -1.295)], gold, 0.011)
    fillet(0, -0.413, -1.42, 0.141, 0.151, 0.015, gold)
    fillet(0, -0.439, -1.42, 0.18, 0.083, 0.007, gold, tilt=0.416)
    compass("Astrarium", (0, -0.445, -1.42), 0.177, 0.242, 0.081, gilt)
    compass("Deepwater", (0, -0.517, -1.42), 0.079, 0.142, 0.045, stone, star=0.70)
    compass("Glint", (-0.021, -0.566, -1.374), 0.014, 0.033, 0.007, gilt)
    fillet(0, -0.512, -1.682, 0.024, 0.042, 0.008, gold)
    compass("Pendant drop", (0, -0.529, -1.778), 0.052, 0.093, 0.031, stone, star=0.69)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    register()
    pigment.cache_clear()
    head()
    expression()
    eye(-1)
    eye(1)
    outfit()
    jewels()
    section("05 · Studio")
    key = obj("Window", bpy.data.lights.new("Key", "SUN"))
    key.rotation_euler = Vector((0.42, 1, -0.68)).to_track_quat("-Z", "Y").to_euler()
    key.data.energy = 3
    key.data.angle = 0.078
    guides = bob(bpy.context)
    scene = bpy.context.scene
    for o in bpy.context.selected_objects:
        o.select_set(False)
    guides[-6].select_set(True)
    bpy.context.view_layer.objects.active = guides[-6]
    camera = obj("Studio", bpy.data.cameras.new("Studio"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.59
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
        camera.rotation_euler = (Vector((0, 0, -0.223)) - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
            space.region_3d.view_location = (0, 0, -0.223)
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
    camera.data.ortho_scale = 2.89
    camera.location = (1.955, -8, 0.343)
    camera.rotation_euler = (
        (Vector((-0.076, 0, -0.279)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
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
    camera.rotation_euler = (Vector((0, 0, -0.223)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out / "ember.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
