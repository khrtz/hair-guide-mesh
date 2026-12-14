"""Continuous garment UVs and a two-tone embroidered sky chart."""

import bpy
import numpy as np


def chart():
    # Author in pattern coordinates, centered on the front seam. The left
    # and right edges of the image meet along the center of the back.
    w, h = 2048, 768
    x = np.abs((np.arange(w) + 0.5) / w - 0.5)[None, :] * 48
    y = (np.arange(h)[:, None] + 0.5) * 20 / h
    gold = np.zeros((h, w), np.float32)
    blue = np.zeros_like(gold)

    def band(dst, dist, thickness):
        np.maximum(dst, np.clip((thickness - abs(dist)) * 31 + 0.5, 0, 1), out=dst)

    def star(dst, a, b, r):
        d = np.sqrt(abs((x - a) / r)) + np.sqrt(abs((y - b) / r))
        band(dst, d, 1)
        band(dst, np.hypot(x - a, y - b), 0.162 * r)

    def arc(dst, a, b, r, s, width):
        d = np.hypot((x - a) / r, (y - b) / s)
        band(dst, d - 1, width / max(r, s))

    def line(dst, a, b, c, d, r):
        t = np.clip(((x - a) * (c - a) + (y - b) * (d - b)) / ((c - a) ** 2 + (d - b) ** 2), 0, 1)
        band(dst, np.hypot(x - a - (c - a) * t, y - b - (d - b) * t), r)

    # Luminous binding on the front, crescent-shaped leaves and star knots.
    for dx in (-1, 1):
        band(blue, x - (6.5 + dx * 0.40), 0.018)
        band(gold, x - (6.5 + dx * 0.46), 0.022)
        for center in [4.7, 7.2, 9.7]:
            t = (y - center) / 1.75
            wing = 6.5 + dx * (0.035 + 0.268 * np.sin(t * 2.28))
            half = 0.067 * np.sin(np.pi * np.clip(t, 0, 1))
            np.maximum(blue, np.clip((half - abs(x - wing)) * 44, 0, 1), out=blue)
    for y0 in (4.45, 6.93, 9.45, 11.94):
        star(blue, 6.5, y0, 0.325)
        star(gold, 6.5, y0, 0.161)
    # One radial motif continues around the setting of the central stone.
    arc(gold, 0, 6, 2.471, 2.5, 0.039)
    arc(blue, 0, 6, 2.678, 2.72, 0.041)
    for a in np.linspace(0, np.pi, 19):
        t, s = np.sin(a), np.cos(a)
        line(gold, t * 2.51, s * 2.54 + 6, t * 2.65, s * 2.70 + 6, 0.026)
    for level in (3.43, 8.57):
        star(gold, 0, level, 0.36)
    line(gold, 0, 8.62, 0, 12.6, 0.031)
    line(gold, 0, 1.1, 0, 3.25, 0.033)
    star(gold, 0, 10.45, 0.42)
    # Stars on the sleeve and a large compass rose centered across the back seam.
    for a, b, size in [
        (11.23, 6.33, 0.391),
        (11.81, 7.25, 0.132),
        (12.29, 5.66, 0.237),
        (11.65, 5.14, 0.104),
    ]:
        star(gold, a, b, size)
    line(gold, 11.23, 6.33, 12.29, 5.66, 0.021)
    line(gold, 11.23, 6.33, 11.81, 7.25, 0.017)
    for r in (1.21, 1.36):
        arc(gold, 24, 6.33, r, r * 2.06, 0.039)
    star(gold, 24, 6.33, 1.47)
    star(blue, 24, 6.33, 0.90)
    star(gold, 24, 6.33, 0.56)
    for a in np.linspace(0, np.pi, 11):
        star(gold, 24 - 1.29 * np.sin(a), 6.33 + 2.63 * np.cos(a), 0.139)
    # The collar folds down along the same material coordinates.
    line(blue, 0, 15.35, 0, 17.69, 0.13)
    for r in [1.9, 4.7, 7.5, 10.3, 13.1, 15.9, 18.7, 21.5]:
        star(gold, r, 16.46, 0.52)
    image = bpy.data.images.new("Iris · Celestial embroidery", width=w, height=h, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack((gold, blue, np.zeros_like(blue), np.ones_like(blue))).ravel())
    image.pack()
    return image


def lay_pattern(coat, ids, outer, inner, materials):
    mesh = coat.data
    uv = mesh.uv_layers.new(name="Mantle · Back seam")
    coords = {v: (i, j) for (i, j), v in ids.items()}
    # Inside the 4 x 4 placket opening, build concentric UV rings.
    for v in inner:
        x, _, z = mesh.vertices[v].co
        coords[v] = (x * 10, 6 + (z + 1.573) * 10)
    for e in mesh.edges:
        a, b = (coords[v][0] for v in e.vertices)
        e.use_seam = a == b == -24
    for face in mesh.polygons:
        positive = any(coords[v][0] > 20 for v in face.vertices)
        for k in face.loop_indices:
            u, v = coords[mesh.loops[k].vertex_index]
            if positive and u == -24:
                u = 24
            uv.uv[k].vector = (0.5 + u / 48, v / 20)
    # Match the seam on the other side of the inset too.
    assert all(i in coords for i in outer)
    image = chart()
    for mat in materials:
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        output = next(n for n in nodes if n.type == "EMISSION")
        base = output.inputs[0].links[0].from_socket
        sampler = nodes.new("ShaderNodeTexImage")
        sampler.image = image
        sampler.location = (-280, -294)
        split = nodes.new("ShaderNodeSeparateXYZ")
        split.location = (60, -294)
        links.new(sampler.outputs[0], split.inputs[0])
        for index, rgb in [(1, (0.018, 0.069, 0.123, 1)), (0, (1, 0.681, 0.286, 1))]:
            mix = nodes.new("ShaderNodeMixRGB")
            mix.location = (210 + (1 - index) * 215, 0)
            links.new(split.outputs[index], mix.inputs[0])
            links.new(base, mix.inputs[1])
            mix.inputs[2].default_value = rgb
            base = mix.outputs[0]
        links.new(base, output.inputs[0])
        output.location = (654, 0)
        next(n for n in nodes if n.type == "OUTPUT_MATERIAL").location = (889, 0)
