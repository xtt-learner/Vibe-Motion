"""Minimal geometry for pipeline recovery checks, not a scene design."""
import bpy
from studio.blender_cg.camera_rig import create_cinematic_camera


def build_scene(config):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.mesh.primitive_cube_add()
    bpy.ops.object.light_add(type="AREA", location=(1, -4, 5))
    bpy.context.object.data.energy = 500
    create_cinematic_camera("Test", fstop=8).location = (4, -6, 3)
