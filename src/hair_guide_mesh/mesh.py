"""Arc-length sampling and transported frames for editable hair guides."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, radians
from operator import index
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

Vector = NDArray[np.float64]


@dataclass(frozen=True)
class Guide:
    points: ArrayLike
    widths: tuple[float, float, float] = (0.06, 0.10, 0.006)
    depth_ratio: float = 0.35
    samples: int = 24
    sides: int = 8
    shape: Literal["clump", "ribbon"] = "clump"
    up: tuple[float, float, float] = (0, 0, 1)
    twist_degrees: float = 0
    ridge: float = 0.0
    peak: float = 0.45
    sweep: float = 0.0


@dataclass(frozen=True)
class HairMesh:
    positions: Vector
    normals: Vector
    uv: Vector
    triangles: NDArray[np.int32]
    centerline: Vector


def _unit(a: Vector) -> Vector:
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


def _centerline(raw: ArrayLike, samples: int) -> tuple[Vector, Vector]:
    points = np.asarray(raw, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all():
        raise ValueError("provide at least two finite 3D guide points")
    distance = np.linalg.norm(np.diff(points, axis=0), axis=1)
    if not np.isfinite(distance).all():
        raise ValueError("guide distances exceed numeric range")
    points = points[np.r_[True, distance > 0]]
    if len(points) < 2:
        raise ValueError("guide has zero length")
    steps = np.r_[0, np.cumsum(distance[distance > 0])]
    if not np.isfinite(steps[-1]) or (np.diff(steps) == 0).any():
        raise ValueError("guide arc length is outside supported precision")
    curve = np.column_stack([np.interp(np.linspace(0, steps[-1], samples), steps, axis) for axis in points.T])
    delta = np.diff(curve, axis=0)
    if (np.linalg.norm(delta, axis=1) <= steps[-1] * 1e-12).any():
        raise ValueError("adjacent resampled guide points overlap")
    edges = _unit(delta)
    tangents = np.vstack([edges[0], edges[:-1] + edges[1:], edges[-1]])
    if (np.linalg.norm(tangents, axis=1) < 1e-9).any():
        raise ValueError("guide reverses direction at a cusp")
    return curve, _unit(tangents)


def _frames(tangents: Vector, up: Vector, twist: float) -> tuple[Vector, Vector]:
    tangent = tangents[0]
    start = up - (up @ tangent) * tangent
    if np.linalg.norm(start) < 1e-9:
        basis = np.eye(3)[np.argmin(np.abs(tangent))]
        start = basis - (basis @ tangent) * tangent
    x = [_unit(start)]
    for a, b in zip(tangents, tangents[1:]):
        axis = np.cross(a, b)
        dot = float(a @ b)
        if dot < -1 + 1e-9:
            raise ValueError("guide frame rotates 180 degrees in one step")
        old = x[-1]
        cross = np.cross(axis, old)
        moved = old + cross + np.cross(axis, cross) / (1 + dot)
        x.append(_unit(moved - (moved @ b) * b))
    axes = np.asarray(x)
    angles = np.linspace(0, radians(twist), len(tangents))[:, None]
    first = np.cos(angles) * axes + np.sin(angles) * np.cross(tangents, axes)
    return first, np.cross(tangents, first)


def build_mesh(guide: Guide) -> HairMesh:
    samples, sides = index(guide.samples), index(guide.sides)
    if samples < 2 or sides < 3 or guide.shape not in ("clump", "ribbon"):
        raise ValueError("samples >= 2, sides >= 3, and a supported shape are required")
    if len(guide.widths) != 3 or any(not isfinite(x) or x <= 0 for x in guide.widths):
        raise ValueError("widths must contain three positive finite values")
    if not isfinite(guide.depth_ratio) or guide.depth_ratio <= 0 or not isfinite(guide.twist_degrees):
        raise ValueError("invalid depth or twist")
    up = np.asarray(guide.up, dtype=np.float64)
    if up.shape != (3,) or not np.isfinite(up).all() or not np.max(np.abs(up)):
        raise ValueError("up must be a finite nonzero vector")

    center, tangent = _centerline(guide.points, samples)
    first, second = _frames(tangent, _unit(up / np.max(np.abs(up))), guide.twist_degrees)
    progress = np.linspace(0, 1, samples)
    if not 0.08 <= guide.peak <= 0.92 or not 0 <= guide.ridge <= 1 or not -0.95 <= guide.sweep <= 0.95:
        raise ValueError("peak 0.08–0.92, ridge 0–1, sweep -0.95–0.95")
    # A continuous shoulder at peak width, followed by a pointed, sloping taper.
    root, mid, tip = guide.widths
    t = np.clip(progress / guide.peak, 0, 1)
    q = np.clip((progress - guide.peak) / (1 - guide.peak), 0, 1)
    widths = (root + (mid - root) * (1 - (1 - t) ** 2) + (tip - mid) * (q * q * (1.65 - 0.65 * q))) / 2
    if guide.shape == "clump":
        u = np.linspace(0, 1, sides + 1)
        cosine, sine = np.cos(2 * np.pi * u), np.sin(2 * np.pi * u)
        sine[-1] = 0
        # Offset the crest across the section and sharpen it toward the parting.
        crest = cosine + guide.sweep * sine**2 * 0.56
        profile = sine * (1 - guide.ridge * 0.62 * np.abs(cosine))
        ring = first[:, None, :] * crest[None, :, None]
        depth = second[:, None, :] * profile[None, :, None]
        positions = center[:, None, :] + widths[:, None, None] * (ring + guide.depth_ratio * depth)
        # Include taper, transport and roll in normals. Wrap the seam only around the circumference.
        skin = positions[:, :-1]
        across = np.roll(skin, -1, axis=1) - np.roll(skin, 1, axis=1)
        normal = np.cross(across, np.gradient(skin, axis=0))
        radial = ring[:, :-1] * guide.depth_ratio + depth[:, :-1]
        safe = np.sum(normal * radial, axis=-1, keepdims=True) > 1e-14
        normal = _unit(np.where(safe, normal, radial))
        normals = np.concatenate([normal, normal[:, :1]], axis=1)
    else:
        u = np.array([0.0, 1.0])
        edge = first[:, None, :] * (2 * u - 1)[None, :, None]
        positions = center[:, None, :] + widths[:, None, None] * edge
        normals = np.repeat(-second[:, None, :], 2, axis=1)

    texels = np.stack(np.meshgrid(u, progress), axis=-1).reshape(-1, 2).tolist()
    stride = len(u)
    faces = []
    for i in range(samples - 1):
        for j in range(stride - 1):
            a = i * stride + j
            faces.extend(((a, a + 1, a + stride + 1), (a, a + stride + 1, a + stride)))
    pos = positions.reshape(-1, 3).tolist()
    normal = normals.reshape(-1, 3).tolist()
    if guide.shape == "clump":
        for ring_index, sign in ((0, -1), (samples - 1, 1)):
            cap = len(pos)
            pos.extend([center[ring_index], *positions[ring_index, :-1]])
            normal.extend([sign * tangent[ring_index]] * (sides + 1))
            cap_uv = np.column_stack((cosine[:-1], sine[:-1])) * 0.5 + 0.5
            texels.extend([[0.5, 0.5], *cap_uv])
            for j in range(sides):
                a, b = cap + 1 + j, cap + 1 + ((j + 1) % sides)
                faces.append((cap, a, b) if sign > 0 else (cap, b, a))
    result = np.asarray(pos)
    if not np.isfinite(result).all():
        raise ValueError("output geometry exceeds numeric range")
    return HairMesh(result, np.asarray(normal), np.asarray(texels), np.asarray(faces, dtype=np.int32), center)


def write_obj(path: str | Path, meshes: list[HairMesh]) -> None:
    with Path(path).open("w", encoding="utf-8", newline="\n") as file:
        offset = 1
        for number, mesh in enumerate(meshes, 1):
            print(f"o Guide_{number:03d}", file=file)
            for prefix, values in (("v", mesh.positions), ("vt", mesh.uv), ("vn", mesh.normals)):
                for row in values:
                    print(prefix, *(f"{value:.9g}" for value in row), file=file)
            for face in mesh.triangles:
                ids = [int(i) + offset for i in face]
                print("f", *(f"{i}/{i}/{i}" for i in ids), file=file)
            offset += len(mesh.positions)
