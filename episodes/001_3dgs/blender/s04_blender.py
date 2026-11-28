"""Shot s04 (Blender): Adaptive replication/cloning of multiple anisotropic 3D Gaussians."""
from __future__ import annotations

import argparse
import math
import random
import sys
import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True)
    p.add_argument("--frames", type=int, default=140)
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

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = hex_rgba("#0B0F19")

    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 0.5
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
    return scene


def make_gaussian_shader():
    mat = bpy.data.materials.new("GaussianCloneShader")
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
    lw.inputs["Blend"].default_value = 0.50

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])

    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    nt.links.new(inv.outputs["Value"], pw.inputs[0])

    mul_a = nt.nodes.new("ShaderNodeMath")
    mul_a.operation = "MULTIPLY"
    nt.links.new(pw.outputs["Value"], mul_a.inputs[0])
    nt.links.new(obj_info.outputs["Alpha"], mul_a.inputs[1])

    em.inputs["Strength"].default_value = 2.9
    nt.links.new(obj_info.outputs["Color"], em.inputs["Color"])
    nt.links.new(mul_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def main():
    args = parse_args()
    configure_scene(args.output, args.frames, args.fps)
    rng = random.Random(42)

    # Subtle floor grid
    grid_mat = bpy.data.materials.new("GridMat")
    grid_mat.use_nodes = True
    grid_mat.node_tree.nodes.clear()
    out = grid_mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    em = grid_mat.node_tree.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba("#1E293B")
    em.inputs["Strength"].default_value = 0.9
    grid_mat.node_tree.links.new(em.outputs["Emission"], out.inputs["Surface"])
    for i in range(-4, 5):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=8.0, location=(i, 0, -1.1), rotation=(math.pi / 2, 0, 0))
        bpy.context.active_object.data.materials.append(grid_mat)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=8.0, location=(0, i, -1.1), rotation=(0, math.pi / 2, 0))
        bpy.context.active_object.data.materials.append(grid_mat)

    g_mat = make_gaussian_shader()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0, 0, 0))
    proto = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    proto.data.materials.append(g_mat)
    base_mesh = proto.data
    bpy.data.objects.remove(proto, do_unlink=True)

    palette = ["#38BDF8", "#F59E0B", "#A78BFA", "#34D399", "#FB7185"]
    n_gaussians = 64

    for idx in range(n_gaussians):
        obj = bpy.data.objects.new(f"Gaussian_{idx:03d}", base_mesh)
        bpy.context.collection.objects.link(obj)

        # Spiral / double-helix cloud target positions showing diverse orientations & scales
        t = idx / float(n_gaussians)
        angle = t * math.pi * 4.0
        radius = 0.45 + 2.35 * math.sqrt(t)
        tx = radius * math.cos(angle) + rng.uniform(-0.22, 0.22)
        ty = radius * math.sin(angle) + rng.uniform(-0.22, 0.22)
        tz = -0.35 + 1.65 * math.sin(angle * 0.5) + rng.uniform(-0.18, 0.18)

        sx = rng.uniform(0.22, 0.58)
        sy = rng.uniform(0.14, 0.36)
        sz = rng.uniform(0.10, 0.28)
        rot = (rng.uniform(0, math.pi), rng.uniform(0, math.pi), angle + 0.6)
        col_hex = palette[idx % len(palette)]
        alpha_val = rng.uniform(0.58, 0.92)

        start_f = 1 + int((idx / float(n_gaussians)) * (args.frames * 0.58))
        settle_f = min(args.frames - 6, start_f + 28)

        # Born at center (cloning/splitting from seed Gaussian!)
        obj.location = (0.0, 0.0, 0.25)
        obj.scale = (0.01, 0.01, 0.01)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.color = hex_rgba(col_hex, 0.0)
        obj.keyframe_insert(data_path="location", frame=max(1, start_f - 1))
        obj.keyframe_insert(data_path="scale", frame=max(1, start_f - 1))
        obj.keyframe_insert(data_path="rotation_euler", frame=max(1, start_f - 1))
        obj.keyframe_insert(data_path="color", frame=max(1, start_f - 1))

        obj.location = (tx, ty, tz)
        obj.scale = (sx, sy, sz)
        obj.rotation_euler = rot
        obj.color = hex_rgba(col_hex, alpha_val)
        obj.keyframe_insert(data_path="location", frame=settle_f)
        obj.keyframe_insert(data_path="scale", frame=settle_f)
        obj.keyframe_insert(data_path="rotation_euler", frame=settle_f)
        obj.keyframe_insert(data_path="color", frame=settle_f)

    piv = bpy.data.objects.new("CamPivot", None)
    bpy.context.collection.objects.link(piv)
    piv.location = (0, 0, -0.05)
    piv.rotation_euler = (0, 0, -0.45)
    piv.keyframe_insert(data_path="rotation_euler", frame=1)
    piv.rotation_euler = (0, 0, 0.55)
    piv.keyframe_insert(data_path="rotation_euler", frame=args.frames)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 38
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.parent = piv
    cam.location = (6.5, -6.5, 3.6)
    track = cam.constraints.new(type="TRACK_TO")
    track.target = piv
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    bpy.context.scene.camera = cam

    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
