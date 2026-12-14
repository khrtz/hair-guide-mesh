import json
from pathlib import Path

from hair_guide_mesh import Guide, build_mesh

specs = json.loads(Path(__file__).with_name("guides.json").read_text(encoding="utf-8"))["guides"]
meshes = [build_mesh(Guide(**spec)) for spec in specs]
print(f"Editable hair demo: {len(meshes)} guides, {sum(len(mesh.triangles) for mesh in meshes)} triangles")
