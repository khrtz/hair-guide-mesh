import numpy as np
import pytest

from hair_guide_mesh import Guide, build_mesh, write_obj


def test_clump_seam_caps_normals_and_taper():
    mesh = build_mesh(Guide([[0, 0, 0], [0, 0, 1]], widths=(2, 2, 1), samples=5, sides=8))
    assert len(mesh.triangles) == 2 * 4 * 8 + 2 * 8
    np.testing.assert_allclose(mesh.positions[0], mesh.positions[8])
    np.testing.assert_allclose(mesh.uv[[0, 8], 0], [0, 1])
    np.testing.assert_allclose(np.linalg.norm(mesh.normals, axis=1), 1)
    np.testing.assert_allclose(np.linalg.norm(mesh.positions[[0, 36], :2], axis=1), [1, 0.5])
    a, b, c = mesh.positions[mesh.triangles].transpose(1, 0, 2)
    assert (np.linalg.norm(np.cross(b - a, c - a), axis=1) > 0).all()


def test_bent_ribbon_resampling_and_obj_offsets(tmp_path):
    guide = Guide([[0, 0, 0], [0, 0, 0], [0, 0, 2], [0, 1, 2]], samples=7, shape="ribbon", twist_degrees=45)
    mesh = build_mesh(guide)
    assert mesh.positions.shape == (14, 3)
    np.testing.assert_allclose(mesh.centerline[[0, -1]], [[0, 0, 0], [0, 1, 2]])
    destination = tmp_path / "mesh.obj"
    write_obj(destination, [mesh, mesh])
    faces = [line for line in destination.read_text().splitlines() if line.startswith("f ")]
    assert len(faces) == 24 and faces[len(faces) // 2].startswith("f 15/15/15")


@pytest.mark.parametrize("points", ([[0, 0, 0], [0, 0, 0]], [[0, 0], [1, 1]], [[0, 0, 0], [np.inf, 1, 0]]))
def test_invalid_curves_are_rejected(points):
    with pytest.raises(ValueError):
        build_mesh(Guide(points))
