from __future__ import annotations

import argparse
import json
from pathlib import Path

from .mesh import Guide, build_mesh, write_obj


def main() -> None:
    parser = argparse.ArgumentParser(description="Build clumps and ribbons from JSON guide curves.")
    parser.add_argument("guides", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        specs = json.loads(args.guides.read_text(encoding="utf-8"))["guides"]
        if not isinstance(specs, list) or not specs:
            raise ValueError("guides must be a nonempty list")
        meshes = [build_mesh(Guide(**spec)) for spec in specs]
        write_obj(args.output, meshes)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(f"{len(meshes)} guides, {sum(len(mesh.triangles) for mesh in meshes)} triangles")


if __name__ == "__main__":
    main()
