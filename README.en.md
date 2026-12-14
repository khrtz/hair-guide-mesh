# Hair Guide Mesh

[日本語](README.md) · [Add-on ZIP](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.5.0/hair-guide-mesh-0.5.0-blender.zip) · [Editable .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.5.0/hair-workshop.blend) · [Moon portrait .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.5.0/hair-moon.blend) · [CI](https://github.com/khrtz/hair-guide-mesh/actions/workflows/ci.yml)

| Iris · layered bob | Moon · silver portrait |
| --- | --- |
| ![Indigo bob](docs/overview.png) | ![Eye and fringe detail](docs/portrait.png) |

Build stylized locks and ribbons along editable curves. The supplied layered bob has 87 guides, with separate sections for the nape, crown, fringe and flyaways. The images are EEVEE renders of the editable scene.

| Three-quarter | Side | Back |
| --- | --- | --- |
| ![Three-quarter](docs/turn.png) | ![Side](docs/side.png) | ![Back](docs/back.png) |

| Opposite cheek | Crown | Ear with hair hidden |
| --- | --- | --- |
| ![Long side](docs/reverse.png) | ![Whorl](docs/above.png) | ![Ear anatomy](docs/ear.png) |

One side tucks behind the ear while the other sweeps below the jaw. Compare both three-quarter views as you adjust the exposed cheek. The star chart is a packed texture on the **Mantle** UV map.

## Explore the model

Open **hair-workshop.blend** for the front view, or **hair-moon.blend** for a close portrait of the same model in silver. Press `F12` to render either scene in EEVEE.

- **Head** is a single connected cage of 2,165 quads. The eyelids, ears, mouth and neck are continuous with the skin. The eyes use packed UV textures. Under Object Data Properties, try the **Smile** and **Blink** shape keys.
- Under **Iris · Hair**, try lowering a **Cheek** tip toward the jaw. Check the exposed cheek and clearance at the outer corner of the eye in three-quarter view. **Temple** and **Wisp** form the inner layer and fine strands.
- Toggle **A · Foundation**, **B · Silhouette** and **C · Accents** under **Iris · Hair** to inspect each layer. The collar, shoulders and setting for the stone share one continuous mesh.

[Art direction and modeling exercises (Japanese)](docs/direction.md)

| Control cage | Clay | Blink |
| --- | --- | --- |
| ![Topology](docs/cage.png) | ![Clay](docs/clay.png) | ![Blink](docs/blink.png) |

| Moon | Ember |
| --- | --- |
| ![Silver bob](docs/moon.png) | ![Copper bob](docs/ember.png) |

## First edit

1. Use **Preferences → Add-ons → Install from Disk** with the ZIP and enable it. Open **hair-workshop.blend**. Built and tested in Blender 5.1.2.
2. Press `N` → **Hair Guides → Cel preview**. Click **Pick a lock**, then click a visible lock. Use `Tab` and `G` to move a control point. Return to Object Mode and click **Update Selected Guide**.
3. Each guide stores root, middle and tip width, peak location, ridge, crest bias, depth and twist. Pick a guide, choose **Moon**, **Ember** or **Iris** and press **Apply palette** to change generated materials on the same hairstyle.
4. **Create layered bob** places hair at the 3D Cursor. Fit the parent **Hair · Transform** to your head manually and check clearance in profile. **Place Root, Middle, Tip** draws a new curve on the view plane through the cursor.
5. **Make Editable Mesh Copy** creates a standalone mesh. The sides have welded quad rings with per-loop UVs and polygon caps. Updating the source guide will show the original preview again.

The sample bust favors frontal and three-quarter views. There is no automatic scalp fitting, collision solver, rig or hair simulation.

## Python and tests

[Small JSON input](examples/guides.json) · [Full preset](src/hair_guide_mesh/styles.py)

The standalone builder resamples polylines by arc length, transports a frame and exports triangulated OBJ with split UV seams. Blender uses the same sections with welded topology.

```sh
python -m pip install -e ".[test]"
hair-guide-mesh examples/guides.json hair.obj
python -m pytest
blender -b --factory-startup --python-exit-code 1 -P examples/blender_example.py -- build
blender -b --factory-startup build/hair-workshop.blend --python-exit-code 1 -P examples/verify_hair.py
blender -b --factory-startup build/hair-moon.blend --python-exit-code 1 -P examples/verify_hair.py
blender -b --factory-startup build/hair-workshop.blend --python-exit-code 1 -P examples/inspect_portrait.py -- build
blender -b --factory-startup build/hair-workshop.blend --python-exit-code 1 -P examples/measure_chin.py
```

[MIT License](LICENSE)
