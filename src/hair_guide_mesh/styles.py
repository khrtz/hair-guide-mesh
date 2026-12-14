"""Editable layered bob. All positions and section axes are in head-local coordinates."""

from math import cos, sin

import bpy

from .blender_addon import create_guide, update_preview


def rgba(code):
    def lin(i):
        v = int(code[i : i + 2], 16) / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return (lin(0), lin(2), lin(4), 1)


class Paint:
    def __init__(self, name, base):
        mat = self.mat = bpy.data.materials.new(name)
        mat.diffuse_color = rgba(base)
        mat.use_nodes = True
        self.tree = mat.node_tree
        self.tree.nodes.clear()
        self.ink = self.node("Emission", 1, 0)
        self.ink.inputs[0].default_value = rgba(base)
        self.connect(self.node("OutputMaterial", 2, 0).inputs[0], self.ink.outputs[0])

    def node(self, kind, x, y):
        n = self.tree.nodes.new("ShaderNode" + kind)
        n.location = (220 * x, 245 * y)
        return n

    def connect(self, inp, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.tree.links.new(val, inp)
        else:
            inp.default_value = val

    def math(self, op, x, y, *values):
        m = self.node("Math", x, y)
        m.operation = op
        for inp, v in zip(m.inputs, values):
            self.connect(inp, v)
        return m.outputs[0]

    def ramp(self, x, y, value, palette, interp="LINEAR"):
        node = self.node("ValToRGB", x, y)
        node.color_ramp.interpolation = interp
        items = node.color_ramp.elements
        for i, (pos, col) in enumerate(palette):
            p = items[i] if i < 2 else items.new(pos)
            p.position = pos
            p.color = rgba(col)
        self.connect(node.inputs[0], value)
        return node.outputs[0]

    def dot(self, x, y, direction):
        n = self.node("VectorMath", x, y)
        n.operation = "DOT_PRODUCT"
        self.connect(n.inputs[0], self.node("NewGeometry", x - 1, y).outputs["Normal"])
        n.inputs[1].default_value = direction
        return n.outputs["Value"]

    def mix(self, x, y, factor, a, b):
        n = self.node("MixRGB", x, y)
        for inp, val in zip(n.inputs, [factor, a, b]):
            self.connect(inp, val)
        return n.outputs[0]

    def finish(self, socket):
        self.connect(self.ink.inputs[0], socket)
        return self.mat


def flat(code):
    return Paint("Ink · " + code, code).mat


def toon(name, palette):
    p = Paint(name, palette[-1][1])
    return p.finish(p.ramp(-0.5, 0, p.dot(-2, 0, (-0.66, -0.61, 0.46)), palette, "CONSTANT"))


def lacquer(index, palette="iris"):
    dark, mid, lit, tip, flash = [
        ("141432", "292656", "534986", "208897", "8789cd"),
        ("171736", "37336c", "6759a4", "56d7ca", "bbb7fb"),
        ("1e2048", "414388", "786dc0", "82eee0", "ded8ff"),
        ("15304c", "21768b", "44c3bc", "95fae2", "d1fff3"),
    ][index]
    if palette == "ember":
        dark, mid, lit, tip, flash = [
            ("311737", "632840", "993451", "d24765", "d8727b"),
            ("421832", "9b344c", "d75252", "ff8748", "ffb899"),
            ("61223c", "c6494f", "ed6753", "ffc76a", "ffe1ad"),
            ("723243", "ea7959", "ffc777", "fff3af", "fff2c3"),
        ][index]
    p = Paint(palette.title() + " · " + str(index), mid)
    p.mat["hgm_tone"] = index
    p.mat["hgm_palette"] = palette
    light = p.dot(-6, 2, (-0.52, -0.47, 0.73))
    pigment = p.ramp(
        -4.6, 2, light, [(0, dark), (0.17, dark), (0.21, mid), (0.61, mid), (0.65, lit), (1, lit)]
    )
    pos = p.node("SeparateXYZ", -10, -1)
    p.connect(pos.inputs[0], p.node("TexCoord", -11, -1).outputs["Object"])
    x, y, z = pos.outputs
    along = p.node("SeparateXYZ", -9, 0.4)
    p.connect(along.inputs[0], p.node("TexCoord", -10, 0.5).outputs["UV"])
    taper = p.math("SUBTRACT", -7, 0.5, along.outputs["Y"], 0.58 + 0.037 * index)
    fading = p.math("MULTIPLY", -6, 0.5, taper, 2.56)
    below = p.math("SUBTRACT", -6, -0.66, 0.3, z)
    fade = p.math("MULTIPLY", -4, 0.45, below, fading)
    below.node.use_clamp = True
    fading.node.use_clamp = True
    end = p.mix(-2.7, 1.8, fade, pigment, rgba(tip))
    xx = p.math("MULTIPLY", -9, -1, x, x)
    arc = p.math("MULTIPLY", -8, -1, xx, 0.34)
    band = p.math("ADD", -7, -1, arc, z)
    variation = p.math("MULTIPLY", -7, -2.3, y, 0.09)
    height = p.math("ADD", -6, -1.2, band, variation)
    offset = p.math("SUBTRACT", -5, -1.2, height, 0.72 + 0.023 * index)
    distance = p.math("ABSOLUTE", -4, -1.2, offset)
    threshold = p.math("MULTIPLY", -4, -2.35, light, 0.047)
    second = p.math("ABSOLUTE", -3, -2.2, p.math("ADD", -4, -3.45, offset, 0.061))
    flick = p.math("LESS_THAN", -2, -2, second, p.math("MULTIPLY", -3, -3.4, light, 0.009))
    shine = p.math("LESS_THAN", -2.6, -0.5, distance, threshold)
    return p.finish(p.mix(-0.62, 1, p.math("MAXIMUM", -1.5, -1, shine, flick), end, rgba(flash)))


def outline(obj, ink, amount=0.008):
    ink.use_backface_culling = True
    obj.data.materials.append(ink)
    mod = obj.modifiers.new("Contour", "SOLIDIFY")
    mod.thickness = -amount
    mod.use_flip_normals = True
    mod.material_offset = 1
    mod.use_rim = False


def bob(context, palette="iris"):
    scene = context.scene
    group = bpy.data.collections.new("Iris · Hair")
    scene.collection.children.link(group)
    colors = [lacquer(i, palette) for i in range(4)]
    ink = flat("14132e")
    root_object = bpy.data.objects.new("Hair · Transform", None)
    root_object.empty_display_size = 0.16
    group.objects.link(root_object)
    guides = []

    def lock(
        label, points, width, axis=(1, 0, 0), tone=1, depth=0.32, peak=0.48, roll=0, root=0.34, stroke=0.006
    ):
        curve = create_guide(context, points)
        curve.name = f"{len(guides) + 1:02d} · {label}"
        curve["hgm_across"] = axis
        curve.parent = root_object
        cfg = curve.hgm_style
        cfg.shape = "clump"
        cfg.root, cfg.middle, cfg.tip = root * width, width, 0.002
        cfg.samples, cfg.sides = 30, 12
        cfg.depth = depth
        cfg.peak = peak
        cfg.sweep = 0.33 if len(guides) % 2 else -0.22
        cfg.ridge = 0.48
        cfg.twist = roll
        obj, _ = update_preview(context, curve)
        obj.data.materials.append(colors[tone])
        if stroke:
            outline(obj, ink, stroke)
        for item in (curve, obj):
            group.objects.link(item)
            for layer in list(item.users_collection):
                if layer != group:
                    layer.objects.unlink(item)
        guides.append(curve)

    # Broad underlayers meet around the whorl and cover the back of the skull.
    for j in range(17):
        a = 1.13 + j * 0.253
        d = 0.11 * sin(3.7 * j)

        def around(r, z, angle=a):
            return (r * sin(angle), -r * cos(angle) + 0.09, z)

        lock(
            "Nape",
            [
                around(0.115, 1.12),
                around(0.58, 0.99),
                around(0.86, 0.63),
                around(0.95, 0.11, a + d * 0.45),
                around(0.86, -0.52, a + d),
                around(0.71, -0.91 + 0.13 * cos(j * 1.9), a + 0.29 + d),
            ],
            0.46,
            (cos(a), sin(a), 0),
            0 if j % 3 else 1,
            0.50,
            0.54,
            (-1) ** j * 12,
            0.48,
        )
    for j in range(8):
        a = 1.80 + j * 0.38
        lock(
            "Underlayer",
            [
                (sin(a) * r, 0.12 - cos(a) * r, z)
                for r, z in [
                    (0.27, 0.90),
                    (0.78, 0.36),
                    (0.81, -0.16),
                    (0.715, -0.66),
                    (0.58, -0.96 + 0.13 * sin(j * 2)),
                ]
            ],
            0.48,
            (cos(a), sin(a), 0),
            0,
            0.28,
            0.68,
            9,
            0.47,
        )
    # A second broken perimeter with alternating lengths and inward and outward turns.
    for j in range(14):
        a = 1.24 + j * 0.292
        end = -0.53 + 0.18 * cos(j * 2.6)

        def fan(r, z, da):
            return (r * sin(a + da), -r * cos(a + da) + 0.10, z)

        lock(
            "Crown",
            [
                fan(0.05, 1.185, -0.19),
                fan(0.49, 1.10, -0.18),
                fan(0.88, 0.78, -0.11),
                fan(1.013, 0.29, -0.04),
                fan(1.022, -0.16, 0.04),
                fan(1.07 + 0.085 * cos(j * 4), end, 0.27 + 0.10 * sin(j * 5)),
            ],
            0.37 + 0.07 * sin(j),
            (cos(a), sin(a), 0),
            1 + j % 2,
            0.29,
            0.52,
            10 * sin(j),
            0.28,
        )
    for j in range(9):
        a = 1.35 + j * 0.45

        def sweep(r, z, da):
            return (r * sin(a + da), -r * cos(a + da) + 0.1, z)

        lock(
            "Lift",
            [
                sweep(0.60, 1.01, -0.22),
                sweep(0.93, 0.74, -0.12),
                sweep(1.091, 0.22, 0.0),
                sweep(1.048, -0.20, 0.12),
                sweep(1.17, -0.36 - 0.20 * cos(j), 0.34),
            ],
            0.058 + 0.033 * (j % 2),
            (cos(a), sin(a), 0),
            2,
            0.41,
            0.45,
            stroke=0.003,
        )
    for side in (-1, 1):

        def mirror(points):
            return [(side * x, y, z) for x, y, z in points]

        axis = (0.5, 0.86 * side, 0)
        lock(
            "Outer flick",
            mirror(
                [
                    (0.24, 0, 1.15),
                    (0.74, -0.22, 0.86),
                    (0.97, -0.22, 0.29),
                    (1, -0.22, -0.28),
                    (1.16, -0.06, -0.63),
                ]
            ),
            0.35,
            axis,
            2,
            0.33,
            0.50,
            20 * side,
        )
        lock(
            "Ribbon",
            mirror(
                [
                    (0.37, -0.31, 0.97),
                    (0.73, -0.52, 0.59),
                    (0.86, -0.51, -0.02),
                    (0.93, -0.45, -0.66),
                    (0.77, -0.62, -1.19),
                ]
            ),
            0.32,
            (0.76, side * 0.65, 0),
            1,
            0.31,
            0.60,
            -26 * side,
        )
        lock(
            "Glass",
            mirror(
                [
                    (0.66, -0.54, 0.55),
                    (0.79, -0.56, 0.12),
                    (0.82, -0.53, -0.35),
                    (0.84, -0.55, -0.72),
                    (0.71, -0.61, -0.93),
                ]
            ),
            0.108,
            (1, 0, 0),
            3,
            0.27,
            0.58,
            5,
            0.26,
            0.003,
        )
        lock(
            "Cheek",
            mirror(
                [
                    (0.13, -0.12, 1.15),
                    (0.55, -0.55, 0.86),
                    (0.74, -0.68, 0.39),
                    (0.69, -0.69, -0.13),
                    (0.62, -0.60, -0.58),
                    (0.76, -0.52, -0.82),
                ]
            ),
            0.217,
            (0.93, 0.35 * side, 0),
            2,
            0.41,
            0.42,
            -16 * side,
        )
        lock(
            "Wisp",
            mirror([(0.63, -0.61, 0.48), (0.75, -0.74, 0.00), (0.61, -0.78, -0.41), (0.64, -0.76, -0.67)]),
            0.031,
            tone=1,
            depth=0.5,
            stroke=0,
        )
        lock(
            "Arc",
            mirror([(0.46, -0.19, 1.06), (0.90, -0.24, 0.72), (1.105, -0.27, 0.25), (1.06, -0.36, -0.15)]),
            0.022,
            axis,
            2,
            0.57,
            0.44,
            stroke=0,
        )
    # Fringe: broad sections with a staggered eye line and off-center part.
    fringe = [
        (-0.71, -0.56, 0.05, 0.38),
        (-0.53, -0.39, 0.13, 0.38),
        (-0.32, -0.31, 0.24, 0.36),
        (-0.08, -0.198, 0.104, 0.365),
        (0.18, 0.052, -0.098, 0.32),
        (0.36, 0.44, 0.23, 0.31),
        (0.53, 0.59, 0.175, 0.32),
        (0.70, 0.62, 0.059, 0.30),
    ]
    for i, (x, tx, z, w) in enumerate(fringe):
        reach = abs(x)
        layer = 0.026 * (i % 3)
        lock(
            "Fringe",
            [
                (0.085, 0.018, 1.17),
                (x * 0.51 + 0.06, -0.45, 1.075 - 0.11 * reach),
                (x * 0.89 + 0.04, -0.761 + 0.39 * reach**2 - layer, 0.80),
                (x, -0.865 + 0.37 * reach**2 - layer, 0.47),
                (tx, -0.866 + 0.29 * abs(tx) ** 2 - layer, z),
            ],
            w,
            (1, 0, 0),
            1 + i % 2,
            0.32,
            0.57,
            (-1) ** i * 12,
            0.31,
            0.005,
        )
    lock(
        "Glaze",
        [(0.028, -0.49, 1.02), (0.16, -0.812, 0.84), (0.23, -0.953, 0.54), (0.137, -0.966, 0.18)],
        0.036,
        tone=2,
        depth=0.30,
        stroke=0,
    )
    lock(
        "Split",
        [(0.035, -0.59, 0.98), (-0.08, -0.90, 0.68), (-0.26, -0.94, 0.37), (-0.375, -0.90, 0.10)],
        0.066,
        tone=2,
        depth=0.30,
        stroke=0.003,
    )
    lock(
        "Tuft",
        [(-0.14, 0.09, 1.14), (0.05, 0.04, 1.33), (0.34, 0.03, 1.34), (0.53, -0.05, 1.19)],
        0.060,
        (0, 0, 1),
        1,
        0.65,
        0.39,
        stroke=0.003,
    )
    lock(
        "Tuft",
        [(0.13, 0.01, 1.14), (-0.01, 0.08, 1.28), (-0.30, 0.02, 1.25), (-0.43, -0.05, 1.08)],
        0.033,
        (0, 0, 1),
        2,
        0.60,
        0.43,
        stroke=0,
    )
    return guides


def recolor(guide, palette):
    """Limit palette swaps to generated materials in this hierarchy."""
    root = guide.parent
    curves = root.children if root else (guide,)
    colors = {}
    count = 0
    for item in curves:
        preview = item.get("hgm_preview")
        if not preview or preview.get("hgm_guide") != item or not preview.data.materials:
            continue
        old = preview.data.materials[0]
        tone = old.get("hgm_tone") if old else None
        if tone is None:
            continue
        if tone not in colors:
            colors[tone] = lacquer(tone, palette)
        preview.data.materials[0] = colors[tone]
        count += 1
    return count
