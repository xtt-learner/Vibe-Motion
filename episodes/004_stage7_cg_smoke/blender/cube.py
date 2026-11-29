"""Minimal cube for Stage 7 infrastructure checks; no production scene design."""
import json
from pathlib import Path
import bpy
from studio.blender_cg.camera_rig import create_cinematic_camera, animate_camera_dolly
from studio.blender_cg.geometry_helpers import add_bevel_and_weighted_normal


def build_scene(config):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    add_bevel_and_weighted_normal(cube, 0.08, 2)
    material = bpy.data.materials.new("Test cyan")
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = json.loads(Path(__file__).with_suffix(".json").read_text())["color"]
    cube.data.materials.append(material)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.003, 0.007, 0.015, 1)
    bpy.ops.object.light_add(type="AREA", location=(1, -4, 5))
    bpy.context.object.data.energy, bpy.context.object.data.shape, bpy.context.object.data.size = 600, "DISK", 5
    camera = create_cinematic_camera("Test", fstop=8)
    animate_camera_dolly(camera, (4, -6, 3), (3.8, -5.8, 3), frame_end=max(2, config["frame_count"]))
