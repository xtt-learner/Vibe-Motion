"""Run with Blender 4.4 --background --python-exit-code 1 --python this_file.

Exercises actual bpy APIs and evaluated instances, without an expensive render.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bpy
from studio.blender_cg import atmosphere, camera_rig, geometry_helpers, materials, render_setup

scene = bpy.context.scene
for factory in (materials.make_weathered_stone, materials.make_worn_metal,
                materials.make_wet_ground, materials.make_procedural_windows):
    material = factory(factory.__name__)
    assert material.use_nodes
    assert len(material.node_tree.links) > 5
scene_info = render_setup.configure_cycles_gpu(scene, 32, (1280, 720), 30)
assert scene.cycles.denoiser == "OPENIMAGEDENOISE"
assert scene.view_layers[0].cycles.denoising_store_passes
assert scene.render.use_motion_blur
assert scene.cycles.max_bounces == 8
render_setup.configure_agx_color(scene)
tree = render_setup.setup_cinematic_compositor(scene)
assert any(n.type == "GLARE" for n in tree.nodes)
atmosphere.setup_nishita_sky(scene, 10, 120)
atmosphere.add_volume_box("Test volume")
# Exercise the HDRI loader with a generated local EXR, without downloads.
report_dir = ROOT / "episodes/003_cg_pipeline_smoke/reports"
report_dir.mkdir(parents=True, exist_ok=True)
image = bpy.data.images.new("Test HDRI", 4, 2, float_buffer=True)
image.filepath_raw, image.file_format = str(report_dir / "test_hdri.exr"), "OPEN_EXR"
image.save()
atmosphere.setup_hdri_world(scene, image.filepath_raw, rotation_z_deg=45)
camera = camera_rig.create_cinematic_camera("Test camera", focus_target=(0, 0, 2))
camera_rig.animate_camera_dolly(camera, (0, -10, 3), (0, -5, 3))
camera_rig.add_subtle_camera_drift(camera)
orbit_camera = camera_rig.create_cinematic_camera("Orbit")
camera_rig.animate_camera_orbit(orbit_camera)
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
geometry_helpers.add_bevel_and_weighted_normal(obj)
kit = bpy.data.collections.new("Kit")
for collection in list(obj.users_collection):
    collection.objects.unlink(obj)
kit.objects.link(obj)
bpy.ops.mesh.primitive_plane_add(size=10)
emitter = bpy.context.object
modifier = geometry_helpers.scatter_collection_with_geonodes(emitter, kit, 2, (0.8, 1.2), 42)
assert modifier.node_group
depsgraph = bpy.context.evaluated_depsgraph_get()
count = sum(instance.is_instance for instance in depsgraph.object_instances)
assert count > 100, count
scales = [tuple(instance.matrix_world.to_scale()) for instance in depsgraph.object_instances if instance.is_instance]
assert all(0.799 <= scale[0] <= 1.201 and max(scale) - min(scale) < 0.001 for scale in scales), scales[:10]
for link in modifier.node_group.links:
    assert not link.from_socket.is_unavailable, (link.from_node.name, link.from_socket.identifier)
cpu = render_setup.select_cycles_device(scene, "CPU")
assert cpu["backend"] == "CPU" and scene.cycles.device == "CPU"
fallback = render_setup.select_cycles_device(scene, "METAL" if sys.platform != "darwin" else "CUDA")
assert fallback["backend"] == "CPU" and fallback["attempts"]
result = {"blender": bpy.app.version_string, "instances": count, "gpu": scene_info,
          "cpu_override": cpu, "unavailable_backend_fallback": fallback,
          "checks": "materials, compositor, sky, HDRI, volume, dolly, orbit, drift, scatter"}
(report_dir / "bpy_integration.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result))
