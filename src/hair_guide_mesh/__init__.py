from .mesh import Guide, HairMesh, build_mesh, write_obj

__all__ = ["Guide", "HairMesh", "build_mesh", "write_obj"]

bl_info = {
    "name": "Hair Guide Mesh",
    "author": "khrtz",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Hair Guides",
    "category": "Mesh",
}


def register():
    from .blender_addon import register as register_addon

    register_addon()


def unregister():
    from .blender_addon import unregister as unregister_addon

    unregister_addon()
