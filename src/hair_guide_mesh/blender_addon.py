"""Blender viewport tools for drawing a guide and updating its mesh preview."""

from pathlib import Path

import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup
from bpy_extras import view3d_utils
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Vector
from mathutils.geometry import intersect_line_plane

from .mesh import Guide, build_mesh


class HGMSettings(PropertyGroup):
    ridge: FloatProperty(name="Ridge / 稜線", default=0.38, min=0, max=1)
    peak: FloatProperty(name="Fullest point / 太い位置", default=0.44, min=0.08, max=0.92)
    sweep: FloatProperty(name="Crest bias / 偏り", default=0.0, min=-0.95, max=0.95)
    sides: IntProperty(name="Section / 断面", default=12, min=4, max=32)
    palette: EnumProperty(
        items=(
            ("iris", "Iris / 青紫", "Indigo and mint"),
            ("ember", "Ember / 茜", "Red and gold"),
            ("moon", "Moon / 月白", "Silver and ice blue"),
        )
    )
    shape: EnumProperty(items=(("clump", "Clump", "Rounded mesh"), ("ribbon", "Ribbon", "Flat card")))
    root: FloatProperty(name="Root width", default=0.045, min=0.0001, unit="LENGTH")
    middle: FloatProperty(name="Middle width", default=0.08, min=0.0001, unit="LENGTH")
    tip: FloatProperty(name="Tip width", default=0.004, min=0.0001, unit="LENGTH")
    depth: FloatProperty(name="Depth / width", default=0.35, min=0.03, max=1)
    twist: FloatProperty(name="Twist at tip (°)", default=0, soft_min=-180, soft_max=180)
    samples: IntProperty(name="Length subdivisions", default=24, min=8, max=160)


FIELDS = ("shape", "root", "middle", "tip", "depth", "twist", "samples", "sides", "peak", "ridge", "sweep")


def settings_for(context, curve):
    if curve and curve.type == "CURVE" and curve.get("hgm_local"):
        return curve.hgm_style
    return context.scene.hgm_settings


def create_guide(context, points):
    curve = bpy.data.curves.new("Hair Guide", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 16
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, coord in zip(spline.bezier_points, points):
        point.co = coord
        point.handle_left_type = point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new("Hair Guide", curve)
    context.collection.objects.link(obj)
    obj["hgm_local"] = True
    for name in FIELDS:
        setattr(obj.hgm_style, name, getattr(context.scene.hgm_settings, name))
    for selected in context.selected_objects:
        selected.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


def _ordered_points(mesh):
    edges = {}
    for edge in mesh.edges:
        a, b = edge.vertices
        edges.setdefault(a, []).append(b)
        edges.setdefault(b, []).append(a)
    ends = [i for i, neighbors in edges.items() if len(neighbors) == 1]
    if len(ends) != 2 or any(len(neighbors) > 2 for neighbors in edges.values()):
        raise ValueError("Use a guide with one open spline and no bevel or extrusion.")
    current = min(ends)
    chain = []
    previous = None
    while current is not None:
        chain.append(tuple(mesh.vertices[current].co))
        neighbor = next((i for i in edges[current] if i != previous), None)
        previous, current = current, neighbor
    if len(chain) != len(mesh.vertices):
        raise ValueError("Use a guide with one connected spline.")
    return chain


def update_preview(context, curve):
    graph = context.evaluated_depsgraph_get()
    evaluated = curve.evaluated_get(graph)
    snapshot = evaluated.to_mesh()
    try:
        if snapshot is None:
            raise ValueError("The selected guide cannot be sampled.")
        points = _ordered_points(snapshot)
    finally:
        evaluated.to_mesh_clear()

    settings = settings_for(context, curve)
    result = build_mesh(
        Guide(
            points,
            widths=(settings.root, settings.middle, settings.tip),
            depth_ratio=settings.depth,
            samples=settings.samples,
            shape=settings.shape,
            twist_degrees=settings.twist,
            up=tuple(curve.get("hgm_across", (1, 0, 0))),
            sides=settings.sides,
            peak=settings.peak,
            sweep=settings.sweep,
            ridge=settings.ridge,
        )
    )
    mesh = bpy.data.meshes.new(f"{curve.name} Mesh")
    if settings.shape == "clump":
        # One shared vertex per ring corner. UV seam lives on loops, never in the editable topology.
        n = settings.sides
        rows = settings.samples
        rings = result.positions[: rows * (n + 1)].reshape(rows, n + 1, 3)[:, :n]
        faces = []
        texels = []
        for i in range(rows - 1):
            for j in range(n):
                a = i * n + j
                b = i * n + (j + 1) % n
                faces.append((a, b, b + n, a + n))
                texels.extend(
                    (
                        (j / n, i / (rows - 1)),
                        ((j + 1) / n, i / (rows - 1)),
                        ((j + 1) / n, (i + 1) / (rows - 1)),
                        (j / n, (i + 1) / (rows - 1)),
                    )
                )
        faces.extend((tuple(reversed(range(n))), tuple(range((rows - 1) * n, rows * n))))
        cap = result.uv[-n:]
        texels.extend(cap[::-1])
        texels.extend(cap)
        mesh.from_pydata(rings.reshape(-1, 3).tolist(), [], faces)
        for poly in mesh.polygons:
            poly.use_smooth = poly.index < len(faces) - 2
    else:
        faces = [(i, i + 1, i + 3, i + 2) for i in range(0, len(result.positions) - 2, 2)]
        mesh.from_pydata(result.positions.tolist(), [], faces)
        texels = [result.uv[k] for face in faces for k in face]
        for poly in mesh.polygons:
            poly.use_smooth = True
    uv = mesh.uv_layers.new(name="Hair UV")
    for loop, coord in zip(uv.uv, texels):
        loop.vector = coord
    mesh.update()

    preview = curve.get("hgm_preview")
    if isinstance(preview, bpy.types.Object) and preview.type == "MESH" and preview.get("hgm_guide") == curve:
        old = preview.data
        for material in old.materials:
            mesh.materials.append(material)
        preview.data = mesh
        if old.users == 0:
            bpy.data.meshes.remove(old)
    else:
        preview = bpy.data.objects.new(f"{curve.name} Preview", mesh)
        context.collection.objects.link(preview)
        preview.hide_select = True
        preview["hgm_guide"] = curve
        curve["hgm_preview"] = preview
    preview.parent = curve
    preview.matrix_parent_inverse.identity()
    preview.hide_set(False)
    preview.hide_render = False
    return preview, len(mesh.polygons)


class HGM_OT_Reference(Operator, ImportHelper):
    bl_idname = "hgm.reference"
    bl_label = "Add Front Reference"
    bl_options = {"UNDO"}
    filter_glob: StringProperty(default="*.png;*.jpg;*.jpeg;*.webp", options={"HIDDEN"})

    def execute(self, context):
        try:
            image = bpy.data.images.load(self.filepath, check_existing=True)
        except RuntimeError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        obj = bpy.data.objects.new(f"Reference · {Path(self.filepath).stem}", None)
        context.collection.objects.link(obj)
        obj.empty_display_type = "IMAGE"
        obj.data = image
        obj.rotation_euler = Euler((1.5707963268, 0, 0))
        obj.location = context.scene.cursor.location
        obj.empty_image_depth = "BACK"
        obj.use_empty_image_alpha = True
        obj.color[3] = 0.45
        obj.empty_display_size = 1.0
        return {"FINISHED"}


class HGM_OT_Draw(Operator):
    bl_idname = "hgm.draw"
    bl_label = "Place Root, Middle, Tip"
    bl_options = {"UNDO"}

    def invoke(self, context, event):
        if context.area is None or context.area.type != "VIEW_3D" or context.mode != "OBJECT":
            self.report({"ERROR"}, "Open the 3D viewport in Object Mode.")
            return {"CANCELLED"}
        self.region = next(region for region in context.area.regions if region.type == "WINDOW")
        self.view = context.space_data.region_3d
        self.plane_origin = context.scene.cursor.location.copy()
        self.plane_normal = self.view.view_rotation @ Vector((0, 0, 1))
        self.points = []
        context.area.header_text_set("Hair Guide · click root, middle, tip · Esc cancels")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"}:
            context.area.header_text_set(None)
            return {"CANCELLED"}
        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            return {"RUNNING_MODAL"}
        coord = (event.mouse_x - self.region.x, event.mouse_y - self.region.y)
        if not (0 <= coord[0] < self.region.width and 0 <= coord[1] < self.region.height):
            return {"RUNNING_MODAL"}
        origin = view3d_utils.region_2d_to_origin_3d(self.region, self.view, coord)
        direction = view3d_utils.region_2d_to_vector_3d(self.region, self.view, coord)
        point = intersect_line_plane(origin, origin + direction, self.plane_origin, self.plane_normal)
        if point is None or (self.points and (point - self.points[-1]).length < 1e-7):
            return {"RUNNING_MODAL"}
        self.points.append(point)
        if len(self.points) < 3:
            context.area.header_text_set(f"Hair Guide · {len(self.points)}/3 points · Esc to cancel")
            return {"RUNNING_MODAL"}
        context.area.header_text_set(None)
        guide = create_guide(context, self.points)
        guide["hgm_across"] = tuple(self.view.view_rotation @ Vector((1, 0, 0)))
        try:
            from .styles import lacquer

            mesh, _ = update_preview(context, guide)
            mesh.data.materials.append(lacquer(1, context.scene.hgm_settings.palette))
        except ValueError as error:
            self.report({"WARNING"}, str(error))
        return {"FINISHED"}


class HGM_OT_Preview(Operator):
    bl_idname = "hgm.preview"
    bl_label = "Update Selected Guide"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.object is not None and context.object.type == "CURVE"

    def execute(self, context):
        try:
            _, faces = update_preview(context, context.object)
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Updated {faces} faces")
        return {"FINISHED"}


class HGM_OT_Copy(Operator):
    bl_idname = "hgm.editable_copy"
    bl_label = "Make Editable Mesh Copy"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return HGM_OT_Preview.poll(context) and isinstance(
            context.object.get("hgm_preview"), bpy.types.Object
        )

    def execute(self, context):
        preview = context.object["hgm_preview"]
        final = preview.copy()
        final.data = preview.data.copy()
        final.name = f"{context.object.name} Final"
        final.parent = None
        final.matrix_world = preview.matrix_world.copy()
        final.hide_select = False
        del final["hgm_guide"]
        context.collection.objects.link(final)
        preview.hide_set(True)
        preview.hide_render = True
        for obj in context.selected_objects:
            obj.select_set(False)
        final.select_set(True)
        context.view_layer.objects.active = final
        return {"FINISHED"}


def pick_guide(context, origin, direction):
    hit, _, _, _, obj, _ = context.scene.ray_cast(context.evaluated_depsgraph_get(), origin, direction)
    if not hit:
        return None
    guide = obj.original.get("hgm_guide")
    if not guide or guide.name not in context.view_layer.objects or not guide.visible_get():
        return None
    if guide.get("hgm_preview") != obj.original:
        return None
    for selected in context.selected_objects:
        selected.select_set(False)
    guide.select_set(True)
    context.view_layer.objects.active = guide
    return guide


class HGM_OT_Pick(Operator):
    bl_idname = "hgm.pick"
    bl_label = "Pick a lock / 房をクリックして選択"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.area and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        context.area.header_text_set("Click a lock / 房をクリック · Esc")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"} or not context.area or context.area.type != "VIEW_3D":
            if context.area:
                context.area.header_text_set(None)
            return {"CANCELLED"}
        if event.type != "LEFTMOUSE" or event.value != "PRESS":
            return {"RUNNING_MODAL"}
        region = next(r for r in context.area.regions if r.type == "WINDOW")
        pt = (event.mouse_x - region.x, event.mouse_y - region.y)
        if not (0 <= pt[0] < region.width and 0 <= pt[1] < region.height):
            return {"RUNNING_MODAL"}
        view = context.space_data.region_3d
        origin = view3d_utils.region_2d_to_origin_3d(region, view, pt)
        direction = view3d_utils.region_2d_to_vector_3d(region, view, pt)
        if pick_guide(context, origin, direction) is None:
            context.area.header_text_set("Select a generated lock / 生成した房を選択 · Esc")
            return {"RUNNING_MODAL"}
        context.area.header_text_set(None)
        context.space_data.overlay.show_overlays = True
        return {"FINISHED"}


class HGM_OT_Bob(Operator):
    bl_idname = "hgm.bob"
    bl_label = "Create layered bob / ボブを作成"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        from .styles import bob

        guides = bob(context, context.scene.hgm_settings.palette)
        root = guides[0].parent
        root.location = context.scene.cursor.location.copy()
        for obj in context.selected_objects:
            obj.select_set(False)
        root.select_set(True)
        context.view_layer.objects.active = root
        return {"FINISHED"}


class HGM_OT_Recolor(Operator):
    bl_idname = "hgm.recolor"
    bl_label = "Apply palette / 配色を変更"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == "OBJECT"
            and context.object is not None
            and bool(context.object.get("hgm_local", False))
        )

    def execute(self, context):
        from .styles import recolor

        count = recolor(context.object, context.scene.hgm_settings.palette)
        self.report({"INFO"}, f"{count} locks recolored")
        return {"FINISHED"}


class HGM_OT_Look(Operator):
    bl_idname = "hgm.look"
    bl_label = "Cel preview / 仕上がりを見る"

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == "VIEW_3D"

    def execute(self, context):
        context.space_data.shading.type = "RENDERED"
        context.space_data.overlay.show_overlays = False
        return {"FINISHED"}


class HGM_PT_Guides(Panel):
    bl_label = "Hair Guide Mesh"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Hair Guides"

    def draw(self, context):
        layout = self.layout
        settings = settings_for(context, context.object)
        layout.prop(context.scene.hgm_settings, "palette", text="Palette")
        layout.operator("hgm.bob")
        layout.operator("hgm.look")
        layout.operator("hgm.pick", icon="EYEDROPPER")
        layout.operator("hgm.recolor")
        layout.operator("hgm.reference")
        layout.operator("hgm.draw")
        layout.prop(settings, "shape")
        for name in FIELDS[1:]:
            layout.prop(settings, name)
        layout.operator("hgm.preview")
        layout.operator("hgm.editable_copy")
        layout.label(text="Edit curve points, then update in Object Mode.")


CLASSES = (
    HGMSettings,
    HGM_OT_Bob,
    HGM_OT_Pick,
    HGM_OT_Look,
    HGM_OT_Recolor,
    HGM_OT_Reference,
    HGM_OT_Draw,
    HGM_OT_Preview,
    HGM_OT_Copy,
    HGM_PT_Guides,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.hgm_style = PointerProperty(type=HGMSettings)
    bpy.types.Scene.hgm_settings = PointerProperty(type=HGMSettings)


def unregister():
    del bpy.types.Object.hgm_style
    del bpy.types.Scene.hgm_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
