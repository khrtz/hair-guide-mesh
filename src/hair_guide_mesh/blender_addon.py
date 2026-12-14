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
    shape: EnumProperty(items=(("clump", "Clump", "Rounded mesh"), ("ribbon", "Ribbon", "Flat card")))
    root: FloatProperty(name="Root width", default=0.045, min=0.0001, unit="LENGTH")
    middle: FloatProperty(name="Middle width", default=0.08, min=0.0001, unit="LENGTH")
    tip: FloatProperty(name="Tip width", default=0.004, min=0.0001, unit="LENGTH")
    depth: FloatProperty(name="Depth / width", default=0.35, min=0.03, max=1)
    twist: FloatProperty(name="Twist at tip (°)", default=0, soft_min=-180, soft_max=180)
    samples: IntProperty(name="Length subdivisions", default=24, min=8, max=160)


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

    settings = context.scene.hgm_settings
    result = build_mesh(
        Guide(
            points,
            widths=(settings.root, settings.middle, settings.tip),
            depth_ratio=settings.depth,
            samples=settings.samples,
            shape=settings.shape,
            twist_degrees=settings.twist,
        )
    )
    mesh = bpy.data.meshes.new(f"{curve.name} Mesh")
    mesh.from_pydata(result.positions.tolist(), [], result.triangles.tolist())
    uv = mesh.uv_layers.new(name="Hair UV")
    for loop in mesh.loops:
        uv.uv[loop.index].vector = result.uv[loop.vertex_index]
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.normals_split_custom_set_from_vertices(result.normals.tolist())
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
        try:
            update_preview(context, guide)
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
        self.report({"INFO"}, f"Updated {faces} triangles")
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
        for obj in context.selected_objects:
            obj.select_set(False)
        final.select_set(True)
        context.view_layer.objects.active = final
        return {"FINISHED"}


class HGM_PT_Guides(Panel):
    bl_label = "Hair Guide Mesh"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Hair Guides"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.hgm_settings
        layout.operator("hgm.reference")
        layout.operator("hgm.draw")
        layout.prop(settings, "shape")
        for name in ("root", "middle", "tip", "depth", "twist", "samples"):
            layout.prop(settings, name)
        layout.operator("hgm.preview")
        layout.operator("hgm.editable_copy")
        layout.label(text="Edit curve points, then update in Object Mode.")


CLASSES = (HGMSettings, HGM_OT_Reference, HGM_OT_Draw, HGM_OT_Preview, HGM_OT_Copy, HGM_PT_Guides)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.hgm_settings = PointerProperty(type=HGMSettings)


def unregister():
    del bpy.types.Scene.hgm_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
