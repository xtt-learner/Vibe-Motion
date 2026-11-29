"""Local, deterministic megastructure test. Scene builder only; runner owns rendering."""
import math
import bpy
from studio.blender_cg.atmosphere import setup_nishita_sky, add_volume_box
from studio.blender_cg.materials import make_weathered_stone, make_worn_metal, make_wet_ground
from studio.blender_cg.camera_rig import create_cinematic_camera, animate_camera_dolly, add_subtle_camera_drift
from studio.blender_cg.geometry_helpers import add_bevel_and_weighted_normal, scatter_collection_with_geonodes


def build_scene(config):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    sky = setup_nishita_sky(scene, 7, 135, dust_density=3)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.12
    stone = make_weathered_stone("Basalt", (0.12, 0.18, 0.25), (0.5, 0.9), 0.15)
    metal = make_worn_metal("Titanium", (0.16, 0.22, 0.3))
    kit = bpy.data.collections.new("Unlinked pillar kit")
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    module = bpy.context.object
    module.scale = (2, 2, 14)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for vertex in module.data.vertices:
        vertex.co.z += 7
    module.data.materials.append(stone)
    add_bevel_and_weighted_normal(module, 0.12, 3)
    for collection in list(module.users_collection):
        collection.objects.unlink(module)
    kit.objects.link(module)
    bpy.ops.mesh.primitive_plane_add(size=36, location=(0, 14, 0))
    scatter_collection_with_geonodes(bpy.context.object, kit, 0.022, (0.65, 1.6), 12)
    for x in (-6, 6):
        obj = bpy.data.objects.new("Hero pylon", module.data)
        scene.collection.objects.link(obj)
        obj.location = (x, 0, 0)
        add_bevel_and_weighted_normal(obj, 0.12, 3)
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.object.data.materials.append(make_wet_ground("Rain soaked ground"))
    add_volume_box("Blue haze", (70, 90, 32), (0, 10, 15), 0.006, 0.65)
    bpy.ops.object.light_add(type="SPOT", location=(7, 3, 22))
    light = bpy.context.object
    light.data.energy, light.data.color = 160000, (1, 0.6, 0.25)
    light.data.spot_size, light.data.spot_blend = math.radians(55), 0.35
    light.rotation_euler = (math.radians(25), math.radians(-25), 0)
    camera = create_cinematic_camera("Dolly", 28, 5.6, (0, 10, 7))
    animate_camera_dolly(camera, (3, -27, 5), (1, -21, 6), 1, max(2, config["frame_count"]))
    add_subtle_camera_drift(camera, 0.015)
