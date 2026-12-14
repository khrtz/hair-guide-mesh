# Hair Guide Mesh

[日本語](README.md) · [CI](https://github.com/khrtz/hair-guide-mesh/actions/workflows/ci.yml) · [Releases](https://github.com/khrtz/hair-guide-mesh/releases)

![An original stylized head with tapered hair locks built from editable guides, shown from multiple views.](docs/overview.png)

Draw root, middle and tip in the Blender viewport to make an editable hair lock. Adjust width, depth and twist, then rebuild the preview from its guide. Use a rounded clump for visible volume or a ribbon for a thin hair card.

## Getting started

In Blender, use **Preferences → Add-ons → Install from Disk** with the [add-on ZIP](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair-guide-mesh-0.1.0-blender.zip), then enable it. Open the [practice .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair-workshop.blend) to start with the prepared scene. Tested with Blender 5.1.

Install the standalone Python CLI

```sh
python -m pip install https://github.com/khrtz/hair-guide-mesh/releases/download/v0.1.0/hair_guide_mesh-0.1.0-py3-none-any.whl
```

1. Open **Hair Guides** in the Viewport Sidebar. Use **Add Front Reference** for a guide image, and `Numpad 1` for the front view.
2. Click **Place Root, Middle, Tip** and place the three points. They land on the view plane through the 3D Cursor. Edit the depth from another view afterwards.
3. Select the curve, use `Tab` and `G` to edit a point, return to Object Mode, and click **Update Selected Guide**. Root, middle and tip width are separately adjustable.
4. Click **Make Editable Mesh Copy** to commit an independent editable mesh while keeping the curve.

The same mesh builder can be called from Python or the command line. See [guides.json](examples/guides.json).

```sh
hair-guide-mesh examples/guides.json hair.obj
```

## Demo and tests

```sh
python -m pip install -e ".[test]"
python examples/demo.py
python -m pytest
```

[MIT License](LICENSE)
