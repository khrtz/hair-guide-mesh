"""Check the control cage without requiring Blender in CI."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from head_cage import build  # noqa: E402


def test_closed_quad_skin():
    cage = build()
    directed = Counter((f[k - 1], f[k]) for f in cage.faces for k in range(4))
    assert all(len(set(f)) == len(f) == 4 for f in cage.faces)
    assert all(directed[a, b] == directed[b, a] == 1 for a, b in directed)
    assert len(cage.points) - len(directed) // 2 + len(cage.faces) == 2
    edges = {i: set() for i in range(len(cage.points))}
    for a, b in directed:
        edges[a].add(b)
    seen = {0}
    stack = [0]
    while stack:
        for node in edges[stack.pop()] - seen:
            stack.append(node)
            seen.add(node)
    assert len(seen) == len(cage.points)
    for name, vertices in cage.groups.items():
        if name.startswith(("Lid", "Lip")):
            assert all(directed[i, j] for i, j in zip(vertices, vertices[1:] + vertices[:1]))


@pytest.mark.parametrize("blink,smile", [(0, 0), (0.5, 0), (1, 0), (0, 1), (1, 1)])
def test_expression_cage(blink, smile):
    cage = build()
    assert set(cage.blink).isdisjoint(cage.smile)
    xyz = np.array(cage.points)
    for offsets, value in ((cage.blink, blink), (cage.smile, smile)):
        for i, offset in offsets.items():
            xyz[i] += value * np.array(offset)
    assert np.isfinite(xyz).all()
    a, b, c, d = xyz[cage.faces].transpose(1, 0, 2)
    assert np.linalg.norm(np.cross(c - a, d - b), axis=1).min() > 1e-8
    for side in ("L", "R"):
        ring = xyz[cage.groups[f"Lid {side} · 3"]]
        gap = ring[18, 2] - ring[6, 2]
        assert 0 < gap < 0.003 if blink == 1 else gap > 0.075
    jaw = xyz[cage.groups["Jaw · 6"]]
    np.testing.assert_allclose(jaw, jaw[::-1] * [-1, 1, 1], atol=1e-9)
