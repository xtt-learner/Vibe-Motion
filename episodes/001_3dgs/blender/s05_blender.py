"""Shot s05 (Blender): Hundreds of 3D Gaussians coalesce into a recognizable 3D architectural arch & glowing torus scene."""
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
    p.add_argument("--frames", type=int, default=145)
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
    glare.threshold = 0.52
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
    return scene


def make_gaussian_shader():
    mat = bpy.data.materials.new("GaussianSceneShader")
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
    lw.inputs["Blend"].default_value = 0.48

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])

    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.1
    nt.links.new(inv.outputs["Value"], pw.inputs[0])

    mul_a = nt.nodes.new("ShaderNodeMath")
    mul_a.operation = "MULTIPLY"
    nt.links.new(pw.outputs["Value"], mul_a.inputs[0])
    nt.links.new(obj_info.outputs["Alpha"], mul_a.inputs[1])

    em.inputs["Strength"].default_value = 2.7
    nt.links.new(obj_info.outputs["Color"], em.inputs["Color"])
    nt.links.new(mul_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def generate_scene_gaussians():
    """Return list of (pos, scale, rot, hex_color, alpha) forming a 3D pavilion arch, plinth, and central sculpture."""
    specs = []
    # 1. Circular stepped base platform (Emerald & Cyan Gaussians)
    for ring_r, z_lvl, col, cnt in [
        (2.45, -0.85, "#1E293B", 36),
        (1.95, -0.72, "#34D399", 28),
        (1.35, -0.60, "#38BDF8", 20),
    ]:
        for k in range(cnt):
            ang = (k / float(cnt)) * 2.0 * math.pi
            specs.append(
                (
                    (ring_r * math.cos(ang), ring_r * math.sin(ang), z_lvl),
                    (0.38, 0.22, 0.09),
                    (0.0, 0.0, ang + math.pi / 2),
                    col,
                    0.82,
                )
            )

    # 2. Two vertical columns + semicircular Classical Arch (Cyan & Violet Gaussians)
    arch_r = 1.55
    for side in (-1.0, 1.0):
        for h_idx in range(11):
            z = -0.50 + h_idx * 0.17
            specs.append(
                (
                    (side * arch_r, 0.0, z),
                    (0.18, 0.18, 0.24),
                    (0.0, 0.0, 0.0),
                    "#38BDF8",
                    0.88,
                )
            )
    for a_idx in range(23):
        theta = (a_idx / 22.0) * math.pi
        x = arch_r * math.cos(theta)
        z = 1.20 + 0.95 * math.sin(theta)
        specs.append(
            (
                (x, 0.0, z),
                (0.24, 0.17, 0.14),
                (0.0, theta - math.pi / 2, 0.0),
                "#A78BFA",
                0.88,
            )
        )

    # 3. Central hovering golden torus-knot / ring sculpture inside the arch (Amber Gaussians)
    for k in range(32):
        u = (k / 32.0) * 2.0 * math.pi
        R_maj, r_min = 0.62, 0.22
        px = (R_maj + r_min * math.cos(3 * u)) * math.cos(u)
        py = r_min * math.sin(3 * u)
        pz = 0.52 + (R_maj + r_min * math.cos(3 * u)) * math.sin(u)
        specs.append(
            (
                (px, py, pz),
                (0.20, 0.13, 0.13),
                (u, 0.4, u * 0.5),
                "#F59E0B",
                0.92,
            )
        )
    return specs


def main():
    args = parse_args()
    configure_scene(args.output, args.frames, args.fps)
    rng = random.Random(108)

    g_mat = make_gaussian_shader()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0, 0, 0))
    proto = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    proto.data.materials.append(g_mat)
    base_mesh = proto.data
    bpy.data.objects.remove(proto, do_unlink=True)

    specs = generate_scene_gaussians()
    converge_frame = int(args.frames * 0.42)

    for idx, (pos, scl, rot, col, alpha) in enumerate(specs):
        obj = bpy.data.objects.new(f"SceneG_{idx:03d}", base_mesh)
        bpy.context.collection.objects.link(obj)

        # Start slightly dispersed as an unstructured cloud, then converge smoothly into the 3D scene!
        scatter = (
            pos[0] + rng.uniform(-2.2, 2.2),
            pos[1] + rng.uniform(-2.2, 2.2),
            pos[2] + rng.uniform(-1.2, 1.8),
        )
        obj.location = scatter
        obj.scale = (scl[0] * 0.7, scl[1] * 0.7, scl[2] * 0.7)
        obj.rotation_euler = (rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14))
        obj.color = hex_rgba(col, alpha * 0.55)
        obj.keyframe_insert(data_path="location", frame=1)
        obj.keyframe_insert(data_path="scale", frame=1)
        obj.keyframe_insert(data_path="rotation_euler", frame=1)
        obj.keyframe_insert(data_path="color", frame=1)

        obj.location = pos
        obj.scale = scl
        obj.rotation_euler = rot
        obj.color = hex_rgba(col, alpha)
        obj.keyframe_insert(data_path="location", frame=converge_frame)
        obj.keyframe_insert(data_path="scale", frame=converge_frame)
        obj.keyframe_insert(data_path="rotation_euler", frame=converge_frame)
        obj.keyframe_insert(data_path="color", frame=converge_frame)

    # Cinematic 3D orbital camera around the reconstructed 3D Gaussian scene
    piv = bpy.data.objects.new("CamPivot", None)
    bpy.context.collection.objects.link(piv)
    piv.location = (0, 0, 0.35)
    piv.rotation_euler = (0, 0, -0.58)
    piv.keyframe_insert(data_path="rotation_euler", frame=1)
    piv.rotation_euler = (0, 0, 0.62)
    piv.keyframe_insert(data_path="rotation_euler", frame=args.frames)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 40
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.parent = piv
    cam.location = (0.0, -6.6, 2.35)
    track = cam.constraints.new(type="TRACK_TO")
    track.target = piv
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    bpy.context.scene.camera = cam

    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
