# Hair Guide Mesh

[日本語](README.md) · [Add-on ZIP](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.2.0/hair-guide-mesh-0.2.0-blender.zip) · [Editable .blend](https://github.com/khrtz/hair-guide-mesh/releases/download/v0.2.0/hair-workshop.blend) · [CI](https://github.com/khrtz/hair-guide-mesh/actions/workflows/ci.yml)

| Iris | Ember |
| --- | --- |
| ![Indigo and mint](docs/overview.png) | ![Copper and gold](docs/ember.png) |

Build stylized locks and ribbons along editable curves. The supplied layered bob has 72 guides, with separate sections for the nape, crown, fringe and flyaways. The images are EEVEE renders of the editable scene.

| Three-quarter | Side | Back |
| --- | --- | --- |
| ![Three-quarter](docs/turn.png) | ![Side](docs/side.png) | ![Back](docs/back.png) |

## First edit

1. Use **Preferences → Add-ons → Install from Disk** with the ZIP and enable it. Open **hair-workshop.blend**. Built and tested in Blender 5.1.2.
2. Press `N` → **Hair Guides → Cel preview**. Click **Pick a lock**, then click a visible lock. Use `Tab` and `G` to move a control point. Return to Object Mode and click **Update Selected Guide**.
3. Each guide stores root, middle and tip width, peak location, ridge, crest bias, depth and twist. Pick a guide, choose **Ember** or **Iris** and press **Apply palette** to change generated materials on the same hairstyle.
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
```

[MIT License](LICENSE)
