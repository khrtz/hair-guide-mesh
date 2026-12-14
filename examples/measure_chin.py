"""Sample the chin width one twentieth of a Blender unit up from the tip."""

import bpy

head = bpy.context.scene.objects["Head"]
head.modifiers["Contour"].show_viewport = False
bpy.context.view_layer.update()
mesh = head.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
points = [tuple(v.co) for v in mesh.vertices]
# Exclude the neck. Both workbooks use the same local origin and model scale.
bottom = min(z for x, y, z in points if y < -0.35)
level = bottom + 0.05
xs = []
for edge in mesh.edges:
    a, b = (points[i] for i in edge.vertices)
    if min(a[2], b[2]) <= level < max(a[2], b[2]):
        f = (level - a[2]) / (b[2] - a[2])
        if a[1] + f * (b[1] - a[1]) < -0.195:
            xs.append(a[0] + f * (b[0] - a[0]))
print("Bottom, horizontal slice, chin width:", bottom, level, max(xs) - min(xs))
