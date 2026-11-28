"""Shot s02 (Blender): A single soft, volumetric 3D Gaussian Ellipsoid materializes at the origin."""
from __future__ import annotations

import argparse
import math
import sys
import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True)
    p.add_argument("--frames", type=int, default=135)
    p.add_argument("--fps", type=int, default=30)
    return p.parse_args(argv)


def hex_rgba(hex_str: str, alpha: float = 1.0):
    h = hex_str.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in srgb]
    return (lin[0], lin[1], lin[2], alpha)


def configure_scene(output_path: str, total_frames: int, fps: int):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = output_path

    # Deep cosmos world #0B0F19
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = hex_rgba("#0B0F19")
        bg.inputs[1].default_value = 1.0

    # Compositor soft bloom/glare
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 0.45
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
    return scene


def make_emissive_mat(name: str, hex_col: str, strength: float = 2.2):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba(hex_col)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_gaussian_shader(name: str = "GaussianVolumeShader"):
    """Radial Gaussian falloff material driven by Object Info RGBA (`obj.color`)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    else:
        mat.blend_method = "BLEND"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.52

    # Falloff = (1 - Facing)^2.4 * obj.alpha
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])

    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.35
    nt.links.new(inv.outputs["Value"], pw.inputs[0])

    mul_a = nt.nodes.new("ShaderNodeMath")
    mul_a.operation = "MULTIPLY"
    nt.links.new(pw.outputs["Value"], mul_a.inputs[0])
    nt.links.new(obj_info.outputs["Alpha"], mul_a.inputs[1])

    em.inputs["Strength"].default_value = 3.2
    nt.links.new(obj_info.outputs["Color"], em.inputs["Color"])
    nt.links.new(mul_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def build_axes_and_grid():
    grid_mat = make_emissive_mat("GridMat", "#1E293B", strength=0.9)
    for i in range(-4, 5):
        if i == 0:
            continue
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=8.0, location=(i, 0, 0), rotation=(math.pi / 2, 0, 0))
        bpy.context.active_object.data.materials.append(grid_mat)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=8.0, location=(0, i, 0), rotation=(0, math.pi / 2, 0))
        bpy.context.active_object.data.materials.append(grid_mat)

    axis_specs = [
        ("AxisX", "#FB7185", (0, math.pi / 2, 0)),
        ("AxisY", "#34D399", (math.pi / 2, 0, 0)),
        ("AxisZ", "#38BDF8", (0, 0, 0)),
    ]
    for name, col, rot in axis_specs:
        m = make_emissive_mat(name, col, strength=2.4)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=7.2, location=(0, 0, 0), rotation=rot)
        bpy.context.active_object.data.materials.append(m)


def main():
    args = parse_args()
    configure_scene(args.output, args.frames, args.fps)
    build_axes_and_grid()

    g_mat = make_gaussian_shader()
    # Concentric Gaussian iso-surfaces (dense core + mid shell + soft outer halo)
    shells = [
        (0.55, "#38BDF8", 0.95),
        (0.95, "#38BDF8", 0.58),
        (1.42, "#A78BFA", 0.30),
    ]
    objs = []
    for idx, (base_r, col, max_a) in enumerate(shells):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=base_r, location=(0, 0, 0.35))
        obj = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(g_mat)

        # Start tiny & transparent, bloom into anisotropic 3D ellipsoid
        rgba = hex_rgba(col, 0.0)
        obj.color = rgba
        obj.scale = (0.05, 0.05, 0.05)
        obj.rotation_euler = (0.18, -0.25, 0.35)
        obj.keyframe_insert(data_path="scale", frame=1)
        obj.keyframe_insert(data_path="color", frame=1)

        appear_f = min(args.frames - 10, 48 + idx * 8)
        obj.scale = (1.65, 0.95, 0.72)
        obj.color = hex_rgba(col, max_a)
        obj.keyframe_insert(data_path="scale", frame=appear_f)
        obj.keyframe_insert(data_path="color", frame=appear_f)

        # Gentle breathing rotation until end
        obj.rotation_euler = (0.28, -0.15, 0.85)
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.keyframe_insert(data_path="rotation_euler", frame=args.frames)
        objs.append(obj)

    # Smooth orbital camera elevated cleanly so ellipsoid sits in upper-center safe zone
    piv = bpy.data.objects.new("CamPivot", None)
    bpy.context.collection.objects.link(piv)
    piv.location = (0, 0, 0.15)
    piv.rotation_euler = (0, 0, -0.35)
    piv.keyframe_insert(data_path="rotation_euler", frame=1)
    piv.rotation_euler = (0, 0, 0.35)
    piv.keyframe_insert(data_path="rotation_euler", frame=args.frames)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 42
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.parent = piv
    cam.location = (5.4, -5.4, 3.2)
    track = cam.constraints.new(type="TRACK_TO")
    track.target = piv
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    bpy.context.scene.camera = cam

    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
