"""Subdivision control cage. One connected skin from the crown to the collar."""

from math import cos, exp, pi, sin, sqrt

import numpy as np

# z at the midline, half-width, front, back, rise at the hinge and nape.
# The lower rows turn underneath the chin and continue down the throat.
SECTIONS = [
    (-1.24, 0.293, -0.179, 0.340, 0, 0),
    (-1.09, 0.237, -0.134, 0.316, 0, 0),
    (-0.876, 0.215, -0.115, 0.298, 0.028, 0.058),
    (-0.706, 0.221, -0.145, 0.310, 0.064, 0.137),
    (-0.683, 0.246, -0.252, 0.345, 0.079, 0.16),
    (-0.722, 0.292, -0.421, 0.372, 0.14, 0.221),
    (-0.738, 0.366, -0.521, 0.409, 0.177, 0.26),
    (-0.701, 0.449, -0.605, 0.46, 0.17, 0.255),
    (-0.627, 0.528, -0.636, 0.494, 0.13, 0.216),
    (-0.544, 0.579, -0.643, 0.528, 0.09, 0.169),
    (-0.478, 0.613, -0.656, 0.56, 0.063, 0.144),
    (-0.416, 0.634, -0.657, 0.592, 0.035, 0.115),
    (-0.367, 0.652, -0.664, 0.619, 0.013, 0.085),
    (-0.319, 0.667, -0.672, 0.644, 0, 0.051),
    (-0.272, 0.683, -0.676, 0.654, 0, 0.023),
    (-0.188, 0.69, -0.675, 0.685, 0, 0.009),
    (-0.096, 0.698, -0.681, 0.713, 0, 0),
    (0.003, 0.712, -0.701, 0.747, 0, 0),
    (0.153, 0.731, -0.717, 0.768, 0, 0),
    (0.224, 0.748, -0.724, 0.78, 0, 0),
    (0.362, 0.757, -0.715, 0.775, 0, 0),
    (0.552, 0.72, -0.674, 0.733, 0, 0),
    (0.722, 0.648, -0.585, 0.645, 0, 0),
    (0.875, 0.511, -0.464, 0.515, 0, 0),
    (0.978, 0.343, -0.316, 0.347, 0, 0),
]
ANGLES = [0, 0.067, 0.139, 0.228, 0.332, 0.446, 0.568, 0.696, 0.821, 0.96, 1.12, 1.341, pi / 2]
ANGLES.extend(pi / 2 + i * pi / 24 for i in range(1, 13))


def bell(x, z, w, h):
    return exp(-((x / w) ** 2) - (z / h) ** 2)


def relief(x, z):
    return (
        -0.076 * bell(x, z + 0.297, 0.068, 0.073)
        - 0.044 * bell(x, z + 0.204, 0.066, 0.16)
        - 0.012 * bell(x, z + 0.488, 0.183, 0.085)
        + 0.026 * bell(abs(x) - 0.34, z + 0.092, 0.21, 0.115)
        - 0.023 * bell(abs(x) - 0.399, z + 0.252, 0.171, 0.134)
    )


def sheet(x, z):
    """Depth of the face away from the recessed sockets."""
    j = next(k for k in range(9, len(SECTIONS)) if z < SECTIONS[k][0])
    a, b = np.asarray(SECTIONS[j - 1]), np.asarray(SECTIONS[j])
    _, w, front, back, _, _ = a + (b - a) * ((z - a[0]) / (b[0] - a[0]))
    r = x / w
    return (
        0.5 * (front + back)
        - 0.5 * (back - front) * sqrt(max(0, 1 - r * r)) * (1 + 0.225 * r * r)
        + relief(x, z)
    )


def skull(i, j):
    a = ANGLES[abs(i)]
    if j <= 4:
        a = a + (abs(i) * pi / 24 - a) * min(1, (5 - j) / 3)
    z, w, front, back, hinge, nape = SECTIONS[j]
    u, v = sin(a), cos(a)
    x = w * u * (-1 if i < 0 else 1)
    z += hinge * u * u + nape * min(0, v) ** 2
    y = (front + back) * 0.5 - (back - front) * 0.5 * v
    if j >= 5 and v > 0:
        y -= (back - front) * 0.5 * v * 0.225 * u * u
        y += relief(x, z)
    return x, y, z


def cornea(x, z):
    # A flattened globe. Its perimeter sits behind the lid return.
    dx = abs(x) - 0.337
    return -0.621 + 0.422 * dx + 1.16 * dx * dx + 0.79 * (z + 0.095) ** 2


def eye_point(t, upper):
    f = max(0, sin(pi * t))
    z = -0.121 + 0.059 * t + (0.074 * f**0.75 if upper else -0.09 * f**0.91)
    return 0.128 + 0.424 * t, z


class Cage:
    def __init__(self):
        self.points = []
        self.faces = []
        self.material = []
        self.groups = {}
        self.smile = {}
        self.blink = {}

    def point(self, p):
        self.points.append(tuple(p))
        return len(self.points) - 1

    def quad(self, face, slot=0):
        self.faces.append(tuple(face))
        self.material.append(slot)

    def bridge(self, outer, inner, slot=0):
        for k in range(len(outer)):
            self.quad((outer[k - 1], outer[k], inner[k], inner[k - 1]), slot(k) if callable(slot) else slot)

    def cap(self, rim, slot=0, bulge=0):
        # Harmonic interior with a square quad layout. No radial fan or n-gon.
        n = len(rim) // 4
        ids = np.zeros((n + 1, n + 1), int)
        xyz = np.zeros((n + 1, n + 1, 3))
        along = list(range(n))
        border = (
            [(i, 0) for i in along]
            + [(n, i) for i in along]
            + [(n - i, n) for i in along]
            + [(0, n - i) for i in along]
        )
        xyz[:] = np.mean([self.points[k] for k in rim], axis=0)
        for k, ij in zip(rim, border, strict=True):
            ids[ij] = k
            xyz[ij] = self.points[k]
        for _ in range(80):
            xyz[1:-1, 1:-1] = 0.25 * (xyz[:-2, 1:-1] + xyz[2:, 1:-1] + xyz[1:-1, :-2] + xyz[1:-1, 2:])
        for i in range(1, n):
            for j in range(1, n):
                xyz[i, j, 2] += bulge * max(
                    0, 1 - (xyz[i, j, 0] / 0.343) ** 2 - ((xyz[i, j, 1] - 0.016) / 0.332) ** 2
                )
                ids[i, j] = self.point(xyz[i, j])
        for i in along:
            for j in along:
                self.quad((ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]), slot)


def perimeter(a, b, j):
    """Start at the inner corner, then follow the lower arc and return above."""
    return (
        [(a, j), (a, j - 1)]
        + [(i, j - 2) for i in range(a, b + 1)]
        + [(b, j - 1), (b, j), (b, j + 1)]
        + [(i, j + 2) for i in range(b, a - 1, -1)]
        + [(a, j + 1)]
    )


def socket(mesh, border, side):
    tag = "L" if side > 0 else "R"
    # 24 edges around each eye. Lower and upper rim share both canthi.
    outer = border
    for layer in range(6):
        ring = []
        for k in range(24):
            t = min(k, 24 - k) / 12
            upper = k > 12
            part = sin(pi * t)
            x, z = eye_point(t, upper)
            stretch = 2 * t - 1
            x += stretch * (0.41 + 0.59 * t) * [0.052, 0.034, 0.021, 0.003, 0.006, 0.032][layer]
            margin = (0.009 + 0.056 * t) * part**0.48 if upper else (0.0018 + 0.006 * t) * part**0.63
            z += (1 if upper else -1) * (
                [0.065, 0.031, 0, 0, 0.002, 0.038][layer] * part**0.54 + (margin if layer <= 2 else 0)
            )
            if k == 12 and layer <= 2:
                z += 0.018
            x *= side
            y = cornea(x, z)
            if layer < 2:
                y = sheet(x, z) - (0.003 if layer == 0 else 0.011)
            else:
                y += [0, 0, -0.042, -0.033, 0.014, 0.112][layer]
            if layer == 0:
                # Ease into the rectangular temple and cheek grid instead of
                # stacking long diagonal quads at the outer canthus.
                px, py, pz = mesh.points[border[k]]
                blend = 0.26 + 0.12 * part
                x = x * (1 - blend) + px * blend
                y = y * (1 - blend) + py * blend
                z = z * (1 - blend) + pz * blend
            v = mesh.point((x, y, z))
            ring.append(v)
            if 0 < layer < 5 and k not in (0, 12):
                line = -0.113 + 0.056 * t - 0.052 * part
                dz = (line - z) * [0, 0.46, 1, 1, 1, 0][layer]
                dz += (1 if upper else -1) * (0.0004 if layer != 4 else 0.0008) * part
                if layer == 2:
                    dz += margin if upper else -margin
                mesh.blink[v] = (
                    0,
                    cornea(x, z + dz) - cornea(x, z) + (0.012 * part if not upper and layer in (3, 4) else 0),
                    dz,
                )

        def ink(k):
            if layer == 3:
                return 1 if k > 12 or k == 0 else 2
            return (1 if k > 12 or k == 0 else 2) if layer == 4 else (3 if layer == 5 else 0)

        mesh.bridge(outer, ring, ink)
        mesh.groups[f"Lid {tag} · {layer}"] = ring
        outer = ring
    mesh.cap(outer[3:] + outer[:3], 3)


def lips(mesh, border):
    outer = border
    for layer, (width, height, forward) in enumerate(
        [
            (0.224, 0.081, 0.001),
            (0.177, 0.044, 0.005),
            (0.15, 0.026, 0.014),
            (0.143, 0.006, 0.012),
            (0.139, 0.003, -0.005),
            (0.153, 0.021, -0.047),
            (0.159, 0.051, -0.109),
        ]
    ):
        ring = []
        for k in range(28):
            u = (min(k, 28 - k) - 7) / 7
            f = max(0, 1 - u * u)
            x = u * width
            top = k > 14
            z = (
                -0.494
                + 0.008 * u * u
                + height * f**0.72 * (0.79 + 0.19 * sin(abs(u) * pi * 2) if top else -1)
            )
            y = sheet(x, z) - forward * (0.45 + 0.55 * f)
            v = mesh.point((x, y, z))
            ring.append(v)
        mesh.bridge(outer, ring, 0 if layer < 4 else (4 if layer == 4 else 3))
        mesh.groups[f"Lip · {layer}"] = ring
        outer = ring
    mesh.cap(outer[3:] + outer[:3], 3)
    # Keep adjacent loops and the inside of the mouth moving together.
    for v, (x, y, z) in enumerate(mesh.points):
        if y < -0.49 and abs(z + 0.49) < 0.18 and abs(x) < 0.42:
            weight = bell(abs(x) - 0.157, z + 0.482, 0.115, 0.094) * (1 - exp(-((x / 0.09) ** 2)))
            mesh.smile[v] = (0.088 * x * weight, 0.006 * weight, 0.032 * weight)


def ear(mesh, border, side):
    # A hand-shaped side profile, from tragus around the lobe to the helix.
    # The four patches follow the same 16 boundary edges into the cranium.
    tag = "L" if side > 0 else "R"
    rim = [
        (-0.104, 0.004),
        (-0.095, -0.052),
        (-0.071, -0.103),
        (-0.039, -0.144),
        (0.002, -0.164),
        (0.042, -0.15),
        (0.075, -0.101),
        (0.103, -0.035),
        (0.119, 0.029),
        (0.115, 0.086),
        (0.097, 0.125),
        (0.064, 0.158),
        (0.014, 0.164),
        (-0.035, 0.151),
        (-0.078, 0.113),
        (-0.101, 0.058),
    ]
    outer = border
    for title, scale, projection in [
        ("Root", 0.90, 0.717),
        ("Helix", 1.0, 0.785),
        ("Crest", 0.88, 0.817),
        ("Scapha", 0.745, 0.765),
        ("Antihelix", 0.59, 0.787),
        ("Concha", 0.43, 0.738),
        ("Bowl", 0.235, 0.716),
    ]:
        ring = []
        for k, (y, z) in enumerate(rim):
            front = exp(-(((k - 1) / 1.3) ** 2))
            lobe = exp(-(((k - 4) / 1.5) ** 2))
            u = y * scale + 0.018
            v = z * scale - 0.141
            x = projection + z * 0.095 + y * 0.102
            if title in {"Scapha", "Antihelix", "Concha"}:
                u += front * 0.033
                x += front * 0.038 + lobe * 0.021
            if title in {"Bowl", "Concha"}:
                u -= 0.014 if title == "Bowl" else 0.008
                v -= 0.016 if title == "Bowl" else 0.008
            if title == "Antihelix":
                u -= 0.022 * exp(-(((k - 10) / 2.25) ** 2))
            if title == "Crest":
                x -= front * 0.035
            ring.append(mesh.point((side * x, u, v)))
        mesh.bridge(outer, ring)
        mesh.groups[f"Ear {tag} · {title}"] = ring
        outer = ring
    start = len(mesh.points)
    mesh.cap(outer[2:] + outer[:2])
    mesh.groups[f"Ear {tag} · Floor"] = list(range(start, len(mesh.points)))


def build():
    mesh = Cage()
    ids = {}

    def vertex(i, j):
        key = (i if i < 24 else -24, j)
        if key not in ids:
            ids[key] = mesh.point(skull(*key))
        return ids[key]

    for j in range(len(SECTIONS) - 1):
        for i in range(-24, 24):
            col = i if i >= 0 else -i - 1
            if (
                (2 <= col < 10 and 14 <= j < 18)
                or (col < 5 and 8 <= j < 12)
                or (11 <= col < 15 and 13 <= j < 17)
            ):
                continue
            mesh.quad([vertex(i, j), vertex(i + 1, j), vertex(i + 1, j + 1), vertex(i, j + 1)])
    for j in (0, len(SECTIONS) - 1):
        loop = [vertex((i + 24) % 48 - 24, j) for i in range(-6, 42)]
        mesh.cap(loop[::-1] if not j else loop, bulge=0.065 if j else 0)
    for j in [4, 5, 6, 7]:
        mesh.groups[f"Jaw · {j}"] = [vertex(i, j) for i in range(-12, 13)]
    lips(mesh, [vertex(i, j) for i, j in perimeter(-5, 5, 10)])
    for side in (-1, 1):
        start = len(mesh.faces)
        socket(mesh, [vertex(side * i, j) for i, j in perimeter(2, 10, 16)], side)
        ear(mesh, [vertex(side * i, j) for i, j in perimeter(11, 15, 15)], side)
        if side < 0:
            mesh.faces[start:] = [f[::-1] for f in mesh.faces[start:]]
    # Relax the cheek patch where the eye and jaw grids meet. Preserve
    # the eyelid margins and the nose bridge during tangential smoothing.
    edges = [set() for _ in mesh.points]
    for face in mesh.faces:
        for k, i in enumerate(face):
            edges[i].update((face[k - 1], face[(k + 1) % 4]))
    fixed = set(
        i
        for name, row in mesh.groups.items()
        if name.startswith("Lid") and not name.endswith("0")
        for i in row
    )
    for _ in range(3):
        before = np.array(mesh.points)
        for i, (x, y, z) in enumerate(before):
            if i in fixed or y > -0.15 or not (-0.465 < z < 0.03 and 0.19 < abs(x) < 0.66):
                continue
            weight = 0.53 * bell(abs(x) - 0.412, z + 0.279, 0.26, 0.148)
            average = before[list(edges[i])].mean(axis=0)
            mesh.points[i] = tuple(before[i] + (average - before[i]) * weight)
    return mesh
