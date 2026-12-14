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
    if palette == "moon":
        dark, mid, lit, tip, flash = [
            ("515675", "838ba9", "c8cfe3", "92accd", "d7deed"),
            ("777f9d", "a3acc6", "dfe4f4", "b4c6e3", "f6fbff"),
            ("828ba8", "b5bed4", "f2f5ff", "cee3f2", "ffffff"),
            ("5881a9", "98c7e0", "d6f5ff", "bffffb", "ffffff"),
        ][index]
    p = Paint(palette.title() + " · " + str(index), mid)
    p.mat["hgm_tone"] = index
    p.mat["hgm_palette"] = palette
    light = p.dot(-6, 2, (-0.52, -0.47, 0.73))
    pigment = p.ramp(
        -4.6, 2, light, [(0, dark), (0.065, dark), (0.15, mid), (0.51, mid), (0.76, lit), (1, lit)]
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
    # A soft edge light and a fine comb pattern follow the cross-section UV.
    wave = p.math("SINE", -7, 3, p.math("MULTIPLY", -8, 3, along.outputs["X"], 109))
    streak = p.math("POWER", -6, 3, p.math("ABSOLUTE", -7, 4, wave), 5)
    light_edge = p.dot(-6, 5, (0.85, 0.28, 0.44))
    reverse = p.dot(-6, 6, (-0.86, 0.4, 0.34))
    rim = p.math("MAXIMUM", -4, 5, light_edge, reverse)
    glimmer = p.math("MULTIPLY", -3, 4, p.math("POWER", -3.5, 5, rim, 6), 0.63)
    fine = p.math("MULTIPLY", -4, 3, streak, 0.005)
    silk = p.mix(-2, 3, p.math("ADD", -3, 3, glimmer, fine), pigment, rgba(flash))
    end = p.mix(-1, 1.8, fade, silk, rgba(tip))
    xx = p.math("MULTIPLY", -9, -1, x, x)
    arc = p.math("MULTIPLY", -8, -1, xx, 0.34)
    band = p.math("ADD", -7, -1, arc, z)
    variation = p.math("MULTIPLY", -7, -2.3, y, 0.09)
    height = p.math("ADD", -6, -1.2, band, variation)
    offset = p.math("SUBTRACT", -5, -1.2, height, 0.72 + 0.023 * index)
    distance = p.math("ABSOLUTE", -4, -1.2, offset)
    threshold = p.math("MULTIPLY", -4, -2.35, light, 0.036)
    second = p.math("ABSOLUTE", -3, -2.2, p.math("ADD", -4, -3.45, offset, 0.061))
    flick = p.math("LESS_THAN", -2, -2, second, p.math("MULTIPLY", -3, -3.4, light, 0.009))
    shine = p.math("LESS_THAN", -2.6, -0.5, distance, threshold)
    gleam = p.math(
        "MULTIPLY", -1, -1, p.math("MAXIMUM", -1.7, -1, shine, flick), 0.14 if palette == "moon" else 0.31
    )
    p.ink.location.x = 510
    next(n for n in p.tree.nodes if n.type == "OUTPUT_MATERIAL").location.x = 740
    return p.finish(p.mix(0.58, 1, gleam, end, rgba(flash)))


def outline(obj, ink, amount=0.008):
    ink.use_backface_culling = True
    obj.data.materials.append(ink)
    mod = obj.modifiers.new("Contour", "SOLIDIFY")
    mod.thickness = -amount
    mod.use_flip_normals = True
    mod.material_offset = 1
    mod.use_rim = False


def sculpt_flow(label, points):
    """Gather the hair behind the ear on one side of the part."""
    tucked = {
        "Ribbon": [
            (0.315, -0.311, 1.01),
            (0.647, -0.484, 0.721),
            (0.813, -0.384, 0.341),
            (0.864, -0.124, 0.174),
            (0.907, 0.143, -0.027),
            (0.881, 0.24, -0.567),
            (0.721, 0.058, -0.9),
        ],
        "Glass": [
            (0.665, -0.469, 0.702),
            (0.804, -0.413, 0.357),
            (0.866, -0.192, 0.172),
            (0.898, 0.092, 0.028),
            (0.897, 0.263, -0.297),
            (0.853, 0.269, -0.661),
        ],
        "Cheek": [
            (0.091, -0.104, 1.155),
            (0.55, -0.556, 0.894),
            (0.694, -0.641, 0.426),
            (0.686, -0.634, 0.026),
            (0.614, -0.605, -0.218),
            (0.462, -0.592, -0.349),
        ],
        "Temple": [
            (0.61, -0.426, 0.75),
            (0.724, -0.485, 0.406),
            (0.736, -0.406, 0.113),
            (0.723, -0.301, -0.084),
            (0.658, -0.248, -0.313),
            (0.581, -0.236, -0.461),
        ],
        "Tendril": [
            (0.623, -0.408, 0.438),
            (0.688, -0.411, -0.09),
            (0.631, -0.389, -0.344),
            (0.64, -0.328, -0.519),
            (0.569, -0.34, -0.659),
        ],
        "Kiss curl": [
            (0.51, -0.576, 0.636),
            (0.786, -0.51, 0.298),
            (0.877, -0.229, 0.148),
            (0.928, 0.13, -0.061),
            (0.923, 0.176, -0.511),
            (0.826, 0.105, -0.754),
        ],
        "Outer flick": [
            (0.24, 0, 1.15),
            (0.74, -0.171, 0.86),
            (0.984, -0.073, 0.292),
            (0.978, 0.146, -0.132),
            (0.946, 0.212, -0.523),
            (0.771, 0.186, -0.757),
        ],
    }
    if label in tucked and points[0][0] > 0:
        return [
            (
                x,
                y
                + (
                    0.24 * min(1, max(0, (0.42 - z) / 0.366))
                    if label in {"Outer flick", "Kiss curl", "Glass", "Ribbon"}
                    else 0
                ),
                z,
            )
            for x, y, z in tucked[label]
        ]
    result = []
    for x, y, z in points:
        if x > 0 and label in {"Crown", "Nape", "Lift", "Arc"} and y < 0.48:
            weight = min(1, max(0, (0.641 - z) / 0.49)) * min(1, max(0, (0.514 - y) / 0.438))
            y += 0.673 * weight
            x -= 0.145 * weight * max(0, min(1, (y - 0.235) * 2.75))
        if x > 0 and label == "Underlayer" and y < 0.45:
            y += 0.123 * min(1, max(0, (0.6 - z) * 2))
        if x < 0 and label in {"Ribbon", "Glass", "Kiss curl", "Tendril"}:
            z += min(0, z + 0.16) * 0.087
        if label == "Fringe" and z < 0.45:
            x -= 0.048 * (1 - z / 0.45)
        result.append((x, y, z))
    return result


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
        # Keep the silhouette in a few broad masses. Fine lifts and arcs
        # taper inside this envelope except for the part on the left.
        points = sculpt_flow(label, points)
        curve = create_guide(context, points)
        curve.name = f"{len(guides) + 1:02d} · {label}"
        curve["hgm_across"] = axis
        curve.parent = root_object
        cfg = curve.hgm_style
        cfg.shape = "clump"
        cfg.root, cfg.middle, cfg.tip = root * width, width, 0.002
        cfg.samples, cfg.sides = 48, 16
        cfg.depth = depth
        cfg.peak = peak
        cfg.sweep = 0.33 if len(guides) % 2 else -0.22
        cfg.ridge = 0.34
        cfg.twist = roll
        obj, _ = update_preview(context, curve)
        obj.data.materials.append(colors[tone])
        if stroke:
            outline(obj, ink, stroke * 0.64)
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
                around(0.907, 0.11, a + d * 0.45),
                around(0.843, -0.516, a + d),
                around(0.759, -0.733 + 0.063 * cos(j * 1.9), a + 0.117 + d),
                around(0.637, -0.942 + 0.068 * cos(j * 1.9), a + 0.24 + d),
            ],
            0.484,
            (cos(a), sin(a), 0),
            0 if j % 3 else 1,
            0.45,
            0.616,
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
                    (0.61, -0.923 + 0.078 * sin(j * 1.12)),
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
        end = -0.735 + 0.165 * cos(j * 1.74)
        flow = sin(j * 1.44 + 0.33)

        def fan(r, z, da):
            return (r * sin(a + da), -r * cos(a + da) + 0.10, z)

        lock(
            "Crown",
            [
                fan(-0.079, 1.121, -0.38),
                fan(0.117, 1.181, -0.22),
                fan(0.49, 1.10, -0.18),
                fan(0.88, 0.78, -0.11),
                fan(1.013, 0.29, -0.04 + 0.082 * flow),
                fan(1.022, -0.16, 0.04 + 0.118 * flow),
                fan(0.986 + 0.042 * cos(j * 4), end + 0.108, 0.147 + 0.16 * flow),
                fan(0.888 + 0.101 * cos(j * 4), end, 0.247 + 0.207 * flow),
            ],
            0.37 + 0.07 * sin(j),
            (cos(a), sin(a), 0),
            1 + j % 2,
            0.31,
            0.585,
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
                sweep(0.932, 0.74, -0.12),
                sweep(1.101, 0.22 + 0.1 * cos(j), 0.017),
                sweep(1.094, -0.24, 0.127),
                sweep(1.082, -0.589 - 0.106 * cos(j), 0.316),
            ],
            0.043 + 0.028 * (j % 2),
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
            "Parting",
            mirror(
                [
                    (0.01, -0.068, 1.156),
                    (0.314, -0.383, 1.001),
                    (0.587, -0.475, 0.745),
                    (0.684, -0.466, 0.366),
                    (0.733, -0.353, 0.025),
                    (0.621, -0.469, -0.129),
                ]
            ),
            0.497,
            (0.71, 0.695 * side, 0),
            0,
            0.43,
            0.521,
            15 * side,
        )
        lock(
            "Countercurve",
            mirror(
                [
                    (0.11, 0.252, 1.153),
                    (0.463, 0.465, 0.955),
                    (0.761, 0.562, 0.514),
                    (0.826, 0.604, -0.067),
                    (0.776, 0.61, -0.672),
                    (0.663, 0.55, -0.907),
                    (0.514, 0.51, -0.966),
                ]
            ),
            0.361,
            (0.581, -0.814 * side, 0),
            1,
            0.313,
            0.614,
            19 * side,
        )
        lock(
            "Kiss curl",
            mirror(
                [
                    (0.51, -0.576, 0.636),
                    (0.817, -0.549, 0.153),
                    (0.833, -0.525, -0.371),
                    (0.904, -0.529, -0.725),
                    (0.744, -0.587, -0.908 + 0.104 * side),
                    (0.569, -0.557, -1.078 + 0.095 * side),
                ]
            ),
            0.039,
            (0.81, 0.54 * side, 0),
            2,
            0.38,
            0.561,
            stroke=0.003,
        )
        lock(
            "Outer flick",
            mirror(
                [
                    (0.24, 0, 1.15),
                    (0.74, -0.22, 0.86),
                    (0.97, -0.22, 0.29),
                    (1, -0.22, -0.28),
                    (0.912, -0.131, -0.876),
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
                    (0.907, -0.5, -0.624),
                    (0.665, -0.585, -1.049 + 0.077 * side),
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
                    (0.773, -0.536, -0.597),
                    (0.665, -0.576, -0.92 + 0.074 * side),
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
                    (0.736, -0.612, 0.416),
                    (0.715, -0.636, -0.038),
                    (0.605, -0.619, -0.284),
                    (0.389, -0.591, -0.387 + 0.025 * side),
                ]
            ),
            0.269,
            (0.93, 0.35 * side, 0),
            2,
            0.41,
            0.632,
            -16 * side,
        )
        lock(
            "Wisp",
            mirror(
                [
                    (0.626, -0.64, 0.445),
                    (0.678, -0.729, 0.044),
                    (0.609, -0.712, -0.196),
                    (0.493, -0.645, -0.315),
                ]
            ),
            0.031,
            tone=1,
            depth=0.5,
            stroke=0,
        )
        lock(
            "Temple",
            mirror(
                [
                    (0.61, -0.38, 0.75),
                    (0.811, -0.45, 0.27),
                    (0.76, -0.502, -0.131),
                    (0.641, -0.513, -0.383),
                    (0.432, -0.557, -0.465 + 0.02 * side),
                ]
            ),
            0.225,
            (0.89, 0.44 * side, 0),
            1,
            0.40,
            0.61,
            11 * side,
        )
        lock(
            "Tendril",
            mirror(
                [
                    (0.623, -0.417, 0.438),
                    (0.71, -0.448, -0.097),
                    (0.618, -0.48, -0.422),
                    (0.557, -0.465, -0.648),
                    (0.516, -0.493, -0.781 + 0.046 * side),
                ]
            ),
            0.112,
            (1, 0, 0),
            2,
            0.33,
            0.48,
            -10 * side,
            stroke=0.004,
        )
        lock(
            "Slip",
            mirror(
                [
                    (0.572, -0.427, 0.73),
                    (0.918, -0.42, 0.403),
                    (0.994, -0.42, 0.24),
                    (1.052 - 0.04 * side, -0.386, 0.169 - 0.075 * side),
                    (1.142 - 0.076 * side, -0.315, 0.174 - 0.14 * side),
                ]
            ),
            0.158,
            (0.6, 0.345 * side, 0.7),
            2,
            0.4,
            0.682,
            -17 * side,
        )
        lock(
            "Split end",
            mirror(
                [
                    (0.835, -0.286, 0.609),
                    (0.962, -0.409, 0.27),
                    (1.033 - 0.036 * side, -0.37, 0.087 - 0.091 * side),
                    (1.106 - 0.064 * side, -0.36, 0.076 - 0.152 * side),
                ]
            ),
            0.071,
            (0.6, 0.345 * side, 0.7),
            1,
            0.41,
            0.66,
            -20 * side,
        )
        lock(
            "Arc",
            mirror([(0.46, -0.19, 1.06), (0.90, -0.24, 0.72), (1.105, -0.27, 0.25), (1.042, -0.274, -0.083)]),
            0.022,
            axis,
            2,
            0.57,
            0.44,
            stroke=0,
        )
    # Fringe: broad sections with a staggered eye line and off-center part.
    fringe = [
        (-0.704, -0.556, 0.008, 0.39),
        (-0.554, -0.496, 0.187, 0.37),
        (-0.367, -0.439, 0.29, 0.358),
        (-0.191, -0.079, 0.012, 0.404),
        (0.007, 0.237, -0.044, 0.493),
        (0.306, 0.522, 0.147, 0.377),
        (0.469, 0.538, 0.186, 0.315),
        (0.693, 0.61, 0.037, 0.30),
    ]
    for i, (x, tx, z, w) in enumerate(fringe):
        reach = abs(x)
        layer = 0.026 * (i % 3)
        lock(
            "Fringe",
            [
                (-0.057, 0.012, 1.154),
                (x * 0.51 + 0.06, -0.45, 1.075 - 0.11 * reach),
                (x * 0.89 + 0.04, -0.761 + 0.39 * reach**2 - layer, 0.80),
                (x, -0.865 + 0.37 * reach**2 - layer, 0.47),
                (
                    (x + tx) * 0.5 - (0.073 if i in {3, 4, 5} else 0.015),
                    -0.846 + 0.365 * reach**2 - layer,
                    0.217 + 0.59 * z,
                ),
                (tx, -0.765 + 0.315 * abs(tx) ** 2 - layer, z),
            ],
            w,
            (1, 0, 0),
            1 + i % 2,
            0.32,
            0.641,
            (-1) ** i * 19,
            0.31,
            0.005,
        )
    lock(
        "Glaze",
        [
            (0.034, -0.49, 1.02),
            (-0.014, -0.833, 0.772),
            (0.004, -0.989, 0.452),
            (0.064, -0.949, 0.181),
            (0.116, -0.838, 0.038),
        ],
        0.036,
        tone=2,
        depth=0.30,
        stroke=0,
    )
    lock(
        "Split",
        [
            (0.035, -0.59, 0.98),
            (-0.123, -0.876, 0.643),
            (-0.212, -0.94, 0.323),
            (-0.18, -0.912, 0.097),
            (-0.056, -0.784, -0.036),
        ],
        0.066,
        tone=2,
        depth=0.30,
        stroke=0.003,
    )
    lock(
        "Tuft",
        [(-0.14, 0.09, 1.14), (0.103, -0.039, 1.239), (0.422, -0.111, 1.16), (0.648, -0.11, 0.928)],
        0.060,
        (0, 0, 1),
        1,
        0.65,
        0.39,
        stroke=0.003,
    )
    lock(
        "Tuft",
        [(0.13, 0.01, 1.14), (-0.114, 0.046, 1.20), (-0.374, 0.062, 1.10), (-0.519, -0.059, 0.988)],
        0.033,
        (0, 0, 1),
        2,
        0.60,
        0.43,
        stroke=0,
    )
    lock(
        "Overfall",
        [
            (0.043, -0.036, 1.178),
            (-0.069, -0.514, 1.077),
            (0.008, -0.853, 0.817),
            (0.171, -0.98, 0.575),
            (0.297, -0.975, 0.457),
        ],
        0.122,
        (1, 0, 0),
        2,
        0.32,
        0.545,
        11,
        stroke=0.003,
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
